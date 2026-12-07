import asyncio
import json
from hashlib import sha256

import pytest
from test_critic import assessment, submit
from test_painter import fake_provider, images_in, pixel, response

from app.domain.painting import MAX_ROUNDS, RunRequest
from app.infrastructure.agents.evidence import EvidenceError, verify_run
from app.infrastructure.agents.workflow import (
    AdkPaintingEngine,
    WorkflowLimitError,
    bounded_feedback,
)


def image_in(call):
    return images_in(call)[-1]


def drawing(color="#0000FF", call_id="background"):
    return response(tool="fill_background", arguments={"color": color}, call_id=call_id)


def circle(call_id="circle"):
    return response(
        tool="draw_ellipse",
        arguments={"x1": 50, "y1": 50, "x2": 150, "y2": 150, "color": "#FF0000"},
        call_id=call_id,
    )


def events(path):
    return [json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()]


def summary(path):
    return json.loads((path / "summary.json").read_text())


def test_native_immediate_stop(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch, [drawing(), circle(), response("Finished circle"), submit("STOP")]
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 1
    assert result.stop_reason == "critic_approved"
    png = (result.path / "round_001.png").read_bytes()
    assert image_in(captured[3]) == png
    assert pixel(image_in(captured[0]), (0, 0)) == (255, 255, 255)
    assert pixel(image_in(captured[1]), (0, 0)) == (0, 0, 255)
    assert pixel(image_in(captured[2]), (100, 100)) == (255, 0, 0)
    assert json.loads((result.path / "review_001.json").read_text())["image_sha256"] == (
        sha256(png).hexdigest()
    )
    assert [p.name for p in result.path.glob("round_*.png")] == ["round_001.png"]
    assert summary(result.path)["status"] == "completed"
    assert not (result.path / "partial.png").exists()
    assert len(captured) == 4


def test_native_refinement_order_and_saved_identity(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Blue background only"),
            submit(),
            circle(),
            response("Added red circle"),
            submit("STOP", 2, call_id="review2"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 2
    assert result.stop_reason == "critic_approved"
    first = (result.path / "round_001.png").read_bytes()
    second = (result.path / "round_002.png").read_bytes()
    assert image_in(captured[2]) == first == image_in(captured[3])
    assert image_in(captured[4]) == second == image_in(captured[5])
    assert images_in(captured[3]) == [first]
    assert images_in(captured[5]) == [second]
    assert images_in(captured[4]) == [second]
    assert summary(result.path)["critic_previous_image_comparison"] is False
    critic_requests = [
        event
        for event in events(result.path)
        if event["kind"] == "model_request" and event["author"] == "critic"
    ]
    assert [event["previous_image_sha256"] for event in critic_requests] == [None, None]
    assert pixel(first, (100, 100)) == (0, 0, 255)
    assert pixel(second, (100, 100)) == (255, 0, 0)
    assert pixel(second, (0, 0)) == (0, 0, 255)
    assert "Draw a filled red circle in the center" in json.dumps(captured[3]["messages"])
    assert "Main circle missing" in json.dumps(captured[5]["messages"])
    trace = events(result.path)
    assert [e["sequence"] for e in trace] == list(range(1, len(trace) + 1))
    assert [(e["round_number"], e["author"]) for e in trace if e["kind"] == "turn_start"] == [
        (1, "painter"),
        (1, "critic"),
        (2, "painter"),
        (2, "critic"),
    ]
    assert [r["decision"] for r in summary(result.path)["rounds"]] == ["CONTINUE", "STOP"]
    transcript = (result.path / "conversation.log").read_text()
    assert "Blue background only" in transcript and "Added red circle" in transcript
    assert "draw_ellipse" in transcript and "submit_review" in transcript


def test_native_cap_preserves_last_continue(monkeypatch, settings, tmp_path):
    replies = []
    for n in range(1, MAX_ROUNDS + 1):
        replies.extend(
            [
                response(
                    tool="draw_points",
                    arguments={"points": [[n, 10]], "color": "#0000FF", "radius": 1},
                    call_id=f"draw{n}",
                ),
                response(f"Painter round {n}"),
                submit("CONTINUE", n, call_id=f"review{n}"),
            ]
        )
    captured = fake_provider(monkeypatch, replies)
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 30
    assert result.stop_reason == "max_rounds"
    assert len(captured) == 90
    assert len(list(result.path.glob("round_*.png"))) == 30
    assert len(list(result.path.glob("review_*.json"))) == 30
    assert json.loads((result.path / "review_030.json").read_text())["decision"] == "CONTINUE"
    assert summary(result.path)["rounds_completed"] == 30
    assert verify_run(result.path)["rounds"] == 30


def test_invalid_review_retries_without_early_exit(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit("STOP", 2),
            submit("STOP", 1, call_id="retry"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 1
    assert image_in(captured[2]) == image_in(captured[3])
    assert len(list(result.path.glob("review_*.json"))) == 1


def test_missing_review_fails_and_keeps_snapshot(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [drawing(), response("Background"), response("STOP")])
    with pytest.raises(RuntimeError):
        asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "failed"
    assert (path / "round_001.png").exists()
    assert not (path / "review_001.json").exists()
    assert (path / "partial.png").exists()


def test_painter_error_event_is_not_completion(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    async def fail(*args, **kwargs):
        raise RuntimeError("Provider failure")

    monkeypatch.setattr(LiteLLMClient, "acompletion", fail)
    with pytest.raises(Exception):
        asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "failed"
    assert not list(path.glob("round_*.png"))
    assert (path / "partial.png").exists()


def test_model_budget_is_interrupted(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [drawing(), response("Background")])
    with pytest.raises(Exception):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_llm_calls=1))
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == "model_call_limit"


def test_timeout_keeps_partial(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    async def slow(*args, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr(LiteLLMClient, "acompletion", slow)
    with pytest.raises(TimeoutError):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", timeout_seconds=1))
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == "timeout"
    assert (path / "partial.png").exists()


def test_run_isolation_and_secret_redaction(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Done " + settings.api_key),
            submit("STOP"),
            drawing("#00FF00"),
            response("Different background"),
            submit("STOP", call_id="review2"),
        ],
    )
    engine = AdkPaintingEngine(settings, tmp_path)
    one = asyncio.run(engine.run(RunRequest("Circle")))
    two = asyncio.run(engine.run(RunRequest("Another subject")))
    assert one.path != two.path
    assert image_in(captured[0]) == image_in(captured[3])
    assert pixel((one.path / "round_001.png").read_bytes(), (0, 0)) == (0, 0, 255)
    assert pixel((two.path / "round_001.png").read_bytes(), (0, 0)) == (0, 255, 0)
    for artifact in one.path.iterdir():
        if artifact.suffix != ".png":
            assert settings.api_key not in artifact.read_text()


def test_bounded_feedback_prioritizes_suggestions():
    review = assessment()
    review["suggestions"] = [f"Suggestion {i}: " + "x" * 470 for i in range(5)]
    review["issues"] = [f"Issue {i}: " + "y" * 480 for i in range(5)]
    review["strengths"] = ["z" * 500] * 8
    feedback = bounded_feedback(review)
    assert len(feedback) <= 4000
    assert all(item in feedback for item in review["suggestions"])
    assert len(review["issues"]) == 5


@pytest.mark.parametrize(
    "kwargs",
    [{"subject": ""}, {"style": "x" * 1001}, {"max_llm_calls": 0}, {"timeout_seconds": True}],
)
def test_run_request_validation(kwargs):
    with pytest.raises(ValueError):
        RunRequest(**kwargs)


def test_painter_hard_call_limit_hands_off_to_real_critic(monkeypatch, settings, tmp_path):
    captured = fake_provider(monkeypatch, [drawing(), circle(), submit("STOP")])
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_painter_calls=2))
    )
    assert result.stop_reason == "critic_approved"
    assert len(captured) == 3
    assert image_in(captured[-1]) == (result.path / "round_001.png").read_bytes()
    trace = events(result.path)
    handoffs = [e for e in trace if e["kind"] == "painter_handoff"]
    assert len(handoffs) == 1 and handoffs[0]["reason"] == "painter_call_limit"
    assert summary(result.path)["rounds"][0]["painter"]["model_requests"] == 2
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] == "painter_call_limit"
    assert any(e.get("source") == "runtime_guard" for e in trace)


def test_refinement_call_limit_is_independent(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch, [drawing(), response("Background"), submit(), circle(), submit("STOP", 2)]
    )
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_refinement_calls=1))
    )
    assert len(captured) == 5
    assert summary(result.path)["rounds"][1]["painter"]["end_reason"] == "painter_call_limit"
    assert pixel((result.path / "round_002.png").read_bytes(), (100, 100)) == (255, 0, 0)


