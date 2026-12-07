import asyncio
import json
from hashlib import sha256
from io import BytesIO
from threading import Event
from time import monotonic, sleep
from uuid import uuid4
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient as FastAPITestClient
from google.adk.models.lite_llm import LiteLLMClient
from test_critic import submit
from test_painter import fake_provider, pixel, response
from test_workflow import circle, drawing

from app.application.run_tasks import RunTaskOwner
from app.application.runs import RunService
from app.config import ConfigurationError
from app.domain.painting import RunRequest
from app.infrastructure.agents.evidence import verify_run
from app.infrastructure.agents.workflow import AdkPaintingEngine
from app.infrastructure.persistence.export import ExportNotReady, build_export
from app.infrastructure.persistence.sqlite import SQLiteRunStore
from app.presentation.api.main import create_app
from app.presentation.api.stream import stream_events


def local_client(app):
    return FastAPITestClient(app, base_url="http://127.0.0.1:8000")


def wait_terminal(client, run_id):
    deadline = monotonic() + 10
    while monotonic() < deadline:
        reply = client.get(f"/api/v1/runs/{run_id}")
        assert reply.status_code == 200
        data = reply.json()
        if data["status"] in ("completed", "failed", "interrupted"):
            return data
        sleep(0.01)
    pytest.fail("Run did not become terminal.")


def start(client, subject="A red circle on blue"):
    reply = client.post("/api/v1/runs", json={"subject": subject})
    assert reply.status_code == 202, reply.text
    data = reply.json()
    assert data["status"] == "queued" and data["max_rounds"] == 30
    return data["run_id"]


def parse_sse(text):
    frames = []
    for block in text.split("\n\n"):
        if not block or block.startswith(":"):
            continue
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        event = json.loads(lines["data"])
        assert int(lines["id"]) == event["id"]
        assert lines["event"] == event["type"]
        frames.append(event)
    return frames


