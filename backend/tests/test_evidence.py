import asyncio
import json
from dataclasses import replace
from pathlib import Path

import pytest
from test_critic import submit
from test_painter import fake_provider, response
from test_workflow import circle, drawing

from app.domain.painting import RunRequest
from app.infrastructure.agents.evidence import (
    COURSE_API_BASE,
    COURSE_MODEL,
    EvidenceError,
    provenance,
    verify_run,
)
from app.infrastructure.agents.workflow import AdkPaintingEngine
from app.verify_run import main


@pytest.fixture
def completed(monkeypatch, settings, tmp_path):
    fake_provider(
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
    return asyncio.run(AdkPaintingEngine(settings, tmp_path).run(RunRequest("Circle"))).path


def test_evidence_verifier_cli(completed, capsys):
    assert main([str(completed), "--require-current-source"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verified"] is True
    assert data["rounds"] == 2
    assert data["model_requests"] == 6
    assert data["stop_reason"] == "critic_approved"
    assert data["source_matches_current"] is True
    manifest = json.loads((completed / "summary.json").read_text())
    assert manifest["batch_enabled"] is True
    assert manifest["evidence_version"] == 1
    assert len(manifest["provenance"]["source_sha256"]) == 64
    assert len(manifest["provenance"]["painter_instruction_sha256"]) == 64


@pytest.mark.parametrize(
    "corruption",
    [
        "image",
        "review",
        "missing_log",
        "request_hash",
        "prior_hash",
        "sequence",
        "decision",
        "extra_png",
        "transport_counter",
        "transport_attempt",
        "transport_marker",
        "missing_transport_marker",
        "transport_max_attempts",
        "transport_deadline",
        "transport_duration",
    ],
)
def test_reject_inconsistent_bundle(completed, corruption):
    if corruption == "image":
        (completed / "round_002.png").write_bytes((completed / "round_001.png").read_bytes())
    elif corruption == "review":
        path = completed / "review_002.json"
        data = json.loads(path.read_text())
        data["rationale"] = "Altered assessment"
        path.write_text(json.dumps(data))
    elif corruption == "missing_log":
        (completed / "conversation.log").unlink()
    elif corruption == "decision":
        path = completed / "summary.json"
        data = json.loads(path.read_text())
        data["stop_reason"] = "max_rounds"
        path.write_text(json.dumps(data))
    elif corruption in ("transport_counter", "transport_marker", "missing_transport_marker"):
        path = completed / "summary.json"
        data = json.loads(path.read_text())
        if corruption == "transport_counter":
            data["provider_attempts"] += 1
        elif corruption == "transport_marker":
            data["transport_evidence_version"] = 0
        else:
            del data["transport_evidence_version"]
        path.write_text(json.dumps(data))
    elif corruption == "extra_png":
        (completed / "round_003.png").write_bytes((completed / "round_001.png").read_bytes())
    else:
        path = completed / "events.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()]
        if corruption == "sequence":
            events[-1]["sequence"] += 1
        elif corruption in ("transport_attempt", "transport_deadline", "transport_max_attempts"):
            attempt = next(e for e in events if e["kind"] == "model_attempt")
            if corruption == "transport_attempt":
                attempt["attempt"] = 2
            elif corruption == "transport_deadline":
                attempt["attempt_timeout_seconds"] = 9999
            else:
                request = next(e for e in events if e["kind"] == "model_request")
                request["max_attempts"] = attempt["max_attempts"] = 5
        elif corruption == "transport_duration":
            result = next(e for e in events if e["kind"] == "model_result")
            result["elapsed_seconds"] = float("inf")
        else:
            critic = next(
                e
                for e in events
                if e["kind"] == "model_request"
                and e["author"] == "critic"
                and e["round_number"] == 2
            )
            key = "image_sha256" if corruption == "request_hash" else "previous_image_sha256"
            critic[key] = "0" * 64
        path.write_text("".join(json.dumps(e) + "\n" for e in events))
    with pytest.raises(EvidenceError):
        verify_run(completed)


def test_provenance_changes_with_effective_prompt():
    first = provenance("Painter", "Critic")
    assert first == provenance("Painter", "Critic")
    second = provenance("Painter changed", "Critic")
    assert first["source_sha256"] == second["source_sha256"]
    assert first["painter_instruction_sha256"] != second["painter_instruction_sha256"]


def test_current_source_gate_rejects_historical_bundle(completed, capsys):
    path = completed / "summary.json"
    data = json.loads(path.read_text())
    data["provenance"]["source_sha256"] = "0" * 64
    path.write_text(json.dumps(data))
    assert verify_run(completed)["source_matches_current"] is False
    assert main([str(completed), "--require-current-source"]) == 1
    assert "source fingerprint" in capsys.readouterr().err


def test_verifier_refuses_incomplete_run(completed, capsys):
    path = completed / "summary.json"
    data = json.loads(path.read_text())
    data["status"] = "interrupted"
    path.write_text(json.dumps(data))
    assert main([str(completed)]) == 1
    assert "not completed" in capsys.readouterr().err


@pytest.mark.parametrize("invalid", [{"rationale": ""}, {"issues": "not an array"}])
def test_consistently_recorded_invalid_review_is_rejected(completed, invalid):
    path = completed / "review_002.json"
    review = json.loads(path.read_text())
    review.update(invalid)
    path.write_text(json.dumps(review))
    for name in ("events.jsonl", "conversation.log"):
        path = completed / name
        entries = [json.loads(line) for line in path.read_text().splitlines()]
        for entry in entries:
            if entry["kind"] == "review" and entry["round_number"] == 2:
                entry["review"] = review
        path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
    with pytest.raises(EvidenceError, match="saved review violates the review schema"):
        verify_run(completed)


@pytest.fixture
def assignment_bundle(monkeypatch, settings, tmp_path):
    course_settings = replace(settings, model_id=COURSE_MODEL, api_base=COURSE_API_BASE)
    fake_provider(monkeypatch, [drawing(), response("Background"), submit("STOP")])
    return asyncio.run(AdkPaintingEngine(course_settings, tmp_path).run(RunRequest("Circle"))).path


def test_assignment_configuration_gate(assignment_bundle, capsys):
    assert main([str(assignment_bundle), "--require-current-source", "--require-assignment"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["assignment_configuration_matches"] is True


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model_id", "openai/other-model"),
        ("api_base", None),
        ("lock_sha256", "0" * 64),
        ("python", "3.10.0"),
        ("packages", {"google-adk": "2.0.0", "litellm": "1.109.1", "pillow": "13.0.0"}),
    ],
)
def test_assignment_gate_rejects_mismatched_metadata(assignment_bundle, field, value):
    path = assignment_bundle / "summary.json"
    manifest = json.loads(path.read_text())
    target = manifest if field == "model_id" else manifest["provenance"]
    target[field] = value
    path.write_text(json.dumps(manifest))
    assert verify_run(assignment_bundle)["assignment_configuration_matches"] is False
    with pytest.raises(EvidenceError, match="assignment configuration"):
        verify_run(assignment_bundle, require_assignment=True)


def test_historical_bundle_is_accepted_without_assignment_gate():
    path = Path(__file__).resolve().parents[2] / "examples" / "robot-portrait"
    result = verify_run(path)
    assert result["rounds"] == 2
    assert result["assignment_configuration_matches"] is False
    with pytest.raises(EvidenceError, match="assignment configuration"):
        verify_run(path, require_assignment=True)


def test_provenance_does_not_record_arbitrary_endpoint_secrets():
    recorded = provenance("Painter", "Critic", api_base="https://secret@example.org/v1?key=private")
    assert recorded["api_base"] is None
    assert "private" not in json.dumps(recorded)
    assert "secret" not in json.dumps(recorded)


@pytest.mark.parametrize("field", ["subject", "style"])
def test_verifier_rejects_task_changed_in_summary(completed, field):
    path = completed / "summary.json"
    manifest = json.loads(path.read_text())
    manifest[field] = "Different task"
    path.write_text(json.dumps(manifest))
    with pytest.raises(EvidenceError, match="Original user task"):
        verify_run(completed)


def test_verifier_rejects_refinement_starting_from_wrong_image(completed):
    path = completed / "events.jsonl"
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    first_refinement = next(
        entry
        for entry in entries
        if entry["kind"] == "model_request"
        and entry["author"] == "painter"
        and entry["round_number"] == 2
        and entry["turn_request"] == 1
    )
    first_refinement["image_sha256"] = "0" * 64
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
    with pytest.raises(
        EvidenceError, match="Painter did not start from the previous reviewed image"
    ):
        verify_run(completed)