def test_critic_invalid_retries_are_hard_bounded(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [drawing(), response("Background"), submit("STOP", 2), submit("STOP", 2, call_id="bad2")],
    )
    with pytest.raises(WorkflowLimitError, match="critic_call_limit"):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_critic_calls=2))
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert len(captured) == 4
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == "critic_call_limit"
    assert (path / "round_001.png").exists()
    assert not list(path.glob("review_*.json"))


def test_background_restart_in_batch_is_atomic(monkeypatch, settings, tmp_path):
    bad = response(
        tool="draw_batch",
        arguments={
            "operations": json.dumps(
                [
                    {
                        "tool": "draw_ellipse",
                        "arguments": {"x1": 50, "y1": 50, "x2": 150, "y2": 150, "color": "#FF0000"},
                    },
                    {"tool": "fill_background", "arguments": {"color": "#00FF00"}},
                ]
            )
        },
        call_id="bad_batch",
    )
    captured = fake_provider(
        monkeypatch, [drawing(), bad, circle(), response("Circle"), submit("STOP")]
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert image_in(captured[1]) == image_in(captured[2])
    errors = [
        e
        for e in events(result.path)
        if e["kind"] == "tool_result" and e["result"].get("stage") == "turn_guard"
    ]
    assert len(errors) == 1
    assert "restart blocked" in errors[0]["result"]["message"]
    assert pixel((result.path / "round_001.png").read_bytes(), (0, 0)) == (0, 0, 255)


def test_refinement_rejects_broad_occlusion_and_preserves_local_edit(
    monkeypatch, settings, tmp_path
):
    occlusion = response(
        tool="draw_rectangle",
        arguments={"x1": 0, "y1": 0, "x2": 100, "y2": 199, "color": "#000000"},
        call_id="occlusion",
    )
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            occlusion,
            circle(),
            response("Local correction"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert image_in(captured[3]) == image_in(captured[4])
    second = (result.path / "round_002.png").read_bytes()
    assert pixel(second, (0, 0)) == (0, 0, 255)
    assert pixel(second, (100, 100)) == (255, 0, 0)
    assert summary(result.path)["rounds"][1]["painter"]["significant_pixel_change"] <= 0.35


def test_tool_errors_cannot_consume_entire_turn(monkeypatch, settings, tmp_path):
    bad = [
        response(
            tool="draw_batch",
            arguments={"operations": '[{"points Consider [[1,2]]}]'},
            call_id=f"bad{i}",
        )
        for i in range(3)
    ]
    captured = fake_provider(monkeypatch, [drawing(), *bad, submit("STOP")])
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    # Some pinned ADK versions omit previously disabled tools; the adapter still rejects
    # their attempted calls and exact-image stagnation can hand off before five errors.
    assert len(captured) == 5
    metrics = summary(result.path)["rounds"][0]["painter"]
    assert metrics["end_reason"] in {"painter_consecutive_errors", "painter_stagnant_canvas"}
    assert metrics["tool_errors"] <= 5


def test_repeated_draw_operations_end_turn(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch, [drawing(), circle(), circle("repeat1"), circle("repeat2"), submit("STOP")]
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert len(captured) == 5
    assert (
        summary(result.path)["rounds"][0]["painter"]["end_reason"] == "painter_repeated_operations"
    )


def test_primitive_budget_is_hard_and_native_handoff(monkeypatch, settings, tmp_path):
    captured = fake_provider(monkeypatch, [drawing(), circle(), submit("STOP")])
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_painter_primitives=2))
    )
    assert len(captured) == 3
    metrics = summary(result.path)["rounds"][0]["painter"]
    assert metrics["successful_primitives"] == 2
    assert metrics["end_reason"] == "painter_primitive_limit"