def test_native_http_run_artifacts_metrics_conversation_export_and_replay(
    monkeypatch, settings, tmp_path
):
    fake_provider(
        monkeypatch,
        [
            drawing(),
            response("Blue " + settings.api_key),
            submit(),
            circle(),
            response("Red circle"),
            submit("STOP", 2, call_id="review2"),
        ],
    )
    root = tmp_path / "runs"
    with local_client(create_app(settings=settings, output_root=root)) as client:
        assert client.get("/api/health").json() == {"status": "ok", "model_configured": True}
        assert client.get("/api/v1/runs").json() == {"items": [], "limit": 50, "offset": 0}
        run_id = start(client, "Circle " + settings.api_key)
        base = f"/api/v1/runs/{run_id}"
        run = wait_terminal(client, run_id)
        assert run["status"] == "completed" and run["stop_reason"] == "critic_approved"
        assert client.get("/api/v1/runs?limit=1").json()["items"][0]["id"] == run_id
        assert client.get("/api/v1/runs?offset=1").json()["items"] == []
        rounds = client.get(base + "/rounds").json()
        assert [r["round_number"] for r in rounds] == [1, 2]
        assert [r["critic_feedback"]["decision"] for r in rounds] == ["CONTINUE", "STOP"]
        for row in rounds:
            n = row["round_number"]
            assert client.get(base + f"/rounds/{n}").json() == row
            image = client.get(row["image_url"])
            assert image.status_code == 200 and image.headers["content-type"] == "image/png"
            assert image.content == (root / run_id / row["image_path"]).read_bytes()
            assert sha256(image.content).hexdigest() == row["image_sha256"]
            assert pixel(image.content, (100, 100)) == ((0, 0, 255) if n == 1 else (255, 0, 0))
        metrics = client.get(base + "/metrics").json()
        assert metrics["rounds_reviewed"] == metrics["rounds_completed_events"] == 2
        assert metrics["model_requests_prepared"] == 6
        assert metrics["tool_calls"] == metrics["tool_results"] == 4
        assert metrics["tool_errors"] == 0
        assert metrics["reported_successful_primitives"] == 2
        assert metrics["total_tokens"] is None
        convo = client.get(base + "/conversation").json()
        assert convo[0]["author"] == "user"
        assert any(e.get("name") == "draw_ellipse" for e in convo)
        assert convo[-1]["kind"] == "run_end"
        streamed = client.get(base + "/events")
        assert streamed.status_code == 200
        assert streamed.headers["content-type"].startswith("text/event-stream")
        all_events = parse_sse(streamed.text)
        assert [e["id"] for e in all_events] == list(range(1, len(all_events) + 1))
        assert all_events[0]["type"] == "run.started"
        assert all_events[-1]["type"] == "run.completed"
        assert [e["payload"]["image_url"] for e in all_events if e["type"] == "canvas.updated"] == [
            row["image_url"] for row in rounds
        ]
        resume = client.get(base + "/events?after=0", headers={"Last-Event-ID": "3"})
        assert parse_sse(resume.text) == all_events[3:]
        assert client.get(base + f"/events?after={all_events[-1]['id']}").status_code == 204
        # The allowlist must not recursively include arbitrary or secret files.
        (root / run_id / ".env").write_text(settings.api_key)
        (root / run_id / "unexpected.txt").write_text(settings.api_key)
        exported = client.get(base + "/export")
        assert exported.status_code == 200
        assert exported.headers["content-type"] == "application/zip"
        with ZipFile(BytesIO(exported.content)) as archive:
            assert set(archive.namelist()) == {
                "round_001.png",
                "round_002.png",
                "review_001.json",
                "review_002.json",
                "summary.json",
                "events.jsonl",
                "conversation.log",
            }
            for name in archive.namelist():
                assert settings.api_key.encode() not in archive.read(name)
                assert archive.read(name) == (root / run_id / name).read_bytes()
            extracted = tmp_path / "export" / run_id
            archive.extractall(extracted)
        assert verify_run(extracted, require_current_source=True)["rounds"] == 2
        for data in (run, rounds, metrics, convo, all_events):
            assert settings.api_key not in json.dumps(data)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"subject": ""},
        {"subject": "   "},
        {"subject": "x" * 2001},
        {"subject": 12},
        {"subject": "ok", "style": "not accepted"},
        {"subject": "ok", "max_rounds": 1},
        {"subject": "\ud800"},
    ],
)
def test_bad_post_input_is_rejected_without_allocation(settings, tmp_path, body):
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        reply = client.post(
            "/api/v1/runs", content=json.dumps(body), headers={"Content-Type": "application/json"}
        )
        assert reply.status_code == 422
        assert client.get("/api/v1/runs").json()["items"] == []


def test_missing_configuration_allows_history_but_not_start(monkeypatch, tmp_path):
    def missing():
        raise ConfigurationError("Do not return configuration details.")

    monkeypatch.setattr("app.presentation.api.main.load_settings", missing)
    with local_client(create_app(output_root=tmp_path / "runs")) as client:
        assert client.get("/api/health").json() == {"status": "ok", "model_configured": False}
        assert client.post("/api/v1/runs", json={"subject": "Circle"}).status_code == 503
        assert client.get("/api/v1/runs").json()["items"] == []


def test_missing_setting_name_is_safe_and_actionable(tmp_path):
    with local_client(create_app(output_root=tmp_path / "runs")) as client:
        health = client.get("/api/health").json()
        assert (
            health["configuration_error"] == "Set LEHMUS_API_KEY in the root .env or environment."
        )
        reply = client.post("/api/v1/runs", json={"subject": "Circle"})
        assert reply.status_code == 503
        assert reply.json()["detail"] == health["configuration_error"]


def test_unknown_ids_rounds_and_invalid_queries(settings, tmp_path):
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        base = f"/api/v1/runs/{uuid4().hex}"
        for suffix in (
            "",
            "/rounds",
            "/rounds/1",
            "/rounds/1/image",
            "/events",
            "/conversation",
            "/metrics",
            "/export",
        ):
            assert client.get(base + suffix).status_code == 404
        for path in (
            "/api/v1/runs/invalid",
            base + "/rounds/0",
            base + "/rounds/31/image",
            "/api/v1/runs?limit=101",
            "/api/v1/runs?offset=-1",
        ):
            assert client.get(path).status_code == 422


