import asyncio
import json

import pytest
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from test_painter import fake_provider, image_in, response

from app.critic_demo import CriticJournal, run_critic
from app.infrastructure.agents.critic import (
    REVIEW_KEY,
    CriticInput,
    ReviewValidationError,
    build_critic,
    parse_review,
    validate_review,
)
from app.infrastructure.canvas import Canvas


def assessment(decision="CONTINUE", round_number=1):
    return {
        "round_number": round_number,
        "strengths": ["Clean background"],
        "issues": ["Main circle missing"] if decision == "CONTINUE" else [],
        "suggestions": ["Draw a filled red circle in the center"] if decision == "CONTINUE" else [],
        "decision": decision,
        "rationale": "The requested subject needs the main shape."
        if decision == "CONTINUE"
        else "All requested elements are present.",
        "score": 5 if decision == "CONTINUE" else 9,
    }


def submit(decision="CONTINUE", round_number=1, call_id="review1"):
    return response(
        tool="submit_review",
        arguments=assessment(decision, round_number),
        call_id=call_id,
    )


def task(round_number=1):
    canvas = Canvas()
    canvas.fill_background("#0000FF")
    return CriticInput("A red circle on blue", canvas.png_bytes(), round_number)


def test_review_contract():
    review = parse_review(json.dumps(assessment()), 1)
    assert review.as_json() == assessment()
    data = assessment("STOP")
    del data["score"]
    assert parse_review(json.dumps(data), 1).score is None
    data["score"] = 0
    assert parse_review(json.dumps(data), 1).decision == "STOP"


@pytest.mark.parametrize(
    "change",
    [
        {"decision": "stop"},
        {"decision": True},
        {"round_number": True},
        {"round_number": 2},
        {"round_number": "1"},
        {"suggestions": []},
        {"issues": []},
        {"strengths": "good"},
        {"strengths": [""]},
        {"strengths": ["a" * 501]},
        {"strengths": ["a"] * 9},
        {"issues": [str(i) for i in range(6)]},
        {"suggestions": [str(i) for i in range(6)]},
        {"suggestions": ["Draw circle", "draw  CIRCLE"]},
        {"issues": ["Missing circle", "Missing circle"]},
        {"rationale": " "},
        {"score": True},
        {"score": "8"},
        {"score": 11},
        {"score": float("nan")},
        {"score": float("inf")},
        {"extra": "stop"},
    ],
)
def test_invalid_review_rejected(change):
    with pytest.raises(ReviewValidationError):
        parse_review(json.dumps({**assessment(), **change}), 1)


@pytest.mark.parametrize(
    "raw", ["STOP", "[]", "{}", "x" * 16001, '{"decision":"STOP","decision":"CONTINUE"}']
)
def test_invalid_json_rejected(raw):
    with pytest.raises(ReviewValidationError):
        parse_review(raw, 1)


@pytest.mark.parametrize("round_number", [0, 31, True, "1"])
def test_invalid_round(round_number):
    with pytest.raises(ValueError):
        task(round_number)


def test_bad_snapshot_rejected():
    with pytest.raises(ValueError):
        CriticInput("Subject", b"not an image")


def test_factory_is_read_only(settings):
    agent = build_critic(settings, task)
    assert isinstance(agent, LlmAgent)
    assert agent.name == "critic"
    assert agent.model.model == settings.model_id
    assert [tool.name for tool in agent.tools] == ["submit_review"]
    assert agent.disallow_transfer_to_parent and agent.disallow_transfer_to_peers


@pytest.mark.parametrize("decision", ["CONTINUE", "STOP"])
def test_native_review_persisted_with_exact_image(monkeypatch, settings, tmp_path, decision):
    supplied = task()
    captured = fake_provider(monkeypatch, [submit(decision)])
    journal = CriticJournal(tmp_path)
    result = asyncio.run(run_critic(settings, supplied, journal=journal))
    assert len(captured) == 1
    assert image_in(captured[0]) == supplied.png
    assert result.review == {**assessment(decision), "image_sha256": supplied.image_sha256}
    assert result.escalated is (decision == "STOP")
    assert result.model_requests_prepared == 1
    assert (journal.path / "reviewed.png").read_bytes() == supplied.png
    assert json.loads((journal.path / "review.json").read_text()) == result.review
    assert json.loads((journal.path / "summary.json").read_text())["status"] == "completed"
    declaration = captured[0]["tools"][0]["function"]
    assert declaration["name"] == "submit_review"
    properties = declaration["parameters"]["properties"]
    assert set(properties) == set(assessment())
    assert properties["decision"]["type"].lower() == "string"
    assert properties["issues"]["type"].lower() == "array"
    assert properties["issues"]["items"]["type"].lower() == "string"
    assert "review_json" not in properties


