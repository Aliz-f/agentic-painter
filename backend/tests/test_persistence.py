import asyncio
import json
import sqlite3
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from test_critic import submit
from test_painter import fake_provider, response
from test_workflow import circle, drawing, events, summary

from app.application.runs import ActiveRunError, RunService
from app.domain.painting import RunRequest
from app.infrastructure.agents.evidence import EvidenceError, verify_run
from app.infrastructure.agents.workflow import AdkPaintingEngine
from app.infrastructure.canvas import Canvas
from app.infrastructure.persistence.sqlite import SQLiteRunStore


def make_store(tmp_path, settings):
    return SQLiteRunStore(tmp_path / "runs", settings.api_key)


def completed_run(monkeypatch, settings, store):
    fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Blue"),
            submit(),
            circle(),
            response("Red circle"),
            submit("STOP", 2, call_id="review2"),
        ],
    )
    return asyncio.run(
        RunService(AdkPaintingEngine(settings, store.root), store).run(
            RunRequest("Circle", "Simple")
        )
    )


def test_native_run_persists_exact_artifacts_and_replay(monkeypatch, settings, tmp_path):
    store = make_store(tmp_path, settings)
    result = completed_run(monkeypatch, settings, store)
    run_id = result.path.name
    row = store.get_run(run_id)
    assert row["status"] == "completed"
    assert row["created_at"] <= row["started_at"] <= row["finished_at"]
    assert row["summary"] == summary(result.path)
    assert row["summary"]["created_at"] == row["created_at"]
    rounds = store.list_rounds(run_id)
    assert [r["status"] for r in rounds] == ["reviewed", "reviewed"]
    assert [r["critic_feedback"]["decision"] for r in rounds] == ["CONTINUE", "STOP"]
    assert rounds[0]["painter_summary"] == "Blue"
    for r in rounds:
        png = store.read_image(run_id, r["round_number"])
        assert png == (result.path / r["image_path"]).read_bytes()
        assert sha256(png).hexdigest() == r["image_sha256"]
    assert store.raw_events(run_id) == events(result.path)
    all_events = store.events_after(run_id)
    first = store.events_after(run_id, limit=3)
    assert first + store.events_after(run_id, first[-1]["id"]) == all_events
    assert [e["id"] for e in all_events] == list(range(1, len(all_events) + 1))
    assert all_events[0]["type"] == "run.started"
    assert all_events[0]["round_number"] is None
    assert all_events[-1]["type"] == "run.completed"
    assert sum(e["type"] == "round.started" for e in all_events) == 2
    assert sum(e["type"] == "round.completed" for e in all_events) == 2
    assert verify_run(result.path, require_current_source=True)["rounds"] == 2


def test_queued_reservation_blocks_competing_store_and_recovers_on_abandonment(settings, tmp_path):
    store = make_store(tmp_path, settings)
    service = RunService(AdkPaintingEngine(settings, store.root), store)
    other = make_store(tmp_path, settings)
    with service.reserve(RunRequest("Queued")) as prepared:
        run_id = prepared.run_id
        assert other.get_run(run_id)["status"] == "queued"
        assert not other.raw_events(run_id)
        with pytest.raises(ActiveRunError):
            with RunService(AdkPaintingEngine(settings, other.root), other).reserve(
                RunRequest("Other")
            ):
                pytest.fail("Second owner entered")
        with pytest.raises(ActiveRunError):
            other.reconcile()
    assert store.get_run(run_id)["stop_reason"] == "reservation_abandoned"
    assert store.events_after(run_id)[0]["type"] == "run.interrupted"
    with pytest.raises(RuntimeError, match="no longer executable"):
        asyncio.run(prepared.execute())
    with service.reserve(RunRequest("Next")) as second:
        assert second.run_id != run_id
    assert len(store.list_runs()) == 2


def test_cross_process_lock_and_crash_reconciliation(tmp_path, settings):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        code = (
            "from pathlib import Path; from app.infrastructure.persistence.sqlite import SQLiteRunStore;"
            "from app.application.runs import ActiveRunError\n"
            "try:\n with SQLiteRunStore(Path(__import__('sys').argv[1])).exclusive(): pass\n"
            "except ActiveRunError: raise SystemExit(7)\n"
        )
        result = subprocess.run([sys.executable, "-c", code, str(store.root)], check=False)
        assert result.returncode == 7
    run_id = uuid4().hex
    crash = """
import os, sys
from pathlib import Path
from app.domain.painting import RunRequest
from app.infrastructure.persistence.sqlite import SQLiteRunStore
store = SQLiteRunStore(Path(sys.argv[1]))
with store.exclusive():
    journal = store.create(sys.argv[2], RunRequest("Crash"))
    journal.start()
    journal.emit("message", 0, author="user", subject="Crash", style="")
    journal.emit("round_started", 1)
    os._exit(0)
"""
    subprocess.run([sys.executable, "-c", crash, str(store.root), run_id], check=True)
    assert store.get_run(run_id)["status"] == "running"
    store.reconcile()
    assert store.get_run(run_id)["status"] == "interrupted"
    assert store.get_run(run_id)["stop_reason"] == "process_restart"
    assert store.list_rounds(run_id)[0]["status"] == "incomplete"
    assert store.raw_events(run_id)[-1]["kind"] == "run_end"
    assert summary(store.run_path(run_id))["status"] == "interrupted"
    original = store.raw_events(run_id)
    store.reconcile()
    assert store.raw_events(run_id) == original


