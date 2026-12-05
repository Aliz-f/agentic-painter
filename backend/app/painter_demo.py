"""Opt-in single Painter turn through native ADK; not the final multi-agent CLI."""

import argparse
import asyncio
import json
import logging
import sys
from contextlib import aclosing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from app.config import ConfigurationError, Settings, load_settings
from app.infrastructure.agents.painter import (
    PAINTER_NAME,
    PainterError,
    PainterLimitError,
    PainterRequest,
    build_painter,
)
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.canvas import Canvas

APP_NAME = "agentic_painter_demo"
USER_ID = "local_painter"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "painter-demos"


@dataclass(frozen=True)
class PaintingResult:
    png: bytes
    summary: str
    revision: int
    trace: list[dict[str, Any]]
    tool_calls: int
    successful_tools: int
    model_id: str


def _safe(value: Any, secret: str) -> Any:
    """Keep JSON-visible data only; redact the configured secret, including keys."""
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {_safe(str(k), secret): _safe(v, secret) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v, secret) for v in value]
    if value is None or type(value) in (bool, int, float):
        return value
    return "[omitted non-JSON value]"


async def run_painter(
    settings: Settings,
    request: PainterRequest,
    *,
    max_llm_calls: int = 30,
    max_tool_calls: int = 100,
    timeout_seconds: int = 300,
    enable_batch: bool = True,
) -> PaintingResult:
    """One Runner invocation. ADK owns tool execution and model follow-ups."""
    for name, value, limit in (
        ("max_llm_calls", max_llm_calls, 80),
        ("max_tool_calls", max_tool_calls, 300),
        ("timeout_seconds", timeout_seconds, 900),
    ):
        if type(value) is not int or not 1 <= value <= limit:
            raise ValueError(f"{name} must be an integer in 1..{limit}.")
    canvas = Canvas()
    initial_png = canvas.png_bytes()
    agent = build_painter(
        settings, canvas, enable_batch=enable_batch, max_tool_calls=max_tool_calls
    )
    sessions = InMemorySessionService()
    session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=sessions)
    message = request.message()
    trace = [{"kind": "message", "author": "user", "text": message.parts[0].text}]
    final_text = ""
    tool_calls = successful_tools = 0
    config = RunConfig(max_llm_calls=max_llm_calls)
    async with asyncio.timeout(timeout_seconds):
        async with aclosing(
            runner.run_async(
                user_id=USER_ID,
                session_id=session.id,
                new_message=message,
                run_config=config,
            )
        ) as events:
            async for event in events:
                # Pinned ADK can report execution exceptions as error events.
                if event.error_code in ("LlmCallsLimitExceededError", "PainterLimitError"):
                    raise PainterLimitError("Painter execution limit exceeded.")
                if event.error_code or event.error_message:
                    raise PainterError("ADK returned an error event.")
                if not event.content:
                    continue
                visible = []
                for part in event.content.parts or []:
                    if part.function_call:
                        call = part.function_call
                        tool_calls += 1
                        trace.append(
                            {
                                "kind": "tool_call",
                                "author": event.author,
                                "name": call.name,
                                "id": call.id,
                                "arguments": call.args or {},
                            }
                        )
                    if part.function_response:
                        response = part.function_response
                        result = response.response or {}
                        if result.get("status") == "ok":
                            successful_tools += 1
                        trace.append(
                            {
                                "kind": "tool_result",
                                "author": event.author,
                                "name": response.name,
                                "id": response.id,
                                "result": result,
                            }
                        )
                    if part.text and not part.thought:
                        visible.append(part.text)
                if visible:
                    text = "".join(visible)
                    trace.append({"kind": "message", "author": event.author, "text": text})
                    if (
                        event.author == PAINTER_NAME
                        and event.content.role == "model"
                        and event.is_final_response()
                    ):
                        final_text = text
    png = canvas.png_bytes()
    if not final_text.strip():
        raise PainterError("Painter did not finish with a visible summary.")
    if successful_tools == 0 or canvas.revision == 0 or png == initial_png:
        raise PainterError("Painter did not produce a visible canvas change.")
    return PaintingResult(
        png=png,
        summary=_safe(final_text.strip(), settings.api_key),
        revision=canvas.revision,
        trace=_safe(trace, settings.api_key),
        tool_calls=tool_calls,
        successful_tools=successful_tools,
        model_id=_safe(settings.model_id, settings.api_key),
    )


def save_result(result: PaintingResult, output_root: Path) -> Path:
    """Publish a new complete demo bundle; never overwrite previous outputs."""
    output_root.mkdir(parents=True, exist_ok=True)
    run_id = uuid4().hex
    destination = output_root / run_id
    metadata = {
        "run_id": run_id,
        "status": "completed",
        "created_at": datetime.now(UTC).isoformat(),
        "model_id": result.model_id,
        "image_sha256": snapshot_sha256(result.png),
        "revision": result.revision,
        "tool_calls": result.tool_calls,
        "successful_tools": result.successful_tools,
        "summary": result.summary,
    }
    with TemporaryDirectory(prefix=".painter-", dir=output_root) as directory:
        staging = Path(directory)
        (staging / "painting.png").write_bytes(result.png)
        (staging / "conversation.jsonl").write_text(
            "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in result.trace),
            encoding="utf-8",
        )
        (staging / "summary.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if destination.exists():
            raise FileExistsError("Demo run directory already exists.")
        staging.rename(destination)
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True, help="Artwork subject, 1..2000 characters.")
    parser.add_argument("--style", default="", help="Optional style guidance.")
    parser.add_argument("--feedback", default="", help="Optional refinement guidance.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-llm-calls", type=int, default=30)
    parser.add_argument("--max-tool-calls", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=300, help="Timeout in seconds.")
    parser.add_argument("--no-batch", action="store_true", help="Expose only the 14 primitives.")
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    try:
        request = PainterRequest(args.subject, args.style, args.feedback)
        settings = load_settings()
        result = asyncio.run(
            run_painter(
                settings,
                request,
                max_llm_calls=args.max_llm_calls,
                max_tool_calls=args.max_tool_calls,
                timeout_seconds=args.timeout,
                enable_batch=not args.no_batch,
            )
        )
        path = save_result(result, args.output_dir)
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ValueError:
        print("Invalid subject, guidance, or execution limits. See --help.", file=sys.stderr)
        return 2
    except (TimeoutError, LlmCallsLimitExceededError, PainterLimitError):
        print("Painter execution limit reached; no completed output published.", file=sys.stderr)
        return 1
    except PainterError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(
            f"Painter failed ({type(exc).__name__}). Check provider access and configuration.",
            file=sys.stderr,
        )
        return 1
    print(f"PASS: Painter completed {result.successful_tools} successful tool calls.")
    print(f"Canvas revision: {result.revision} | Image SHA-256: {snapshot_sha256(result.png)}")
    print(f"Output directory: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
