"""Local HTTP endpoint exercises the real ADK/LiteLLM/OpenAI adapter, not its mock."""

import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from test_critic import assessment
from test_painter import image_in, response
from test_workflow import drawing, events, summary

from app.config import Settings
from app.domain.painting import RunRequest
from app.infrastructure.agents.workflow import AdkPaintingEngine


def test_real_adapter_recovers_initial_http_failure(monkeypatch, tmp_path):
    captured = []
    review = assessment("STOP")
    review["score"] = None
    replies = iter(
        [
            drawing(),
            response("Blue canvas"),
            response(tool="submit_review", arguments=review),
        ]
    )

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            captured.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            if len(captured) == 1:
                code = 503
                body = {"error": {"message": "PRIVATE_PROVIDER_TEXT", "type": "server_error"}}
            else:
                code = 200
                body = next(replies).model_dump(mode="json", exclude_none=True)
                body["model"] = "gpt-4o-mini"
                body["object"] = "chat.completion"
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if code == 503:
                self.send_header("Retry-After", "1")
            self.end_headers()
            self.wfile.write(data)

    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            settings = Settings(
                "fixture-only", "openai/gpt-4o-mini", f"http://127.0.0.1:{server.server_port}/v1"
            )
            result = asyncio.run(
                AdkPaintingEngine(settings, tmp_path).run(
                    RunRequest(
                        "Blue canvas",
                        model_request_seconds=30,
                        model_attempt_seconds=10,
                        model_retry_backoff_seconds=1,
                    )
                )
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
    assert result.stop_reason == "critic_approved"
    assert len(captured) == 4
    assert captured[0]["messages"] == captured[1]["messages"]
    assert image_in(captured[0]) == image_in(captured[1])
    assert image_in(captured[-1]) == (result.path / "round_001.png").read_bytes()
    trace = events(result.path)
    failure = next(e for e in trace if e["kind"] == "model_result" and e["outcome"] == "error")
    assert failure["http_status"] == 503 and failure["retrying"]
    assert summary(result.path)["provider_attempts"] == 4
    assert summary(result.path)["provider_retries"] == 1
    assert sum(e["kind"] == "tool_call" for e in trace) == 2
    assert json.loads((result.path / "review_001.json").read_text())["score"] is None
    assert "PRIVATE_PROVIDER_TEXT" not in json.dumps(trace)