@pytest.mark.parametrize("started", [False, True])
def test_restart_preserves_orphan_artifact_without_inventing_review(settings, tmp_path, started):
    store = make_store(tmp_path, settings)
    run_id = uuid4().hex
    with store.exclusive():
        journal = store.create(run_id, RunRequest("Crash"))
        if started:
            journal.start()
            journal.emit("message", 0, author="user", subject="Crash", style="")
            journal.emit("round_started", 1)
        png = Canvas().png_bytes()
        journal.png_file("round_001.png", png, immutable=True)
        (journal.path / ".round_002.png.dead.tmp").write_bytes(b"unfinished")
    store.reconcile()
    row = store.get_run(run_id)
    assert row["status"] == "interrupted"
    assert row["summary"]["rounds_completed"] == 0
    assert not (journal.path / "round_001.png").exists()
    orphan = next((journal.path / "quarantine").glob("*-round_001.png"))
    assert orphan.read_bytes() == png
    assert len(list((journal.path / "quarantine").iterdir())) == 2
    assert all(r["status"] == "incomplete" for r in store.list_rounds(run_id))


@pytest.mark.parametrize("artifact", ["round_001.png", "review_002.json"])
def test_missing_or_corrupt_referenced_artifacts_mark_failed(
    monkeypatch, settings, tmp_path, artifact
):
    store = make_store(tmp_path, settings)
    run = completed_run(monkeypatch, settings, store)
    path = run.path / artifact
    if artifact.endswith(".png"):
        path.unlink()
    else:
        path.write_text("{}")
    store.reconcile()
    record = store.get_run(run.path.name)
    assert record["status"] == "failed"
    assert record["stop_reason"] == "artifact_integrity"
    assert "error" in {r["status"] for r in store.list_rounds(run.path.name)}
    assert store.events_after(run.path.name)[-1]["type"] == "run.failed"
    with pytest.raises(EvidenceError):
        verify_run(run.path)
    trace = store.raw_events(run.path.name)
    store.reconcile()
    assert store.raw_events(run.path.name) == trace


def test_reconcile_regenerates_projections_but_not_legacy_runs(monkeypatch, settings, tmp_path):
    store = make_store(tmp_path, settings)
    run = completed_run(monkeypatch, settings, store)
    trace = events(run.path)
    legacy = store.root / uuid4().hex
    legacy.mkdir()
    (legacy / "summary.json").write_text("legacy")
    (run.path / "events.jsonl").write_text("torn append")
    (run.path / "conversation.log").unlink()
    (run.path / "summary.json").unlink()
    (run.path / "partial.png").write_bytes(b"stale")
    store.reconcile()
    assert events(run.path) == trace
    assert verify_run(run.path)["rounds"] == 2
    assert not (run.path / "partial.png").exists()
    assert (legacy / "summary.json").read_text() == "legacy"
    assert len(store.list_runs()) == 1


def test_snapshot_metadata_and_event_are_transactional(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Snapshot"))
        journal.start()
        journal.emit("message", 0, author="user", subject="Snapshot", style="")
        journal.emit("round_started", 1)
        png = Canvas().png_bytes()
        journal.png_file("round_001.png", png, immutable=True)
        with pytest.raises(OSError, match="hash mismatch"):
            journal.emit(
                "snapshot", 1, author="painter", image_sha256="0" * 64, painter_summary="Test"
            )
        assert len(store.raw_events(journal.path.name)) == 2
        assert store.list_rounds(journal.path.name)[0]["status"] == "pending"
        journal.emit(
            "snapshot",
            1,
            author="painter",
            image_sha256=sha256(png).hexdigest(),
            painter_summary="Test",
        )
        assert store.list_rounds(journal.path.name)[0]["status"] == "snapshot_saved"
        with pytest.raises(RuntimeError):
            journal.png_file("round_001.png", b"replacement", immutable=True)
    store.reconcile()
    assert store.list_rounds(journal.path.name)[0]["status"] == "incomplete"
    assert store.read_image(journal.path.name, 1) == png


def test_db_constraints_and_safe_paths(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("First"))
        with pytest.raises(sqlite3.IntegrityError):
            store.create(uuid4().hex, RunRequest("Second"))
        with store.connection() as db:
            assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        for invalid in ("../outside", "/tmp/file", "not-a-uuid", "A" * 32):
            with pytest.raises(ValueError):
                store.run_path(invalid)
        with pytest.raises(ValueError):
            store.read_image(journal.path.name, 31)
        with pytest.raises(ValueError):
            store.events_after(journal.path.name, -1)
    with pytest.raises(RuntimeError, match="another output layout"):
        with SQLiteRunStore(store.root.parent).exclusive():
            pytest.fail("Conflicting output layout accepted")


def test_db_secret_redaction(monkeypatch, settings, tmp_path):
    store = make_store(tmp_path, settings)
    fake_provider(monkeypatch, [drawing(), response("Done " + settings.api_key), submit("STOP")])
    result = asyncio.run(
        RunService(AdkPaintingEngine(settings, store.root), store).run(
            RunRequest("Circle " + settings.api_key)
        )
    )
    assert settings.api_key not in json.dumps(store.get_run(result.path.name))
    assert settings.api_key not in json.dumps(store.raw_events(result.path.name))
    assert settings.api_key not in json.dumps(store.list_rounds(result.path.name))
    assert verify_run(result.path)["rounds"] == 1


def test_default_and_custom_database_layout(tmp_path):
    root = tmp_path / "runs"
    assert SQLiteRunStore(root).database == tmp_path / "painter.sqlite3"
    assert SQLiteRunStore(tmp_path / "custom").database == tmp_path / "custom" / "painter.sqlite3"
    assert isinstance(SQLiteRunStore(root).root, Path)