def test_empty_canvas_at_forced_limit_is_not_approval(monkeypatch, settings, tmp_path):
    fake_provider(
        monkeypatch,
        [
            response(
                tool="draw_rectangle",
                arguments={"x1": 0, "y1": 0, "x2": 2, "y2": 2, "color": "invalid"},
            )
        ],
    )
    with pytest.raises(WorkflowLimitError, match="painter_no_artwork"):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_painter_calls=1))
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["stop_reason"] == "painter_no_artwork"
    assert not list(path.glob("round_*.png"))


def test_stalled_refinement_preserves_all_reviews(monkeypatch, settings, tmp_path):
    replies = [drawing(), response("Background"), submit()]
    for n in range(2, 5):
        replies.extend([response("No changes"), submit("CONTINUE", n, call_id=f"review{n}")])
    captured = fake_provider(monkeypatch, replies)
    with pytest.raises(WorkflowLimitError, match="stalled_refinement"):
        asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert len(captured) == 9
    assert summary(path)["rounds_completed"] == 4
    assert summary(path)["stop_reason"] == "stalled_refinement"
    assert len(list(path.glob("review_*.json"))) == 4
    assert json.loads((path / "review_004.json").read_text())["decision"] == "CONTINUE"


def test_time_boundary_hands_off_before_next_painter_request(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    from app.infrastructure.agents import workflow

    clock = [0.0]
    replies = iter([drawing(), submit("STOP")])
    monkeypatch.setattr(workflow, "monotonic", lambda: clock[0])

    async def complete(*args, **kwargs):
        clock[0] += 31
        return next(replies)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", painter_turn_seconds=30))
    )
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] == "painter_turn_time_limit"


