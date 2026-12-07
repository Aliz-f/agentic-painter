"""Actual local TCP/HTTP/SSE and process lifecycle tests, with offline inference."""

import json
import os
import socket
import subprocess
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

import httpx
import pytest

from app.config import RUN_ENV
from app.infrastructure.agents.evidence import EvidenceError
from app.validate_backend import validate_backend

BACKEND = Path(__file__).resolve().parents[1]
TERMINAL = {"completed", "failed", "interrupted"}


@contextmanager
def server(root, mode="gated"):
    gate = root.parent / "release-model"
    # Bind an ephemeral port before spawning, passing the socket rather than
    # racing another process to reuse a recently released port.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.listen(128)
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("LEHMUS_API_KEY", "MODEL_ID", "API_BASE", "OPENAI_API_KEY")
        }
        for name in RUN_ENV:
            env.pop(name, None)
        env["MAX_MODEL_RETRIES"] = "3"
        env["MODEL_RETRY_BACKOFF_SECONDS"] = "1"
        env["PYTHONPATH"] = str(BACKEND)
        process = subprocess.Popen(
            [
                sys.executable,
                str(BACKEND / "tests" / "socket_server.py"),
                str(listener.fileno()),
                str(root),
                mode,
                str(gate),
            ],
            cwd=BACKEND,
            env=env,
            pass_fds=(listener.fileno(),),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=15
        ) as client:
            deadline = monotonic() + 30
            while monotonic() < deadline:
                assert process.poll() is None, "Uvicorn fixture exited during startup"
                try:
                    if client.get("/api/health", timeout=1).status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                sleep(0.05)
            else:
                pytest.fail("Uvicorn fixture did not become ready")
            yield client, process, gate, port
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def start(client):
    reply = client.post("/api/v1/runs", json={"subject": "A red circle on a blue background"})
    assert reply.status_code == 202
    return "/api/v1/runs/" + reply.json()["run_id"]


def wait_state(client, path, *, round_two=False):
    deadline = monotonic() + 20
    while monotonic() < deadline:
        reply = client.get(path)
        assert reply.status_code == 200
        row = reply.json()
        if round_two:
            rounds = client.get(path + "/rounds").json()
            if len(rounds) == 2 and rounds[0]["status"] == "reviewed":
                return row
        elif row["status"] in TERMINAL:
            return row
        sleep(0.03)
    pytest.fail("Run did not reach expected state")


def frames(lines):
    frame = {}
    for line in lines:
        if not line:
            if frame:
                event = json.loads(frame["data"])
                assert event["id"] == int(frame["id"])
                assert event["type"] == frame["event"]
                yield event
                frame = {}
        elif not line.startswith(":"):
            key, value = line.split(": ", 1)
            frame[key] = value
    assert not frame, "Incomplete SSE frame"


def test_tcp_live_reconnect_export_and_cross_process_exclusion(tmp_path):
    root = tmp_path / "runs"
    with server(root) as (client, _, gate, port):
        path = start(client)
        first = []
        with client.stream("GET", path + "/events") as stream:
            assert stream.status_code == 200
            assert stream.headers["content-type"].startswith("text/event-stream")
            for event in frames(stream.iter_lines()):
                first.append(event)
                if event["type"] == "critic.feedback":
                    break
        assert first[-1]["payload"]["review"]["decision"] == "CONTINUE"
        assert wait_state(client, path, round_two=True)["status"] == "running"
        assert client.get(path + "/export").status_code == 409
        with server(root) as (other, _, _, _):
            assert other.get(path).json()["status"] == "running"
            assert other.post("/api/v1/runs", json={"subject": "Competing"}).status_code == 409
        assert client.get(path).json()["status"] == "running"
        gate.touch()
        with client.stream(
            "GET", path + "/events", headers={"Last-Event-ID": str(first[-1]["id"])}
        ) as stream:
            remaining = list(frames(stream.iter_lines()))
        all_events = first + remaining
        assert remaining[-1]["type"] == "run.completed"
        assert [e["id"] for e in all_events] == list(range(1, len(all_events) + 1))
        assert list(frames(client.get(path + "/events").text.splitlines())) == all_events
        assert client.get(path + f"/events?after={all_events[-1]['id']}").status_code == 204
        run_id = path.rsplit("/", 1)[-1]
        result = validate_backend(run_id, port, require_assignment=False)
        assert result["rounds"] == 2 and result["source_matches_current"]
        assert not result["assignment_configuration_matches"]
        with pytest.raises(EvidenceError):
            validate_backend(run_id, port)
        assert result["events"] == len(all_events)