def test_invalid_stop_can_retry_without_escalation(monkeypatch, settings):
    bad = {**assessment("STOP"), "round_number": 2}
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="submit_review", arguments={"review_json": json.dumps(bad)}),
            submit("CONTINUE", call_id="review2"),
        ],
    )
    result = asyncio.run(run_critic(settings, task()))
    assert not result.escalated
    assert result.review["decision"] == "CONTINUE"
    assert len(captured) == 2
    assert image_in(captured[0]) == image_in(captured[1])
    replies = [entry["result"] for entry in result.trace if entry["kind"] == "tool_result"]
    assert replies[0]["status"] == "error"
    assert replies[1]["status"] == "ok"


def test_plain_text_stop_is_not_a_valid_review(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [response("STOP")])
    journal = CriticJournal(tmp_path)
    with pytest.raises(RuntimeError):
        asyncio.run(run_critic(settings, task(), journal=journal))
    assert not (journal.path / "review.json").exists()
    assert json.loads((journal.path / "summary.json").read_text())["status"] == "failed"


def test_native_loop_escalation_and_round_reset(monkeypatch, settings):
    # A Critic-only native loop harness, not the complete Painter-Critic workflow.
    first = task()
    canvas = Canvas()
    canvas.fill_background("#0000FF")
    canvas.draw_ellipse(50, 50, 150, 150, "#FF0000")
    second = CriticInput(first.subject, canvas.png_bytes(), 2)
    snapshots = iter([first, second])
    captured = fake_provider(monkeypatch, [submit(), submit("STOP", 2, call_id="review2")])

    async def execute():
        critic = build_critic(settings, lambda: next(snapshots))
        loop = LoopAgent(name="review_harness", sub_agents=[critic], max_iterations=3)
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="test", user_id="test")
        runner = Runner(agent=loop, app_name="test", session_service=sessions)
        events = [
            event
            async for event in runner.run_async(
                user_id="test",
                session_id=session.id,
                new_message=types.Content(role="user", parts=[types.Part(text="Review")]),
            )
        ]
        stored = await sessions.get_session(app_name="test", user_id="test", session_id=session.id)
        return events, stored

    events, stored = asyncio.run(execute())
    assert len(captured) == 2
    assert [image_in(call) for call in captured] == [first.png, second.png]
    stops = [event for event in events if event.actions.escalate]
    assert len(stops) == 1 and stops[0].author == "critic"
    assert stops[0].actions.state_delta[REVIEW_KEY]["decision"] == "STOP"
    assert stored.state[REVIEW_KEY]["round_number"] == 2
    assert stored.state[REVIEW_KEY]["image_sha256"] == second.image_sha256


def test_priority_order_is_preserved_and_score_is_not_a_stop_gate():
    data = assessment()
    data["issues"] = ["Missing circle", "Uneven background"]
    data["suggestions"] = ["Add centered circle", "Smooth background edge"]
    data["score"] = 10
    result = parse_review(json.dumps(data), 1)
    assert result.as_json() == data
    assert result.decision == "CONTINUE"


def test_tuned_prompt_and_prior_feedback_are_delivered(monkeypatch, settings):
    previous = "The circle was missing; preserve the blue background."
    canvas = Canvas()
    canvas.fill_background("#0000FF")
    canvas.draw_ellipse(50, 50, 150, 150, "#FF0000")
    supplied = CriticInput("A red circle on blue", canvas.png_bytes(), 2, prior_feedback=previous)
    agent = build_critic(settings, lambda: supplied)
    assert "do not request the same repair again" in agent.instruction
    assert "9..10: excellent" in agent.instruction
    assert "Never determine CONTINUE or STOP from a numeric cutoff" in agent.instruction
    assert "perform a preservation gate" in agent.instruction
    assert "only visible in the previous comparison image" in agent.instruction
    assert '"issues":[],"suggestions":[],"decision":"STOP"' in agent.instruction
    captured = fake_provider(monkeypatch, [submit("STOP", 2)])
    result = asyncio.run(run_critic(settings, supplied))
    assert result.escalated
    assert image_in(captured[0]) == supplied.png
    assert previous in json.dumps(captured[0]["messages"])