def test_active_run_rejects_competing_start_and_export_and_shutdown_interrupts(
    monkeypatch, settings, tmp_path
):
    entered = Event()

    async def blocked(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(LiteLLMClient, "acompletion", blocked)
    root = tmp_path / "runs"
    with local_client(create_app(settings=settings, output_root=root)) as client:
        run_id = start(client)
        assert entered.wait(5)
        base = f"/api/v1/runs/{run_id}"
        assert client.get(base).json()["status"] == "running"
        assert client.post("/api/v1/runs", json={"subject": "Other"}).status_code == 409
        assert client.get(base + "/export").status_code == 409
        assert client.get(base + "/rounds/1/image").status_code == 404
        assert client.get(base + "/events?after=-1").status_code == 422
        assert client.get(base + "/events?after=99999999").status_code == 422
        assert (
            client.get(base + "/events", headers={"Last-Event-ID": "secret text"}).status_code
            == 422
        )
        assert len(client.get("/api/v1/runs").json()["items"]) == 1
    store = SQLiteRunStore(root)
    assert store.get_run(run_id)["status"] == "interrupted"
    assert store.events_after(run_id)[-1]["type"] == "run.interrupted"
    with local_client(create_app(settings=settings, output_root=root)) as client:
        assert client.get(base).json()["status"] == "interrupted"
        assert client.get(base + "/export").status_code == 200


def test_api_can_read_while_cli_owns_store_and_reject_start(settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("CLI queued"))
        with local_client(create_app(settings=settings, output_root=store.root)) as client:
            assert client.get("/api/health").status_code == 200
            assert client.get(f"/api/v1/runs/{journal.path.name}").json()["status"] == "queued"
            assert client.post("/api/v1/runs", json={"subject": "Other"}).status_code == 409
        assert store.get_run(journal.path.name)["status"] == "queued"
    store.reconcile()


def test_startup_reconciles_abandoned_run_without_provider(settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Abandoned"))
        journal.start()
    with local_client(create_app(settings=settings, output_root=store.root)) as client:
        row = client.get(f"/api/v1/runs/{journal.path.name}").json()
        assert row["status"] == "interrupted" and row["stop_reason"] == "process_restart"


def test_api_failure_is_persisted_and_does_not_expose_provider_text(
    monkeypatch, settings, tmp_path
):
    async def fail(*args, **kwargs):
        raise RuntimeError("Private exception " + settings.api_key)

    monkeypatch.setattr(LiteLLMClient, "acompletion", fail)
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        run_id = start(client)
        row = wait_terminal(client, run_id)
        assert row["status"] == "failed"
        assert settings.api_key not in json.dumps(row)
        base = f"/api/v1/runs/{run_id}"
        trace = parse_sse(client.get(base + "/events").text)
        assert trace[-1]["type"] == "run.failed"
        assert settings.api_key not in json.dumps(trace)
        assert client.get(base + "/export").status_code == 200


def test_integrity_failure_replay_and_export_rejection(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [drawing(), response("Blue"), submit("STOP")])
    root = tmp_path / "runs"
    with local_client(create_app(settings=settings, output_root=root)) as client:
        run_id = start(client)
        base = f"/api/v1/runs/{run_id}"
        assert wait_terminal(client, run_id)["status"] == "completed"
        previous = parse_sse(client.get(base + "/events").text)
        (root / run_id / "round_001.png").write_bytes(b"corrupted")
        assert client.get(base + "/rounds/1/image").status_code == 500
        assert client.get(base + "/export").status_code == 500
    with local_client(create_app(settings=settings, output_root=root)) as client:
        assert client.get(base).json()["status"] == "failed"
        replay = parse_sse(client.get(base + "/events").text)
        assert replay[:-1] == previous
        assert replay[-2]["type"] == "run.completed" and replay[-1]["type"] == "run.failed"
        assert (
            parse_sse(
                client.get(
                    base + "/events", headers={"Last-Event-ID": str(previous[-1]["id"])}
                ).text
            )
            == replay[-1:]
        )
        assert client.get(base + "/rounds/1").json()["image_url"] is None
        assert client.get(base + "/export").status_code == 500


def test_live_sse_cursor_disconnect_heartbeat_and_no_gap(monkeypatch, settings, tmp_path):
    entered = asyncio.Event()
    release = asyncio.Event()
    replies = iter([drawing(), response("Blue"), submit("STOP")])

    async def blocked(*args, **kwargs):
        entered.set()
        await release.wait()
        return next(replies)

    async def connected():
        return False

    monkeypatch.setattr(LiteLLMClient, "acompletion", blocked)
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    owner = RunTaskOwner(RunService(AdkPaintingEngine(settings, store.root), store))

    async def exercise():
        run_id = await owner.start(RunRequest("Circle"))
        await asyncio.wait_for(entered.wait(), 5)
        initial = store.event_window(run_id)[1]
        stream = stream_events(store, run_id, 0, connected, poll_seconds=0.001, heartbeat_seconds=0)
        first = []
        for _ in range(initial):
            first += parse_sse(await asyncio.wait_for(anext(stream), 5))
        assert first[-1]["id"] == initial
        assert await asyncio.wait_for(anext(stream), 5) == ": heartbeat\n\n"
        await stream.aclose()
        assert not owner.task.done()
        assert store.get_run(run_id)["status"] == "running"
        # Resume at the last delivered cursor, then let the native model proceed.
        release.set()
        remaining = []
        async for frame in stream_events(store, run_id, initial, connected, poll_seconds=0.001):
            remaining += parse_sse(frame)
        await owner.task
        assert remaining[-1]["type"] == "run.completed"
        assert [e["id"] for e in first + remaining] == list(range(1, len(first + remaining) + 1))
        await owner.close()

    asyncio.run(asyncio.wait_for(exercise(), 10))


def test_background_reservation_survives_cancelled_request_and_releases_on_close(
    monkeypatch, settings, tmp_path
):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    owner = RunTaskOwner(RunService(AdkPaintingEngine(settings, store.root), store))
    entered = asyncio.Event()

    async def blocked(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(LiteLLMClient, "acompletion", blocked)

    async def exercise():
        request = asyncio.create_task(owner.start(RunRequest("Accepted")))
        await asyncio.sleep(0)
        # Shielded handshake continues even if the request task disappears.
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request
        await asyncio.wait_for(entered.wait(), 5)
        assert len(store.list_runs()) == 1
        await owner.close()
        assert store.list_runs()[0]["status"] == "interrupted"

    asyncio.run(asyncio.wait_for(exercise(), 10))


def test_replay_drains_multiple_windows_when_events_arrive_during_delivery(
    monkeypatch, settings, tmp_path
):
    monkeypatch.setattr("app.presentation.api.stream.PAGE_SIZE", 3)
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)

    async def connected():
        return False

    async def exercise():
        with store.exclusive():
            journal = store.create(uuid4().hex, RunRequest("Replay"))
            journal.start()
            run_id = journal.path.name
            journal.emit("message", 0, author="user", subject="Replay", style="")
            for n in range(6):
                journal.emit("message", 0, author="painter", text=f"Before {n}")
            stream = stream_events(store, run_id, 0, connected, poll_seconds=0.001)
            received = parse_sse(await anext(stream))
            assert received[0]["id"] == 1
            # Commit more events and a terminal transition while the original
            # high-water window is still being delivered.
            for n in range(5):
                journal.emit("message", 0, author="painter", text=f"After {n}")
            journal.abort_if_active("interrupted", "test_interrupt")
            async for frame in stream:
                received += parse_sse(frame)
            expected = store.events_after(run_id)
            assert received == expected
            assert len(received) == 13
            assert received[-1]["type"] == "run.interrupted"

    asyncio.run(asyncio.wait_for(exercise(), 10))


def test_close_before_background_coroutine_starts_settles_handshake(settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    owner = RunTaskOwner(RunService(AdkPaintingEngine(settings, store.root), store))

    async def exercise():
        request = asyncio.create_task(owner.start(RunRequest("Never started")))
        await asyncio.sleep(0)
        await owner.close()
        with pytest.raises(asyncio.CancelledError):
            await request
        assert store.list_runs() == []

    asyncio.run(asyncio.wait_for(exercise(), 5))


def test_live_asgi_disconnect_does_not_cancel_painting(monkeypatch, settings, tmp_path):
    entered = asyncio.Event()
    disconnect = asyncio.Event()

    async def blocked(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(LiteLLMClient, "acompletion", blocked)
    app = create_app(settings=settings, output_root=tmp_path / "runs")

    async def exercise():
        async with app.router.lifespan_context(app):
            owner = app.state.owner
            run_id = await owner.start(RunRequest("Live stream"))
            await asyncio.wait_for(entered.wait(), 5)
            path = f"/api/v1/runs/{run_id}/events"
            first_receive = True
            sent = []

            async def receive():
                nonlocal first_receive
                if first_receive:
                    first_receive = False
                    return {"type": "http.request", "body": b"", "more_body": False}
                await disconnect.wait()
                return {"type": "http.disconnect"}

            async def send(message):
                sent.append(message)
                if message["type"] == "http.response.body" and message.get("body"):
                    disconnect.set()

            scope = {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.3"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": path,
                "raw_path": path.encode(),
                "root_path": "",
                "query_string": b"",
                "headers": [(b"host", b"127.0.0.1:8000")],
                "client": ("127.0.0.1", 12345),
                "server": ("127.0.0.1", 8000),
            }
            await asyncio.wait_for(app(scope, receive, send), 5)
            assert sent[0]["status"] == 200
            assert any(m.get("body", b"").startswith(b"id: 1\n") for m in sent)
            assert not owner.task.done()
            assert app.state.store.get_run(run_id)["status"] == "running"
        assert app.state.store.get_run(run_id)["status"] == "interrupted"

    asyncio.run(asyncio.wait_for(exercise(), 10))


def test_openapi_declares_binary_and_sse_media_types(settings, tmp_path):
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        paths = client.get("/openapi.json").json()["paths"]
        base = "/api/v1/runs/{run_id}"
        for suffix, media in (
            ("/rounds/{number}/image", "image/png"),
            ("/events", "text/event-stream"),
            ("/export", "application/zip"),
        ):
            responses = paths[base + suffix]["get"]["responses"]
            assert media in responses["200"]["content"]
        assert "204" in paths[base + "/events"]["get"]["responses"]


@pytest.mark.parametrize(
    "headers,expected",
    [
        ({"Host": "evil.example"}, 400),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "http://127.0.0.1.evil.example"}, 403),
        ({"Origin": "http://user@localhost:5173"}, 403),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
    ],
)
def test_unrelated_browser_requests_cannot_start_or_read_runs(
    monkeypatch, settings, tmp_path, headers, expected
):
    async def forbidden(*args, **kwargs):
        pytest.fail("Rejected request reached the provider.")

    monkeypatch.setattr(LiteLLMClient, "acompletion", forbidden)
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        assert client.get("/api/v1/runs", headers=headers).status_code == expected
        reply = client.post("/api/v1/runs", json={"subject": "Circle"}, headers=headers)
        assert reply.status_code == expected
        assert reply.headers["cache-control"] == "no-store"
        assert client.get("/api/v1/runs").json()["items"] == []


@pytest.mark.parametrize(
    "host,origin",
    [
        ("127.0.0.1:8000", "http://127.0.0.1:8000"),
        ("localhost:8000", "http://localhost:8000"),
        ("backend:8000", "http://127.0.0.1:5173"),
        ("127.0.0.1:5173", "http://127.0.0.1:5173"),
    ],
)
def test_local_browser_and_planned_vite_proxy_are_allowed(settings, tmp_path, host, origin):
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        reply = client.get("/api/v1/runs", headers={"Host": host, "Origin": origin})
        assert reply.status_code == 200
        assert reply.headers["cache-control"] == "no-store"


def test_snapshot_is_consistent_across_concurrent_commit(monkeypatch, settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Snapshot"))
        journal.start()
        run_id = journal.path.name
        journal.emit("message", 0, author="user", subject="Snapshot", style="")
        original = store._decode_run
        committed = False

        def decode_and_commit(row):
            nonlocal committed
            result = original(row)
            if not committed:
                committed = True
                journal.emit("round_started", 1)
                journal.abort_if_active("interrupted", "test_interrupt")
            return result

        with monkeypatch.context() as patch:
            patch.setattr(store, "_decode_run", decode_and_commit)
            run, rounds, events = store.read_snapshot(run_id)
        assert run["status"] == "running"
        assert rounds == []
        assert [e["kind"] for e in events] == ["message"]
        run, rounds, events = store.read_snapshot(run_id)
        assert run["status"] == "interrupted"
        assert len(rounds) == 1
        assert events[-1]["kind"] == "run_end"


def test_export_rejects_terminal_metadata_change(monkeypatch, settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("Export"))
        journal.abort_if_active("interrupted", "test_interrupt")
    original = store.read_snapshot

    def snapshot_then_change(run_id):
        snapshot = original(run_id)
        with store.connection(write=True) as db:
            db.execute("UPDATE painting_run SET error = ? WHERE id = ?", ("changed", run_id))
        return snapshot

    monkeypatch.setattr(store, "read_snapshot", snapshot_then_change)
    with pytest.raises(ExportNotReady):
        build_export(store, journal.path.name)


def test_same_origin_browser_can_start_run(monkeypatch, settings, tmp_path):
    fake_provider(monkeypatch, [drawing(), response("Blue"), submit("STOP")])
    with local_client(create_app(settings=settings, output_root=tmp_path / "runs")) as client:
        reply = client.post(
            "/api/v1/runs",
            json={"subject": "Blue"},
            headers={"Origin": "http://127.0.0.1:8000", "Sec-Fetch-Site": "same-origin"},
        )
        assert reply.status_code == 202
        assert reply.headers["cache-control"] == "no-store"
        assert wait_terminal(client, reply.json()["run_id"])["status"] == "completed"


def test_user_cancel_preserves_saved_snapshot_and_releases_owner(monkeypatch, settings, tmp_path):
    entered = Event()
    replies = iter([drawing(), response("Blue")])

    async def blocked_critic(*args, **kwargs):
        try:
            return next(replies)
        except StopIteration:
            entered.set()
            await asyncio.Event().wait()

    monkeypatch.setattr(LiteLLMClient, "acompletion", blocked_critic)
    root = tmp_path / "runs"
    with local_client(create_app(settings=settings, output_root=root)) as client:
        run_id = start(client)
        assert entered.wait(5)
        base = f"/api/v1/runs/{run_id}"
        before = client.get(base + "/rounds/1/image")
        assert before.status_code == 200
        assert client.post(f"/api/v1/runs/{uuid4().hex}/cancel").status_code == 404
        assert (
            client.post(base + "/cancel", headers={"Origin": "https://evil.example"}).status_code
            == 403
        )
        assert client.get(base).json()["status"] == "running"
        assert client.post(base + "/cancel").json() == {
            "run_id": run_id,
            "cancellation_requested": True,
        }
        run = wait_terminal(client, run_id)
        assert run["status"] == "interrupted"
        assert run["stop_reason"] == "cancelled_by_user"
        assert client.get(base + "/rounds/1").json()["status"] == "incomplete"
        assert client.get(base + "/rounds/1/image").content == before.content
        events = parse_sse(client.get(base + "/events").text)
        assert events[-1]["type"] == "run.interrupted"
        assert events[-1]["payload"]["reason"] == "cancelled_by_user"
        assert client.get(base + f"/events?after={events[-1]['id']}").status_code == 204
        assert client.post(base + "/cancel").status_code == 409
        with ZipFile(BytesIO(client.get(base + "/export").content)) as archive:
            assert archive.read("round_001.png") == before.content
            assert json.loads(archive.read("summary.json"))["stop_reason"] == "cancelled_by_user"
            assert "partial.png" not in archive.namelist()
        # A new owner can reserve only after the previous task releases the lock.
        deadline = monotonic() + 5
        while monotonic() < deadline:
            reply = client.post("/api/v1/runs", json={"subject": "Another"})
            if reply.status_code == 202:
                break
            assert reply.status_code == 409
            sleep(0.01)
        assert reply.status_code == 202
        assert reply.json()["run_id"] != run_id


def test_api_cancel_does_not_interrupt_cli_owner(settings, tmp_path):
    store = SQLiteRunStore(tmp_path / "runs", settings.api_key)
    with store.exclusive():
        journal = store.create(uuid4().hex, RunRequest("CLI queued"))
        with local_client(create_app(settings=settings, output_root=store.root)) as client:
            assert client.post(f"/api/v1/runs/{journal.path.name}/cancel").status_code == 409
        assert store.get_run(journal.path.name)["status"] == "queued"
    store.reconcile()
