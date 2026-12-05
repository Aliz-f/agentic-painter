import asyncio
import json
from hashlib import sha256

import pytest
from test_critic import assessment, submit
from test_painter import fake_provider, image_in, pixel, response

from app.domain.painting import MAX_ROUNDS, RunRequest
from app.infrastructure.agents.workflow import AdkPaintingEngine, bounded_feedback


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
                drawing("#0000FF", call_id=f"draw{n}"),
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
    path = next(tmp_path.iterdir())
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
    path = next(tmp_path.iterdir())
    assert summary(path)["status"] == "failed"
    assert not list(path.glob("round_*.png"))
    assert (path / "partial.png").exists()


def test_model_budget_is_interrupted(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [drawing(), response("Background")])
    with pytest.raises(Exception):
        asyncio.run(
            AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle", max_llm_calls=1))
        )
    path = next(tmp_path.iterdir())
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
    path = next(tmp_path.iterdir())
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
