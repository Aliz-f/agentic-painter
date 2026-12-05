import asyncio
import json

import pytest

from app import painter_demo
from app.infrastructure.agents.painter import PainterRequest
from app.infrastructure.canvas import Canvas


def result():
    canvas = Canvas()
    canvas.fill_background("#123456")
    return painter_demo.PaintingResult(
        png=canvas.png_bytes(),
        summary="Visible summary",
        revision=1,
        trace=[{"kind": "message", "author": "painter", "text": "Visible summary"}],
        tool_calls=1,
        successful_tools=1,
        model_id="openai/test-model",
    )


def test_bundle_is_unique_and_exact(tmp_path):
    painting = result()
    first = painter_demo.save_result(painting, tmp_path)
    second = painter_demo.save_result(painting, tmp_path)
    assert first != second
    assert {p.name for p in first.iterdir()} == {
        "painting.png",
        "conversation.jsonl",
        "summary.json",
    }
    assert (first / "painting.png").read_bytes() == painting.png
    metadata = json.loads((first / "summary.json").read_text())
    assert metadata["status"] == "completed"
    assert metadata["image_sha256"] == painter_demo.snapshot_sha256(painting.png)
    assert metadata["successful_tools"] == 1
    assert json.loads((first / "conversation.jsonl").read_text()) == painting.trace[0]


def test_safe_trace_redacts_nested_strings_and_omits_bytes():
    assert painter_demo._safe({"key": ["secret123", {"secret123": b"binary"}]}, "secret123") == {
        "key": ["[REDACTED]", {"[REDACTED]": "[omitted non-JSON value]"}]
    }


@pytest.mark.parametrize(
    "limits",
    [
        {"max_llm_calls": 0},
        {"max_tool_calls": 301},
        {"timeout_seconds": 0},
        {"max_llm_calls": True},
    ],
)
def test_invalid_limits_rejected_before_provider(settings, limits):
    with pytest.raises(ValueError):
        asyncio.run(painter_demo.run_painter(settings, PainterRequest("Test"), **limits))


def test_cli_saves_success(monkeypatch, settings, tmp_path, capsys):
    monkeypatch.setattr(painter_demo, "load_settings", lambda: settings)

    async def fake_run(settings, request, **kwargs):
        assert request.subject == "Test"
        assert kwargs["enable_batch"] is False
        journal = kwargs["journal"]
        journal.start()
        journal.checkpoint(result().png, {"status": "completed"})
        return result()

    monkeypatch.setattr(painter_demo, "run_painter", fake_run)
    assert (
        painter_demo.main(["--subject", "Test", "--output-dir", str(tmp_path), "--no-batch"]) == 0
    )
    assert len(list(tmp_path.iterdir())) == 1
    assert "PASS" in capsys.readouterr().out


def test_cli_failure_before_journal_does_not_publish(monkeypatch, settings, tmp_path, capsys):
    monkeypatch.setattr(painter_demo, "load_settings", lambda: settings)

    async def failed(*args, **kwargs):
        raise RuntimeError("sensitive provider detail")

    monkeypatch.setattr(painter_demo, "run_painter", failed)
    assert painter_demo.main(["--subject", "Test", "--output-dir", str(tmp_path)]) == 1
    assert list(tmp_path.iterdir()) == []
    assert "sensitive provider detail" not in capsys.readouterr().err



def test_reused_journal_has_isolated_snapshot_index(tmp_path):
    journal = painter_demo.DemoJournal(tmp_path, progress=False, snapshots=True)
    canvas = Canvas()
    journal.start()
    first = journal.path
    journal.checkpoint(canvas.png_bytes(), {"status": "running", "revision": 0})
    canvas.fill_background("#000000")
    journal.checkpoint(canvas.png_bytes(), {"status": "completed", "revision": 1})
    journal.start()
    assert journal.path != first
    journal.checkpoint(Canvas().png_bytes(), {"status": "running", "revision": 0})
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert [entry["revision"] for entry in metadata["snapshots"]] == [0]
    assert (journal.path / metadata["snapshots"][0]["file"]).exists()


def test_malformed_provider_data_can_be_logged_as_valid_json(tmp_path):
    journal = painter_demo.DemoJournal(tmp_path, progress=False)
    journal.start()
    item = painter_demo._safe(
        {"kind": "message", "text": "broken\ud800", "number": float("nan")}, "secret"
    )
    journal.append(item)
    journal.checkpoint(Canvas().png_bytes(), {"status": "running", "item": item})
    assert json.loads((journal.path / "conversation.jsonl").read_text()) == item
    assert json.loads((journal.path / "summary.json").read_text())["item"] == item
    assert item["number"] == "[omitted nonfinite number]"
