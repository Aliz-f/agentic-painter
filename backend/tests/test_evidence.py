import asyncio
import json

import pytest
from test_critic import submit
from test_painter import fake_provider, response
from test_workflow import circle, drawing

from app.domain.painting import RunRequest
from app.infrastructure.agents.evidence import EvidenceError, provenance, verify_run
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
    elif corruption == "extra_png":
        (completed / "round_003.png").write_bytes((completed / "round_001.png").read_bytes())
    else:
        path = completed / "events.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()]
        if corruption == "sequence":
            events[-1]["sequence"] += 1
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
