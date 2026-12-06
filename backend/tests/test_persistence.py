import asyncio
import json
import sqlite3
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from test_critic import assessment, submit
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


def test_terminal_commit_survives_projection_failure(monkeypatch, settings, tmp_path):
    store = make_store(tmp_path, settings)
    original_project = store.project

    def fail_final_projection(run_id):
        if store.get_run(run_id)["status"] == "completed":
            raise OSError("Simulated interruption after terminal DB commit.")
        original_project(run_id)

    with monkeypatch.context() as patch:
        patch.setattr(store, "project", fail_final_projection)
        with pytest.raises(OSError, match="terminal DB commit"):
            completed_run(patch, settings, store)
    run = store.list_runs()[0]
    assert run["status"] == "completed"
    run_id = run["id"]
    path = store.run_path(run_id)
    trace = store.raw_events(run_id)
    assert [e["status"] for e in trace if e["kind"] == "run_end"] == ["completed"]
    assert summary(path)["status"] == "running"
    store.reconcile()
    assert store.raw_events(run_id) == trace
    assert summary(path)["status"] == "completed"
    assert verify_run(path)["rounds"] == 2


def test_reconcile_review_committed_before_summary_checkpoint(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Review checkpoint"))
        journal.start()
        journal.emit("message", 0, author="user", subject="Review checkpoint", style="")
        journal.emit("round_started", 1)
        png = Canvas().png_bytes()
        digest = sha256(png).hexdigest()
        journal.png_file("round_001.png", png, immutable=True)
        journal.emit("snapshot", 1, author="painter", image_sha256=digest, painter_summary="Drawn")
        journal.emit("turn_end", 1, author="painter", model_requests=1)
        journal.emit("model_request", 1, author="critic", number=1, turn_request=1)
        review = {**assessment(), "image_sha256": digest}
        journal.json_file("review_001.json", review, immutable=True)
        journal.emit("review", 1, author="critic", review=review, duration_ms=10)
        assert store.get_run(journal.path.name)["summary"]["rounds_completed"] == 0
    store.reconcile()
    manifest = summary(journal.path)
    assert manifest["status"] == "interrupted"
    assert manifest["rounds_completed"] == 1
    assert manifest["rounds"][0]["decision"] == "CONTINUE"
    assert manifest["rounds"][0]["image_sha256"] == digest
    assert store.list_rounds(journal.path.name)[0]["status"] == "reviewed"


def test_competing_start_during_native_model_request(monkeypatch, settings, tmp_path):
    from google.adk.models.lite_llm import LiteLLMClient

    store = make_store(tmp_path, settings)
    entered = asyncio.Event()
    release = asyncio.Event()
    replies = iter([drawing(), response("Blue"), submit("STOP")])

    async def complete(*args, **kwargs):
        entered.set()
        await release.wait()
        return next(replies)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)

    async def exercise():
        engine = AdkPaintingEngine(settings, store.root)
        task = asyncio.create_task(engine.run(RunRequest("First")))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            assert store.list_runs()[0]["status"] == "running"
            with pytest.raises(ActiveRunError):
                await AdkPaintingEngine(settings, store.root).run(RunRequest("Competing"))
            assert len(store.list_runs()) == 1
        finally:
            release.set()
            result = await task
        assert verify_run(result.path)["rounds"] == 1

    asyncio.run(exercise())


@pytest.mark.parametrize("existing_empty_file", [False, True])
def test_first_history_read_initializes_empty_store(tmp_path, existing_empty_file):
    store = SQLiteRunStore(tmp_path / "new" / "runs")
    if existing_empty_file:
        store.database.parent.mkdir(parents=True)
        store.database.touch()
    assert store.list_runs() == []
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert SQLiteRunStore(store.root).list_runs() == []
    with pytest.raises(KeyError, match="Unknown run"):
        store.get_run(uuid4().hex)
    assert not list(store.root.iterdir())


def test_first_detail_read_initializes_empty_store(tmp_path):
    store = SQLiteRunStore(tmp_path / "new" / "runs")
    with pytest.raises(KeyError, match="Unknown run"):
        store.get_run(uuid4().hex)
    assert store.list_runs() == []