def test_duplicate_json_keys_report_specific_error():
    with pytest.raises(ReviewValidationError, match="Duplicate review field"):
        parse_review('{"decision":"STOP","decision":"CONTINUE"}', 1)


def test_unicode_review_is_valid_after_persistence(monkeypatch, settings, tmp_path):
    data = assessment()
    data["strengths"] = [f"Strength {i}: " + "色" * 450 for i in range(4)]
    data["rationale"] = "描" * 1400
    raw = json.dumps(data, ensure_ascii=False)
    assert len(raw) < 16000 < len(json.dumps(data))
    assert validate_review(parse_review(raw, 1).as_json(), 1).as_json() == data
    fake_provider(monkeypatch, [response(tool="submit_review", arguments={"review_json": raw})])
    journal = CriticJournal(tmp_path)
    result = asyncio.run(run_critic(settings, task(), journal=journal))
    assert result.review["rationale"] == data["rationale"]
    assert result.review["strengths"] == data["strengths"]
    assert json.loads((journal.path / "review.json").read_text()) == result.review
    assert json.loads((journal.path / "summary.json").read_text())["status"] == "completed"


@pytest.mark.parametrize("legacy_format", ["text", "object", "fenced"])
def test_valid_legacy_review_transport_remains_compatible(monkeypatch, settings, legacy_format):
    data = assessment("STOP")
    raw = json.dumps(data)
    if legacy_format == "object":
        raw = data
    elif legacy_format == "fenced":
        raw = "```json\n" + raw + "\n```"
    fake_provider(monkeypatch, [response(tool="submit_review", arguments={"review_json": raw})])
    result = asyncio.run(run_critic(settings, task()))
    assert result.escalated
    assert result.review["decision"] == "STOP"


@pytest.mark.parametrize(
    "change",
    [
        {"round_number": "1"},
        {"decision": True},
        {"score": "9"},
        {"issues": "not a list"},
        {"extra": "unknown"},
    ],
)
def test_flat_review_fields_are_validated_before_adk_coercion(monkeypatch, settings, change):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="submit_review", arguments={**assessment("STOP"), **change}),
            submit("CONTINUE", call_id="retry"),
        ],
    )
    result = asyncio.run(run_critic(settings, task()))
    assert not result.escalated
    assert len(captured) == 2
    assert "last_review_error" in json.dumps(captured[1]["messages"])


def test_malformed_legacy_retry_switches_to_flat_fields(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="submit_review", arguments={"review_json": '{"decision":}'}),
            submit("CONTINUE", call_id="retry"),
        ],
    )
    result = asyncio.run(run_critic(settings, task()))
    assert not result.escalated
    assert len(captured) == 2
    assert "line 1, column" in json.dumps(captured[1]["messages"])
    assert image_in(captured[0]) == image_in(captured[1])


def test_missing_review_fields_are_actionable():
    with pytest.raises(ReviewValidationError, match="Missing required review fields: decision"):
        data = assessment()
        del data["decision"]
        validate_review(data, 1)


def test_retry_context_does_not_repeat_invalid_review_payload(monkeypatch, settings):
    bad = '{"decision": BROKEN_REVIEW_SENTINEL}'
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="submit_review", arguments={"review_json": bad}),
            submit("CONTINUE", call_id="retry"),
        ],
    )
    result = asyncio.run(run_critic(settings, task()))
    assert not result.escalated
    retry = json.dumps(captured[1]["messages"])
    assert "BROKEN_REVIEW_SENTINEL" not in retry
    assert "last_review_error" in retry
    assert "line 1, column" in retry
    assert image_in(captured[0]) == image_in(captured[1])
    assert "BROKEN_REVIEW_SENTINEL" in json.dumps(result.trace)