@pytest.mark.parametrize("agent", ["painter", "critic"])
def test_hung_inflight_request_has_own_deadline(monkeypatch, settings, tmp_path, agent):
    from google.adk.models.lite_llm import LiteLLMClient

    replies = iter([drawing(), response("Background")] if agent == "critic" else [])

    async def complete(*args, **kwargs):
        try:
            return next(replies)
        except StopIteration:
            await asyncio.sleep(10)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    with pytest.raises(TimeoutError):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(
                RunRequest("Circle", timeout_seconds=300, model_request_seconds=1)
            )
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == f"{agent}_request_timeout"
    assert (path / "round_001.png").exists() is (agent == "critic")
    assert not list(path.glob("review_*.json"))
    assert (path / "partial.png").exists()


def test_critic_time_reserve_hands_off_before_global_timeout(monkeypatch, settings, tmp_path):
    captured = fake_provider(monkeypatch, [drawing(), submit("STOP")])
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", timeout_seconds=20))
    )
    assert len(captured) == 2
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] == "critic_time_reserve"


def test_external_cancellation_preserves_interrupted_state(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    async def execute():
        entered = asyncio.Event()

        async def complete(*args, **kwargs):
            entered.set()
            await asyncio.sleep(10)

        monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
        task = asyncio.create_task(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
        await asyncio.wait_for(entered.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(execute())
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == "cancelled"
    assert not list(path.glob("round_*.png"))


@pytest.mark.parametrize("empty", ["[]", []])
def test_explicit_empty_batch_after_progress_hands_off_without_retry(
    monkeypatch, settings, tmp_path, empty
):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            circle(),
            response(tool="draw_batch", arguments={"operations": empty}, call_id="empty"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert len(captured) == 4
    metrics = summary(result.path)["rounds"][0]["painter"]
    assert metrics["end_reason"] == "painter_empty_batch"
    assert metrics["successful_primitives"] == 2
    assert image_in(captured[2]) == image_in(captured[3])
    assert image_in(captured[3]) == (result.path / "round_001.png").read_bytes()
    assert result.stop_reason == "critic_approved"


def test_empty_batch_on_blank_does_not_skip_drawing(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": "[]"}, call_id="empty"),
            drawing(),
            response("Painted the background"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert len(captured) == 4
    assert "Empty batch" in json.dumps(captured[1]["messages"])
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] == "model_summary"
    assert pixel((result.path / "round_001.png").read_bytes(), (0, 0)) == (0, 0, 255)


def test_invalid_batch_keeps_corrected_batch_available(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response(tool="draw_batch", arguments={"operations": '[{"tool":}]'}),
            circle(),
            response("Completed"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert len(captured) == 5
    assert image_in(captured[1]) == image_in(captured[2])
    assert "line 1, column" in json.dumps(captured[2]["messages"])
    assert "last_tool_error" in json.dumps(captured[2]["messages"])
    assert "draw_batch" in {t["function"]["name"] for t in captured[2]["tools"]}
    assert "draw_batch" in {t["function"]["name"] for t in captured[3]["tools"]}
    failure = next(
        event
        for event in events(result.path)
        if event["kind"] == "tool_result" and event["result"].get("status") == "error"
    )
    assert "Batch remains available for a corrected retry" in failure["result"]["message"]
    assert pixel((result.path / "round_001.png").read_bytes(), (100, 100)) == (255, 0, 0)


def test_thousand_scale_batch_gets_precise_recovery_without_hiding_batch(
    monkeypatch, settings, tmp_path
):
    invalid = json.dumps(
        [
            {
                "tool": "draw_rectangle",
                "arguments": {
                    "color": "#40E0D0",
                    "x1": 280,
                    "y1": 500,
                    "x2": 720,
                    "y2": 710,
                },
            }
        ]
    )
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            response(tool="draw_batch", arguments={"operations": invalid}, call_id="scaled"),
            circle("direct_recovery"),
            response("Used in-bounds coordinates"),
            submit("STOP", 2, call_id="review2"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    recovery = captured[4]
    assert "draw_batch" in {tool["function"]["name"] for tool in recovery["tools"]}
    context = json.dumps(recovery["messages"])
    assert "operations[0].arguments.x1 must be in 0..199; received 280" in context
    assert '\\"canvas\\": {\\"width\\": 200, \\"height\\": 200' in context
    assert image_in(captured[3]) == image_in(recovery)
    assert summary(result.path)["rounds"][1]["painter"]["tool_errors"] == 1
    assert result.stop_reason == "critic_approved"


def test_malformed_critic_review_recovers_with_flat_fields(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            circle(),
            response("Painted the requested image"),
            response(tool="submit_review", arguments={"review_json": '{"decision":}'}),
            submit("STOP", call_id="valid_review"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.stop_reason == "critic_approved"
    assert len(captured) == 5
    assert image_in(captured[3]) == image_in(captured[4])
    assert image_in(captured[4]) == (result.path / "round_001.png").read_bytes()
    assert summary(result.path)["rounds"][0]["critic_model_requests"] == 2
    assert summary(result.path)["rounds"][0]["critic_rejected_reviews"] == 1


def test_critic_request_isolated_from_drawing_history_but_keeps_context(
    monkeypatch, settings, tmp_path
):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            circle(),
            response("Initial painting summary"),
            submit(),
            response("Refinement summary"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 2
    for index, expected_summary in [(3, "Initial painting summary"), (5, "Refinement summary")]:
        messages = json.dumps(captured[index]["messages"])
        assert "Circle" in messages
        assert expected_summary in messages
        assert "draw_ellipse" not in messages
        assert "fill_background" not in messages
        assert not any(m.get("role") == "tool" for m in captured[index]["messages"])
    second = json.dumps(captured[5]["messages"])
    assert "Main circle missing" in second
    assert "Initial painting summary" not in second
    assert "draw_ellipse" in (result.path / "conversation.log").read_text()


def test_failed_critic_retry_counts_and_reason_are_preserved(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            response(tool="submit_review", arguments={"review_json": '{"decision":}'}),
            response(tool="submit_review", arguments={"review_json": "[]"}, call_id="bad2"),
        ],
    )
    with pytest.raises(WorkflowLimitError, match="critic_call_limit"):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_critic_calls=2))
        )
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    metadata = summary(path)
    assert metadata["status"] == "interrupted"
    assert metadata["rounds_completed"] == 0
    assert metadata["critic_progress"]["model_requests"] == 2
    assert metadata["critic_progress"]["rejected_reviews"] == 2
    assert "Review must be an object" in metadata["critic_progress"]["last_rejection"]
    assert image_in(captured[2]) == image_in(captured[3])
    assert (path / "round_001.png").exists()
    assert not list(path.glob("review_*.json"))


def test_background_permission_is_visible_before_each_painter_turn(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            circle(),
            response("Circle"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 2

    def background_permission(call):
        for message in call["messages"]:
            content = message.get("content")
            texts = (
                [content]
                if isinstance(content, str)
                else [block.get("text", "") for block in content or [] if isinstance(block, dict)]
            )
            for text in texts:
                if text.startswith("[Agentic Painter: workflow round context]"):
                    context = json.loads(text.split("\n", 1)[1])
                    return (
                        context["background_reset_allowed"],
                        context["background_operations_remaining"],
                    )
        raise AssertionError("Missing Painter round context")

    assert background_permission(captured[0]) == (True, 2)
    assert background_permission(captured[1]) == (True, 1)
    assert background_permission(captured[3]) == (False, 0)
    assert background_permission(captured[4]) == (False, 0)


def test_round_two_missing_arrays_retry_then_stop(monkeypatch, settings, tmp_path):
    invalid = assessment("STOP", 2)
    del invalid["issues"]
    del invalid["suggestions"]
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            circle(),
            response("Circle"),
            response(tool="submit_review", arguments=invalid, call_id="missing_arrays"),
            submit("STOP", 2, call_id="valid_review"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 2
    assert result.stop_reason == "critic_approved"
    assert image_in(captured[5]) == image_in(captured[6])
    assert image_in(captured[6]) == (result.path / "round_002.png").read_bytes()
    assert images_in(captured[5]) == images_in(captured[6])
    retry = json.dumps(captured[6]["messages"])
    assert "Missing required review fields: issues, suggestions." in retry
    assert "submission_contract" in retry
    assert "even for STOP" in retry
    assert summary(result.path)["rounds"][1]["critic_rejected_reviews"] == 1


def test_initial_fill_gradient_and_local_shapes_commit_atomically(monkeypatch, settings, tmp_path):
    operations = [
        {"tool": "fill_background", "arguments": {"color": "#0000FF"}},
        {
            "tool": "draw_gradient",
            "arguments": {
                "x1": 0,
                "y1": 0,
                "x2": 199,
                "y2": 199,
                "start_color": "#0000FF",
                "end_color": "#FFFFFF",
                "direction": "vertical",
            },
        },
        {
            "tool": "draw_ellipse",
            "arguments": {"x1": 50, "y1": 50, "x2": 150, "y2": 150, "color": "#FF0000"},
        },
    ]
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": json.dumps(operations)}),
            response("Initial composition"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    png = (result.path / "round_001.png").read_bytes()
    assert pixel(png, (100, 100)) == (255, 0, 0)
    assert pixel(png, (0, 199)) == (255, 255, 255)
    assert image_in(captured[2]) == png
    metrics = summary(result.path)["rounds"][0]["painter"]
    assert metrics["successful_primitives"] == 3
    assert metrics["background_operations_remaining"] == 0
    assert metrics["tool_errors"] == 0


def test_second_failed_batch_after_direct_recovery_still_disables_batch(
    monkeypatch, settings, tmp_path
):
    malformed = '{"tool":}'
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response(tool="draw_batch", arguments={"operations": malformed}),
            circle(),
            response(tool="draw_batch", arguments={"operations": malformed}, call_id="bad2"),
            response("Done"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    for index in (2, 3):
        assert "draw_batch" in {t["function"]["name"] for t in captured[index]["tools"]}
    assert "draw_batch" not in {t["function"]["name"] for t in captured[4]["tools"]}
    assert summary(result.path)["rounds"][0]["painter"]["tool_errors"] == 2
    assert result.stop_reason == "critic_approved"


def test_unavailable_batch_attempt_is_counted_and_recovery_keeps_png(
    monkeypatch, settings, tmp_path
):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response(tool="draw_batch", arguments={"operations": "[]"}, call_id="unavailable"),
            circle(),
            response("Finished"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", enable_batch=False))
    )
    metrics = summary(result.path)["rounds"][0]["painter"]
    assert metrics["dispatch_errors"] == 1
    assert metrics["tool_errors"] == 1
    assert metrics["tool_attempts"] == 3
    assert image_in(captured[1]) == image_in(captured[2])
    assert "last_tool_error" in json.dumps(captured[2]["messages"])
    assert metrics["committed_tool_counts"] == {"fill_background": 1, "draw_ellipse": 1}


def test_malformed_batch_text_not_replayed_after_failure(monkeypatch, settings, tmp_path):
    malformed = '[{"tool":"BROKEN_BATCH_SENTINEL","arguments":{"points":[[1,2]}}]'
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response(tool="draw_batch", arguments={"operations": malformed}),
            circle(),
            response("Finished"),
            submit("STOP"),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert "BROKEN_BATCH_SENTINEL" not in json.dumps(captured[2]["messages"])
    assert "Invalid batch JSON" in json.dumps(captured[2]["messages"])
    assert "BROKEN_BATCH_SENTINEL" in (result.path / "conversation.log").read_text()
    assert any(e.get("failed_batch_pairs_omitted", 0) > 0 for e in events(result.path))


def test_first_turn_summary_without_drawing_cannot_be_approved(monkeypatch, settings, tmp_path):
    captured = fake_provider(monkeypatch, [response("I finished the circle")])
    with pytest.raises(WorkflowLimitError, match="painter_no_artwork"):
        asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert len(captured) == 1
    assert summary(path)["status"] == "interrupted"
    assert summary(path)["stop_reason"] == "painter_no_artwork"
    assert not list(path.glob("round_*.png"))
    assert not list(path.glob("review_*.json"))


def test_completion_rejects_snapshot_changed_during_review(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    replies = iter([drawing(), response("Background"), submit("STOP")])
    calls = 0

    async def complete(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3:
            path = next(path for path in tmp_path.iterdir() if path.is_dir())
            (path / "round_001.png").write_bytes(b"corrupted")
        return next(replies)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    with pytest.raises(EvidenceError):
        asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    path = next(path for path in tmp_path.iterdir() if path.is_dir())
    assert summary(path)["status"] == "failed"
    assert summary(path)["stop_reason"] == "EvidenceError"
    assert (path / "partial.png").exists()
    assert [e["status"] for e in events(path) if e["kind"] == "run_end"] == ["failed"]


def test_live_checkpoint_matches_active_model_request(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    replies = iter([drawing(), response("Background"), submit("STOP")])
    seen = []

    async def complete(*args, **kwargs):
        path = next(path for path in tmp_path.iterdir() if path.is_dir())
        metadata = summary(path)
        seen.append((metadata["active_round"], metadata["active_stage"]))
        assert metadata["status"] == "running"
        assert metadata["model_requests_prepared"] == len(seen)
        assert metadata["provenance"]["packages"]["google-adk"] == "2.14.1"
        return next(replies)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert seen == [(1, "painting"), (1, "painting"), (1, "reviewing")]
    assert verify_run(result.path)["rounds"] == 1


def test_native_stop_on_final_allowed_round_has_priority(monkeypatch, settings, tmp_path):
    replies = []
    for n in range(1, MAX_ROUNDS + 1):
        replies.extend(
            [
                response(
                    tool="draw_points",
                    arguments={"points": [[n, 10]], "color": "#0000FF", "radius": 1},
                    call_id=f"draw{n}",
                ),
                response(f"Painter round {n}"),
                submit("STOP" if n == MAX_ROUNDS else "CONTINUE", n, call_id=f"review{n}"),
            ]
        )
    fake_provider(monkeypatch, replies)
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == MAX_ROUNDS
    assert result.stop_reason == "critic_approved"
    assert verify_run(result.path)["stop_reason"] == "critic_approved"


def test_refinement_budget_recovery_and_polyline_validation(monkeypatch, settings, tmp_path):
    broad = {
        "tool": "draw_gradient",
        "arguments": {
            "x1": 0,
            "y1": 0,
            "x2": 150,
            "y2": 199,
            "start_color": "#000000",
            "end_color": "#000000",
            "direction": "vertical",
        },
    }
    invalid = {
        "tool": "draw_polyline",
        "arguments": {"points": [[10, 10], [210, 80], [10, 100]], "color": "#FFFFFF"},
    }
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            response(tool="draw_batch", arguments={"operations": json.dumps([broad])}),
            circle(),
            response(tool="draw_batch", arguments={"operations": json.dumps([invalid])}),
            response(
                tool="draw_polyline",
                arguments={"points": [[10, 10], [199, 80]], "color": "#FFFFFF"},
            ),
            response("Local repairs"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert result.rounds == 2
    assert image_in(captured[3]) == image_in(captured[4])
    assert image_in(captured[5]) == image_in(captured[6])
    for index in (4, 5, 6):
        assert "draw_batch" in {t["function"]["name"] for t in captured[index]["tools"]}
    assert "refinement_budget" in json.dumps(captured[3]["messages"])
    assert "14000 net pixels remaining" in json.dumps(captured[4]["messages"])
    assert "Outside interior vertex indices" in json.dumps(captured[6]["messages"])
    metrics = summary(result.path)["rounds"][1]["painter"]
    assert metrics["tool_errors"] == 2
    assert metrics["refinement_budget"]["changed_pixels"] <= 14000
    assert verify_run(result.path)["rounds"] == 2


def test_painter_request_excludes_old_turn_history_and_keeps_current_tools(
    monkeypatch, settings, tmp_path
):
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("OLD_PAINTER_SUMMARY_SENTINEL"),
            submit(),
            circle(),
            response("Current circle"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    current = json.dumps(captured[3]["messages"])
    assert "OLD_PAINTER_SUMMARY_SENTINEL" not in current
    assert "Draw a filled red circle in the center" in current
    assert not any(m.get("role") == "tool" for m in captured[3]["messages"])
    followup = json.dumps(captured[4]["messages"])
    assert "OLD_PAINTER_SUMMARY_SENTINEL" not in followup
    assert any(m.get("role") == "tool" for m in captured[4]["messages"])
    assert "draw_ellipse" in followup
    assert "OLD_PAINTER_SUMMARY_SENTINEL" in (result.path / "conversation.log").read_text()
    assert verify_run(result.path)["rounds"] == 2


def test_painter_hands_off_when_one_attempt_cannot_fit_hard_turn_deadline(
    monkeypatch, settings, tmp_path
):
    captured = fake_provider(monkeypatch, [drawing(), submit("STOP")])
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(
            RunRequest(
                "Circle",
                painter_turn_seconds=80,
                model_request_seconds=150,
                model_attempt_seconds=150,
            )
        )
    )
    assert len(captured) == 2
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] == (
        "painter_request_time_reserve"
    )
    assert verify_run(result.path)["rounds"] == 1


def test_painter_can_continue_when_one_attempt_fits_but_all_retries_do_not(
    monkeypatch, settings, tmp_path
):
    captured = fake_provider(monkeypatch, [drawing(), response("Complete"), submit("STOP")])
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(
            RunRequest("Circle", painter_turn_seconds=80, model_request_seconds=510)
        )
    )
    assert len(captured) == 3
    assert verify_run(result.path)["rounds"] == 1
    assert summary(result.path)["rounds"][0]["painter"]["end_reason"] != (
        "painter_request_time_reserve"
    )


def _parallel_response(tool, arguments, count):
    first = response(tool=tool, arguments=arguments, call_id="sibling0")
    for index in range(1, count):
        extra = response(tool=tool, arguments=arguments, call_id=f"sibling{index}")
        first.choices[0].message.tool_calls.extend(extra.choices[0].message.tool_calls)
    return first


def test_parallel_invalid_batches_defer_siblings_and_keep_batch_available(
    monkeypatch, settings, tmp_path
):
    bad = {
        "operations": json.dumps(
            [
                {
                    "tool": "draw_rectangle",
                    "arguments": {
                        "x1": 60,
                        "y1": 590,
                        "x2": 120,
                        "y2": 650,
                        "color": "#FF0000",
                    },
                }
            ]
        )
    }
    good = {
        "operations": json.dumps(
            [
                {
                    "tool": "draw_rectangle",
                    "arguments": {
                        "x1": 60,
                        "y1": 118,
                        "x2": 120,
                        "y2": 130,
                        "color": "#FF0000",
                    },
                }
            ]
        )
    }
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            _parallel_response("draw_batch", bad, 4),
            response(tool="draw_batch", arguments=good, call_id="corrected"),
            response("Local repair"),
            submit("STOP", 2),
        ],
    )
    result = asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle")))
    assert "draw_batch" in {t["function"]["name"] for t in captured[4]["tools"]}
    assert "received 590" in json.dumps(captured[4]["messages"])
    assert image_in(captured[3]) == image_in(captured[4])
    metrics = summary(result.path)["rounds"][1]["painter"]
    assert metrics["deferred_tools"] == 3
    assert metrics["tool_errors"] == 4
    assert metrics["tool_attempts"] == 2
    assert metrics["successful_primitives"] == 1
    assert verify_run(result.path)["rounds"] == 2


def test_coordinate_error_survives_forced_handoff_into_next_round(monkeypatch, settings, tmp_path):
    bad = {"x1": 60, "y1": 590, "x2": 120, "y2": 650, "color": "#FF0000"}
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            _parallel_response("draw_rectangle", bad, 8),
            submit("CONTINUE", 2, call_id="review2"),
            circle("repair"),
            submit("STOP", 3, call_id="review3"),
        ],
    )
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_refinement_calls=1))
    )
    context = json.dumps(captured[5]["messages"])
    assert "unresolved_tool_error" in context
    assert "received 590" in context
    assert image_in(captured[3]) == image_in(captured[5])
    metrics = summary(result.path)["rounds"][1]["painter"]
    assert metrics["deferred_tools"] == 7
    assert metrics["end_reason"] == "painter_call_limit"
    assert metrics["successful_primitives"] == 0
    assert verify_run(result.path)["rounds"] == 3


def test_repeated_coordinate_errors_across_rounds_can_use_explicit_normalized_batch(
    monkeypatch, settings, tmp_path
):
    operation = {
        "tool": "draw_rectangle",
        "arguments": {"x1": 260, "y1": 560, "x2": 700, "y2": 650, "color": "#FF0000"},
    }
    bad = {"operations": json.dumps([operation])}
    declared = {
        "operations": json.dumps({"coordinate_space": "normalized_1000", "operations": [operation]})
    }
    captured = fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Background"),
            submit(),
            response(tool="draw_batch", arguments=bad, call_id="bad1"),
            response(tool="draw_batch", arguments=bad, call_id="bad2"),
            submit("CONTINUE", 2, call_id="review2"),
            response(tool="draw_rectangle", arguments=operation["arguments"], call_id="directbad"),
            response(tool="draw_batch", arguments=declared, call_id="converted"),
            submit("STOP", 3, call_id="review3"),
        ],
    )
    result = asyncio.run(
        AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_refinement_calls=2))
    )
    for index in (4, 6, 7):
        assert "draw_batch" in {t["function"]["name"] for t in captured[index]["tools"]}
        assert "normalized_1000" in json.dumps(captured[index]["messages"])
    assert image_in(captured[3]) == image_in(captured[6]) == image_in(captured[7])
    assert pixel(image_in(captured[8]), (52, 112)) == (255, 0, 0)
    assert pixel(image_in(captured[8]), (140, 112)) == (0, 0, 255)
    assert "directbad" not in json.dumps(captured[7]["messages"])
    assert "directbad" in (result.path / "conversation.log").read_text()
    assert any(e.get("failed_coordinate_pairs_omitted", 0) for e in events(result.path))
    assert summary(result.path)["rounds"][1]["painter"]["successful_primitives"] == 0
    assert verify_run(result.path)["rounds"] == 3