def test_read_does_not_reconcile_abandoned_run_or_accept_wrong_layout(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Queued"))
        reader = SQLiteRunStore(store.root)
        assert reader.list_runs()[0]["status"] == "queued"
        assert reader.get_run(journal.path.name)["status"] == "queued"
    assert reader.list_runs()[0]["status"] == "queued"
    assert reader.raw_events(journal.path.name) == []
    with pytest.raises(RuntimeError, match="another output layout"):
        SQLiteRunStore(store.root.parent).list_runs()
    store.reconcile()
    assert reader.get_run(journal.path.name)["status"] == "interrupted"


def test_first_read_rejects_unsupported_schema_version(tmp_path):
    store = SQLiteRunStore(tmp_path / "runs")
    with sqlite3.connect(store.database) as db:
        db.execute("PRAGMA user_version = 999")
    with pytest.raises(RuntimeError, match="Unsupported database schema version"):
        store.list_runs()


def make_reviewed_round(store, decision="CONTINUE"):
    journal = store.create(uuid4().hex, RunRequest("Lifecycle"))
    journal.start()
    journal.emit("message", 0, author="user", subject="Lifecycle", style="")
    journal.emit("round_started", 1)
    journal.emit("turn_start", 1, author="painter")
    png = Canvas().png_bytes()
    digest = sha256(png).hexdigest()
    journal.png_file("round_001.png", png, immutable=True)
    journal.emit("snapshot", 1, author="painter", image_sha256=digest, painter_summary="Drawn")
    journal.emit("turn_end", 1, author="painter", model_requests=1)
    journal.emit("turn_start", 1, author="critic")
    review = {**assessment(decision), "image_sha256": digest}
    journal.json_file("review_001.json", review, immutable=True)
    journal.emit("review", 1, author="critic", review=review, duration_ms=10)
    journal.emit("turn_end", 1, author="critic")
    return journal


def test_round_completion_is_unique_and_required_before_next_round(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = make_reviewed_round(store)
        run_id = journal.path.name
        before = store.raw_events(run_id)
        with pytest.raises(RuntimeError, match="completed CONTINUE"):
            journal.emit("round_started", 2)
        assert store.raw_events(run_id) == before
        assert len(store.list_rounds(run_id)) == 1
        journal.emit("round_completed", 1)
        committed = store.raw_events(run_id)
        with pytest.raises(RuntimeError, match="already exists"):
            journal.emit("round_completed", 1)
        assert store.raw_events(run_id) == committed
        journal.emit("round_started", 2)
        assert store.raw_events(run_id)[-1]["sequence"] == len(committed) + 1
        assert [r["status"] for r in store.list_rounds(run_id)] == ["reviewed", "pending"]
    store.reconcile()


def test_stop_review_prevents_starting_another_round(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = make_reviewed_round(store, "STOP")
        journal.emit("round_completed", 1)
        trace = store.raw_events(journal.path.name)
        with pytest.raises(RuntimeError, match="completed CONTINUE"):
            journal.emit("round_started", 2)
        assert store.raw_events(journal.path.name) == trace
    store.reconcile()


def test_terminal_completion_requires_round_completed_event(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = make_reviewed_round(store, "STOP")
        run_id = journal.path.name
        manifest = store.get_run(run_id)["summary"]
        manifest.update(
            status="completed", stop_reason="critic_approved", rounds_completed=1, active_round=1
        )
        trace = store.raw_events(run_id)
        with pytest.raises(RuntimeError, match="one completion event per round"):
            journal.finish(manifest)
        assert store.get_run(run_id)["status"] == "running"
        assert store.raw_events(run_id) == trace
        assert not journal.terminal
        journal.emit("round_completed", 1)
        journal.finish(manifest)
        assert store.get_run(run_id)["status"] == "completed"
        assert store.raw_events(run_id)[-1]["sequence"] == len(trace) + 2


def test_round_completion_before_review_rolls_back(settings, tmp_path):
    store = make_store(tmp_path, settings)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Incomplete"))
        journal.start()
        journal.emit("round_started", 1)
        trace = store.raw_events(journal.path.name)
        with pytest.raises(RuntimeError, match="requires a review"):
            journal.emit("round_completed", 1)
        assert store.raw_events(journal.path.name) == trace
    store.reconcile()


def test_integrity_summary_preserves_history_and_accumulates_affected_rounds(
    monkeypatch, settings, tmp_path
):
    store = make_store(tmp_path, settings)
    result = completed_run(monkeypatch, settings, store)
    run_id = result.path.name
    original = store.get_run(run_id)["summary"]
    (result.path / "round_001.png").unlink()
    store.reconcile()
    first = store.get_run(run_id)["summary"]
    assert first["rounds_completed"] == original["rounds_completed"] == 2
    assert first["rounds"] == original["rounds"]
    assert first["artifact_integrity"] == {
        "status": "failed",
        "affected_rounds": [1],
        "valid_reviewed_rounds": 1,
    }
    cursor = store.events_after(run_id)[-1]["id"]
    (result.path / "review_002.json").write_text("{}")
    store.reconcile()
    second = store.get_run(run_id)["summary"]
    assert second["rounds"] == original["rounds"]
    assert second["rounds_completed"] == 2
    assert second["artifact_integrity"] == {
        "status": "failed",
        "affected_rounds": [1, 2],
        "valid_reviewed_rounds": 0,
    }
    replay = store.events_after(run_id, cursor)
    assert len(replay) == 1
    assert replay[0]["type"] == "run.failed"
    assert replay[0]["payload"]["artifact_integrity"] == second["artifact_integrity"]
    assert summary(result.path) == second
    trace = store.raw_events(run_id)
    store.reconcile()
    assert store.raw_events(run_id) == trace


def test_integrity_summary_backfills_existing_v1_error_without_duplicate_event(
    monkeypatch, settings, tmp_path
):
    store = make_store(tmp_path, settings)
    result = completed_run(monkeypatch, settings, store)
    run_id = result.path.name
    (result.path / "round_001.png").unlink()
    store.reconcile()
    manifest = store.get_run(run_id)["summary"]
    integrity = manifest.pop("artifact_integrity")
    with store.connection(write=True) as db:
        db.execute(
            "UPDATE painting_run SET summary_json = ? WHERE id = ?",
            (json.dumps(manifest), run_id),
        )
    trace = store.raw_events(run_id)
    store.reconcile()
    assert store.get_run(run_id)["summary"]["artifact_integrity"] == integrity
    assert store.raw_events(run_id) == trace


def test_unknown_run_event_reads_match_detail_contract(settings, tmp_path):
    store = make_store(tmp_path, settings)
    unknown = uuid4().hex
    for read in (store.get_run, store.raw_events, store.events_after, store.list_rounds):
        with pytest.raises(KeyError, match="Unknown run"):
            read(unknown)
        with pytest.raises(ValueError, match="Invalid run ID"):
            read("../outside")
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Empty"))
        assert store.raw_events(journal.path.name) == store.events_after(journal.path.name) == []
    store.reconcile()