def test_tcp_kill_restart_preserves_review_and_releases_lock(tmp_path):
    root = tmp_path / "runs"
    with server(root) as (client, process, _, _):
        path = start(client)
        assert wait_state(client, path, round_two=True)["status"] == "running"
        before = client.get(path + "/rounds").json()[0]
        png = client.get(before["image_url"]).content
        process.kill()
        process.wait(timeout=5)
    with server(root, "normal") as (client, _, _, _):
        row = client.get(path).json()
        assert row["status"] == "interrupted"
        assert row["stop_reason"] == "process_restart"
        assert row["summary"]["rounds_completed"] == 1
        assert client.get(before["image_url"]).content == png
        assert sha256(png).hexdigest() == before["image_sha256"]
        events = list(frames(client.get(path + "/events").text.splitlines()))
        assert events[-1]["type"] == "run.interrupted"
        attempts = [e["payload"] for e in events if e["type"] == "model.attempt"]
        assert len(attempts) >= 4
        assert row["summary"]["provider_attempts"] == len(attempts)
        assert row["summary"]["provider_retries"] == sum(e["attempt"] > 1 for e in attempts)
        assert client.get(path + "/export").status_code == 200
        new_path = start(client)
        assert new_path != path
        assert wait_state(client, new_path)["status"] == "completed"
        assert client.get(path).json()["status"] == "interrupted"
        assert client.get(before["image_url"]).content == png


@pytest.mark.parametrize("mode,status", [("timeout", "interrupted"), ("failure", "failed")])
def test_tcp_provider_failure_is_not_success(mode, status, tmp_path):
    root = tmp_path / "runs"
    with server(root, mode) as (client, _, _, port):
        path = start(client)
        row = wait_state(client, path)
        assert row["status"] == status
        events = list(frames(client.get(path + "/events").text.splitlines()))
        assert events[-1]["type"] == "run." + status
        if mode == "timeout":
            assert row["summary"]["provider_attempts"] == 4
            assert row["summary"]["provider_retries"] == 3
            assert row["stop_reason"] == "provider_timeout"
        assert row["summary"]["termination_diagnostic"]["hint"]
        assert not any(e["type"] == "run.completed" for e in events)
        assert "fixture-only" not in json.dumps(row) + json.dumps(events)
        assert client.get(path + "/export").status_code == 200
        with pytest.raises(EvidenceError, match="completed"):
            validate_backend(path.rsplit("/", 1)[-1], port, require_assignment=False)


def test_tcp_graceful_shutdown_interrupts_owned_run(tmp_path):
    root = tmp_path / "runs"
    with server(root) as (client, process, _, _):
        path = start(client)
        assert wait_state(client, path, round_two=True)["status"] == "running"
        process.terminate()
        process.wait(timeout=10)
    with server(root, "normal") as (client, _, _, _):
        row = client.get(path).json()
        assert row["status"] == "interrupted"
        assert row["stop_reason"] == "cancelled"
        assert row["summary"]["rounds_completed"] == 1
        trace = list(frames(client.get(path + "/events").text.splitlines()))
        assert trace[-1]["type"] == "run.interrupted"


@pytest.mark.parametrize("mode", ["transient_timeout", "painter_retry", "critic_retry"])
def test_tcp_transient_timeout_recovers_without_replaying_tools(tmp_path, mode):
    with server(tmp_path / "runs", mode) as (client, _, _, _):
        path = start(client)
        row = wait_state(client, path)
        assert row["status"] == "completed"
        summary = row["summary"]
        assert summary["model_requests_prepared"] == 6
        assert summary["provider_attempts"] == 7
        assert summary["provider_retries"] == 1
        events = list(frames(client.get(path + "/events").text.splitlines()))
        errors = [
            e["payload"]
            for e in events
            if e["type"] == "model.result" and e["payload"]["outcome"] == "error"
        ]
        assert len(errors) == 1 and errors[0]["retrying"]
        assert errors[0]["failure_kind"] == "provider_timeout"
        assert sum(e["type"] == "tool.called" for e in events) == 4
        metrics = client.get(path + "/metrics").json()
        assert metrics["provider_attempts"] == 7
        assert metrics["provider_retries"] == 1
        assert metrics["provider_errors"] == 1


def test_tcp_fourth_attempt_recovers_with_one_logical_request(tmp_path):
    with server(tmp_path / "runs", "fourth_attempt") as (client, _, _, port):
        path = start(client)
        row = wait_state(client, path)
        assert row["status"] == "completed"
        summary = row["summary"]
        assert summary["model_requests_prepared"] == 6
        assert summary["provider_attempts"] == 9
        assert summary["provider_retries"] == 3
        trace = list(frames(client.get(path + "/events").text.splitlines()))
        first = [
            e["payload"]
            for e in trace
            if e["type"] == "model.attempt" and e["payload"]["number"] == 1
        ]
        assert [e["attempt"] for e in first] == [1, 2, 3, 4]
        assert all(e["max_attempts"] == 4 for e in first)
        assert sum(e["type"] == "tool.called" for e in trace) == 4
        validate_backend(path.rsplit("/", 1)[-1], port, require_assignment=False)
