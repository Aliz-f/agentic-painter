"""Compose integration gate: isolated store, offline seeding, no provider calls."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "tests"))
from test_backend_tcp import server, start, wait_state  # noqa: E402

ORIGIN = "http://127.0.0.1:5173"
OPENER = build_opener(ProxyHandler({}))


def read(path, *, status=200, headers=None, body=None):
    req = Request(ORIGIN + path, data=body, headers=headers or {})
    try:
        with OPENER.open(req, timeout=20) as response:
            assert response.status == status
            return response.read(), response.headers
    except HTTPError as error:
        assert error.code == status, (path, error.code, status)
        return error.read(), error.headers


def main():
    with tempfile.TemporaryDirectory(prefix="painter-compose-") as tmp:
        data = Path(tmp) / "data"
        data.mkdir()
        env = dict(os.environ, PAINTER_DATA_DIR=str(data), PAINTER_UID=str(os.getuid()),
                   PAINTER_GID=str(os.getgid()), LEHMUS_API_KEY="", MODEL_ID="",
                   API_BASE="")
        cmd = ["docker", "compose", "--env-file", "/dev/null", "-p",
               "painter-compose-smoke", "-f", str(ROOT / "compose.yaml")]

        def compose(*args, capture=False):
            return subprocess.run(cmd + list(args), cwd=ROOT, env=env, check=True,
                                  text=True, capture_output=capture).stdout

        config = json.loads(compose("config", "--format", "json", capture=True))
        services = config["services"]
        assert set(services) == {"backend", "frontend"}
        assert not services["backend"].get("ports")
        assert not services["backend"].get("privileged", False)
        assert services["backend"]["user"] == f"{os.getuid()}:{os.getgid()}"
        assert services["frontend"]["ports"][0]["host_ip"] == "127.0.0.1"
        assert not services["frontend"].get("environment", {}).get("LEHMUS_API_KEY")
        assert not services["backend"]["environment"]["LEHMUS_API_KEY"]
        assert services["backend"]["volumes"][0]["source"] == str(data)
        try:
            startup = subprocess.run(
                ["sh", str(ROOT / "scripts/start.sh")],
                cwd=ROOT,
                env=dict(env, COMPOSE_PROJECT_NAME="painter-compose-smoke",
                         COMPOSE_ENV_FILES="/dev/null"),
                check=True,
                text=True,
                stdout=subprocess.PIPE,
            ).stdout
            assert "Both containers are healthy." in startup
            assert "http://127.0.0.1:5173/api/health" in startup
            assert "http://backend:8000 (not published to host)" in startup
            print(startup, end="")
            for service in ("backend", "frontend"):
                container = compose("ps", "-q", service, capture=True).strip()
                info = json.loads(subprocess.check_output(
                    ["docker", "inspect", container], text=True))[0]
                assert info["State"]["Health"]["Status"] == "healthy"
                assert not info["HostConfig"]["Privileged"]
                if service == "backend":
                    assert not info["HostConfig"]["PortBindings"]
                else:
                    assert not any(x.startswith("LEHMUS_API_KEY=") for x in info["Config"]["Env"])
            html, _ = read("/")
            assert b"Agentic Painter" in html
            health = json.loads(read("/api/health")[0])
            assert health == {"status": "ok", "model_configured": False,
                              "configuration_error": "Set LEHMUS_API_KEY in the root .env or environment."}
            seed_root = ROOT / "examples" / "seed-data"
            manifest = json.loads((seed_root / "manifest.json").read_text())
            seeded_ids = [r["id"] for r in reversed(manifest["runs"])]
            seeded = json.loads(read("/api/v1/runs")[0])["items"]
            assert [r["id"] for r in seeded] == seeded_ids
            for record in manifest["runs"]:
                base = "/api/v1/runs/" + record["id"]
                detail = json.loads(read(base)[0])
                assert detail["status"] == record["status"]
                assert detail["stop_reason"] == record["stop_reason"]
                for row in json.loads(read(base + "/rounds")[0]):
                    if row.get("image_url") and row["status"] != "error":
                        original = seed_root / "runs" / record["id"] / (
                            f"round_{row['round_number']:03d}.png"
                        )
                        assert read(row["image_url"])[0] == original.read_bytes()
                assert json.loads(read(base + "/conversation")[0])
                assert json.loads(read(base + "/metrics")[0])
                assert read(base + "/events")[0]
                with zipfile.ZipFile(io.BytesIO(read(base + "/export")[0])) as archive:
                    for name in archive.namelist():
                        if name.endswith(".png"):
                            assert archive.read(name) == (
                                seed_root / "runs" / record["id"] / name
                            ).read_bytes()
            # The deployed API is read-only. An isolated host fixture uses the
            # same actual store, proving cross-process access and live streaming.
            with server(data / "runs", "gated") as (client, _, gate, _):
                path = start(client)
                assert wait_state(client, path, round_two=True)["status"] == "running"
                req = Request(ORIGIN + path + "/events")
                with OPENER.open(req, timeout=20) as stream:
                    assert stream.headers.get_content_type() == "text/event-stream"
                    prefix = bytearray()
                    while b"event: critic.feedback" not in prefix:
                        line = stream.readline()
                        assert line, "Stream closed before first review"
                        prefix.extend(line)
                    assert not gate.exists()
                    assert client.get(path).json()["status"] == "running"
                    gate.touch()
                    live_events = bytes(prefix) + stream.read()
                assert b"event: run.completed" in live_events
                assert wait_state(client, path)["status"] == "completed"
                original = client.get(path + "/rounds/2/image").content
            run_id = path.rsplit("/", 1)[-1]
            history = json.loads(read("/api/v1/runs")[0])
            assert [r["id"] for r in history["items"]] == [run_id] + seeded_ids
            assert json.loads(read(path)[0])["status"] == "completed"
            rounds = json.loads(read(path + "/rounds")[0])
            assert len(rounds) == 2
            png, headers = read(path + "/rounds/2/image")
            assert headers.get_content_type() == "image/png"
            assert png == original
            assert hashlib.sha256(png).hexdigest() == rounds[1]["image_sha256"]
            events, headers = read(path + "/events")
            assert headers.get_content_type() == "text/event-stream"
            ids = [int(line[4:]) for line in events.splitlines() if line.startswith(b"id: ")]
            assert ids == list(range(1, len(ids) + 1))
            assert b"event: run.completed" in events
            def event_lines(data):
                return [line for line in data.splitlines() if line.startswith((b"id: ", b"event: ", b"data: "))]
            assert event_lines(live_events) == event_lines(events)
            read(path + "/events", status=204, headers={"Last-Event-ID": str(ids[-1])})
            assert json.loads(read(path + "/conversation")[0])
            assert json.loads(read(path + "/metrics")[0])["rounds_reviewed"] == 2
            archive, _ = read(path + "/export")
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                assert z.read("round_002.png") == original
            read("/api/v1/runs", status=503, body=b'{"subject":"offline gate"}',
                 headers={"Content-Type": "application/json"})
            read("/api/health", status=403, headers={"Origin": "https://evil.example"})
            # Verify image contains exact runtime pins, no test files or .env.
            compose("exec", "-T", "backend", "python", "-c",
                    "from importlib.metadata import version; from pathlib import Path; "
                    "assert version('google-adk')=='2.14.1'; "
                    "assert version('litellm')=='1.109.1'; "
                    "assert not Path('/app/.env').exists(); "
                    "assert not Path('tests').exists(); "
                    "assert Path('uv.lock').is_file()")
            compose("exec", "-T", "frontend", "node", "-e",
                    "const fs=require('node:fs');const assert=require('node:assert/strict');"
                    "assert.ok(process.getuid()>0);assert.ok(!fs.existsSync('tests'));"
                    "assert.ok(fs.existsSync('dist/THIRD_PARTY_NOTICES.txt'));")
            compose("exec", "-T", "backend", "python", "-m", "app.verify_run",
                    "/app/data/runs/" + run_id, "--require-current-source")
            compose("down")
            compose("up", "-d", "--wait", "--wait-timeout", "120")
            assert read(path + "/rounds/2/image")[0] == original
            assert [r["id"] for r in json.loads(read("/api/v1/runs")[0])["items"]] == [run_id] + seeded_ids
            print("Compose smoke passed: both healthy, local-only exposure, no credentials, "
                  "seeded boot, live SSE before gate release, persisted REST and original exports, "
                  "locked provenance, down/up persistence.")
        except Exception:
            compose("logs", "--no-color", "--tail", "100")
            raise
        finally:
            compose("down", "--remove-orphans")


if __name__ == "__main__":
    main()
