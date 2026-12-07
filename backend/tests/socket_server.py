"""Subprocess-only Uvicorn fixture; never connects to an external model."""

import asyncio
import socket
import sys
from pathlib import Path

import uvicorn
from google.adk.models.lite_llm import LiteLLMClient
from test_critic import submit
from test_painter import response
from test_workflow import circle, drawing

from app import config
from app.config import Settings
from app.presentation.api.main import create_app


def main():
    fd, root, mode, gate = sys.argv[1:]
    gate = Path(gate)
    config.ROOT_ENV = Path(root) / "fixture-only.env"
    replies = iter(
        [
            drawing(),
            response("Blue background"),
            submit(),
            circle(),
            response("Red circle"),
            submit("STOP", 2, call_id="review2"),
        ]
    )
    count = 0

    async def complete(*args, **kwargs):
        nonlocal count
        count += 1
        transient_at = {"transient_timeout": 1, "painter_retry": 2, "critic_retry": 3}
        if (
            mode == "timeout"
            or count == transient_at.get(mode)
            or (mode == "fourth_attempt" and count <= 3)
        ):
            raise TimeoutError("Fixture timeout")
        if mode == "failure" and count == 1:
            raise RuntimeError("Private fixture-only error")
        if count == 4 and mode == "gated":
            while not gate.exists():
                await asyncio.sleep(0.02)
        return next(replies)

    LiteLLMClient.acompletion = complete
    settings = Settings("fixture-only", "openai/test-model", "https://example.invalid/v1")
    app = create_app(settings=settings, output_root=Path(root))
    with socket.socket(fileno=int(fd)) as listener:
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="critical", access_log=False, timeout_graceful_shutdown=1)
        )
        server.run(sockets=[listener])


if __name__ == "__main__":
    main()
