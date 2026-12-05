"""Opt-in single Painter turn through native ADK; not the final multi-agent CLI."""

import argparse
import asyncio
import json
import logging
import math
import sys
from contextlib import aclosing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import ConfigurationError, Settings, load_settings
from app.infrastructure.agents.demo_context import (
    HISTORY_CHAR_LIMIT,
    compact_history,
    history_text_chars,
    time_guidance,
)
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
PROGRESS_LABEL = "[Agentic Painter: demo progress]"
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
    if type(value) is float and not math.isfinite(value):
        return "[omitted nonfinite number]"
    if value is None or type(value) in (bool, int, float):
        return value
    return "[omitted non-JSON value]"


class DemoJournal:
    """Incrementally preserve a local diagnostic run, even if it fails."""

    def __init__(self, root: Path, *, progress: bool = True, snapshots: bool = False) -> None:
        self.root = root
        self.progress = progress
        self.snapshots = snapshots
        self.path: Path | None = None
        self.snapshot_index: list[dict[str, Any]] = []
        self._last_revision: int | None = None

    def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / uuid4().hex
        self.path.mkdir()
        self.snapshot_index = []
        self._last_revision = None
        (self.path / "conversation.jsonl").touch(exist_ok=False)
        if self.snapshots:
            (self.path / "snapshots").mkdir()
        if self.progress:
            print(f"Output directory: {self.path}", flush=True)

    def append(self, item: dict[str, Any]) -> None:
        if self.path is None:
            raise RuntimeError("Demo journal has not started.")
        with (self.path / "conversation.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(item, ensure_ascii=True, allow_nan=False) + "\n")
        if self.progress:
            if item["kind"] == "model_request":
                print(f"[model request {item['number']}] preparing canvas", flush=True)
            elif item["kind"] == "tool_call":
                print(f"[tool call {item['number']}] {item['name']}", flush=True)
            elif item["kind"] == "tool_result":
                status = item["result"].get("status")
                label = "ok" if status == "ok" else "error or unspecified"
                detail = item["result"].get("message") or item["result"].get("error")
                if status != "ok" and detail:
                    label += f" — {str(detail)[:300]}"
                print(f"[tool result] {item['name']}: {label}", flush=True)
                if count := item["result"].get("argument_corrections"):
                    print(f"[adapter] {count} argument corrections", flush=True)
            elif item["kind"] == "batch_disabled":
                print("[fallback] Batch disabled; continuing with individual tools.", flush=True)
            elif item["kind"] == "run_end":
                print(f"[run] {item['status']}: {item['reason']}", flush=True)

    def checkpoint(self, png: bytes, metadata: dict[str, Any]) -> None:
        if self.path is None:
            raise RuntimeError("Demo journal has not started.")
        status = metadata["status"]
        revision = metadata.get("revision")
        if self.snapshots and revision is not None and revision != self._last_revision:
            name = f"revision_{revision:05d}.png"
            (self.path / "snapshots" / name).write_bytes(png)
            self.snapshot_index.append(
                {"revision": revision, "file": f"snapshots/{name}", "sha256": snapshot_sha256(png)}
            )
            self._last_revision = revision
        if self.snapshots:
            metadata = {**metadata, "snapshots": self.snapshot_index.copy()}
        name = "painting.png" if status == "completed" else "partial.png"
        for filename, data in (
            (name, png),
            (
                "summary.json",
                (
                    json.dumps(metadata, ensure_ascii=True, allow_nan=False, indent=2) + "\n"
                ).encode(),
            ),
        ):
            temporary = self.path / f".{filename}.tmp"
            temporary.write_bytes(data)
            temporary.replace(self.path / filename)
        if status == "completed":
            (self.path / "partial.png").unlink(missing_ok=True)


async def run_painter(
    settings: Settings,
    request: PainterRequest,
    *,
    max_llm_calls: int = 30,
    max_tool_calls: int = 100,
    timeout_seconds: int = 300,
    enable_batch: bool = True,
    journal: DemoJournal | None = None,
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
    message = request.message()
    trace: list[dict[str, Any]] = []
    final_text = ""
    tool_calls = successful_tools = model_requests = 0
    batch_available = enable_batch
    batch_calls = batch_successes = batch_failures = batch_operations = 0
    argument_corrections = 0
    failed_tools = 0
    unchanged_tools = 0
    repeated_operations = 0
    tool_duration_ms = 0.0
    model_duration_ms = 0.0
    model_responses = 0
    usage_counts: dict[str, int] = {}
    usage_reports: dict[str, int] = {}
    max_context_chars = 0
    max_sent_context_chars = 0
    compaction_requests = 0
    max_omitted_exchanges = 0
    recent_response_ms: list[float] = []
    prompt_hash = None
    request_started = None
    started = monotonic()
    created_at = datetime.now(UTC).isoformat()
    limits = {
        "max_llm_calls": max_llm_calls,
        "max_tool_calls": max_tool_calls,
        "timeout_seconds": timeout_seconds,
    }

    def emit(item: dict[str, Any]) -> None:
        safe_item = _safe(item, settings.api_key)
        trace.append(safe_item)
        if journal is not None:
            journal.append(safe_item)

    def checkpoint(status: str, reason: str) -> None:
        if journal is None or journal.path is None:
            return
        png = canvas.png_bytes()
        journal.checkpoint(
            png,
            _safe(
                {
                    "run_id": journal.path.name,
                    "status": status,
                    "reason": reason,
                    "created_at": created_at,
                    "model_id": settings.model_id,
                    "image_sha256": snapshot_sha256(png),
                    "revision": canvas.revision,
                    "tool_calls": tool_calls,
                    "successful_tools": successful_tools,
                    "failed_tools": failed_tools,
                    "batch_calls": batch_calls,
                    "batch_successes": batch_successes,
                    "batch_failures": batch_failures,
                    "batch_operations_committed": batch_operations,
                    "argument_corrections": argument_corrections,
                    "primitive_operations_committed": successful_tools
                    - batch_successes
                    + batch_operations,
                    "unchanged_tools": unchanged_tools,
                    "repeated_primitive_operations": repeated_operations,
                    "tool_duration_ms": round(tool_duration_ms, 3),
                    "model_response_duration_ms": round(model_duration_ms, 3),
                    "model_responses_observed": model_responses,
                    "reported_tokens": usage_counts.copy(),
                    "token_reporting_responses": usage_reports.copy(),
                    "max_history_text_chars": max_context_chars,
                    "max_sent_history_text_chars": max_sent_context_chars,
                    "history_compaction_requests": compaction_requests,
                    "max_omitted_tool_exchanges": max_omitted_exchanges,
                    "prompt_sha256": prompt_hash,
                    "model_requests_prepared": model_requests,
                    "elapsed_seconds": round(monotonic() - started, 3),
                    "limits": limits,
                    "batch_enabled": enable_batch,
                    "batch_available": batch_available,
                    "summary": final_text.strip(),
                },
                settings.api_key,
            ),
        )

    def finish(status: str, reason: str) -> None:
        if journal is not None:
            emit({"kind": "run_end", "status": status, "reason": reason})
            checkpoint(status, reason)

    if journal is not None:
        journal.start()
        checkpoint("running", "in_progress")
    emit({"kind": "message", "author": "user", "text": message.parts[0].text})
    try:
        agent = build_painter(
            settings, canvas, enable_batch=enable_batch, max_tool_calls=max_tool_calls
        )
        agent.instruction += (
            f"\nStandalone demo budget: at most {max_llm_calls} model calls, "
            f"{max_tool_calls} tool calls and {timeout_seconds} seconds. "
            "Prioritize a coherent composition early. Use manageable ordered batches if "
            "available and reserve a model response for the final visible summary. "
            "Do not spend the entire budget on minor details."
        )
        prompt_hash = snapshot_sha256(agent.instruction.encode("utf-8"))
        vision_callback = agent.before_model_callback

        def before_model_callback(callback_context, llm_request):
            nonlocal model_requests, batch_available, request_started, max_context_chars
            nonlocal max_sent_context_chars, compaction_requests, max_omitted_exchanges
            vision_callback(callback_context, llm_request)
            available = "draw_batch" in llm_request.tools_dict
            if batch_available and not available:
                emit({"kind": "batch_disabled", "reason": "repeated_batch_errors"})
            batch_available = available
            model_requests += 1
            progress = {
                "canvas_revision": canvas.revision,
                "requests_prepared": model_requests,
                "approx_remaining_model_calls_after_this": max(0, max_llm_calls - model_requests),
                "tool_calls_observed": tool_calls,
                "approx_remaining_tool_calls": max(0, max_tool_calls - tool_calls),
                "successful_tools": successful_tools,
                "primitive_operations_committed": successful_tools
                - batch_successes
                + batch_operations,
                "repeated_primitive_operations": repeated_operations,
                "batch_available": batch_available,
                "seconds_remaining_estimate": max(
                    0, int(timeout_seconds - (monotonic() - started))
                ),
            }
            progress.update(
                time_guidance(
                    seconds_remaining=progress["seconds_remaining_estimate"],
                    model_calls_after_this=progress["approx_remaining_model_calls_after_this"],
                    tool_calls_remaining=progress["approx_remaining_tool_calls"],
                    recent_response_ms=recent_response_ms,
                    has_artwork=successful_tools > 0 and canvas.png_bytes() != initial_png,
                )
            )
            # This context is transient and not appended to persistent conversation history.
            llm_request.contents = [
                content
                for content in llm_request.contents
                if not (
                    content.role == "user"
                    and len(content.parts or []) == 1
                    and (content.parts[0].text or "").startswith(PROGRESS_LABEL + "\n")
                )
            ]
            original_history_chars = history_text_chars(llm_request.contents)
            llm_request.contents, omitted = compact_history(
                llm_request.contents, char_limit=HISTORY_CHAR_LIMIT
            )
            progress["older_tool_exchanges_omitted"] = omitted
            if omitted:
                compaction_requests += 1
                max_omitted_exchanges = max(max_omitted_exchanges, omitted)
            llm_request.contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part(text=PROGRESS_LABEL + "\n" + json.dumps(progress))],
                )
            )
            history_chars = history_text_chars(llm_request.contents)
            max_context_chars = max(max_context_chars, original_history_chars)
            max_sent_context_chars = max(max_sent_context_chars, history_chars)
            if journal is not None:
                emit(
                    {
                        "kind": "model_request",
                        "number": model_requests,
                        "revision": canvas.revision,
                        "progress": progress,
                        "history_text_chars": history_chars,
                        "original_history_text_chars": original_history_chars,
                        "omitted_tool_exchanges": omitted,
                    }
                )
                checkpoint("running", "in_progress")
            request_started = monotonic()
            return None

        def after_model_callback(callback_context, llm_response):
            nonlocal model_duration_ms, model_responses, request_started
            elapsed = (
                round((monotonic() - request_started) * 1000, 3)
                if request_started is not None
                else None
            )
            request_started = None
            model_responses += 1
            if elapsed is not None:
                model_duration_ms += elapsed
                recent_response_ms.append(elapsed)
            usage = llm_response.usage_metadata
            reported = {}
            for name in ("prompt_token_count", "candidates_token_count", "total_token_count"):
                value = getattr(usage, name, None)
                if type(value) is int and value >= 0:
                    reported[name] = value
                    usage_counts[name] = usage_counts.get(name, 0) + value
                    usage_reports[name] = usage_reports.get(name, 0) + 1
            if journal is not None:
                emit(
                    {
                        "kind": "model_response",
                        "number": model_responses,
                        "duration_ms": elapsed,
                        "reported_tokens": reported,
                    }
                )
            return None

        agent.before_model_callback = before_model_callback
        agent.after_model_callback = after_model_callback
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)
        runner = Runner(agent=agent, app_name=APP_NAME, session_service=sessions)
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
                    # ADK can report execution exceptions as error events.
                    if event.error_code == "LlmCallsLimitExceededError":
                        raise PainterLimitError("model_call_limit")
                    if event.error_code == "PainterLimitError":
                        raise PainterLimitError("tool_call_limit")
                    if event.error_code or event.error_message:
                        raise PainterError("ADK returned an error event.")
                    if not event.content:
                        continue
                    visible = []
                    for part in event.content.parts or []:
                        if part.function_call:
                            call = part.function_call
                            tool_calls += 1
                            if call.name == "draw_batch":
                                batch_calls += 1
                            item = {
                                "kind": "tool_call",
                                "author": event.author,
                                "name": call.name,
                                "id": call.id,
                                "arguments": call.args or {},
                            }
                            if journal is not None:
                                item["number"] = tool_calls
                            emit(item)
                        if part.function_response:
                            response = part.function_response
                            result = response.response or {}
                            ok = result.get("status") == "ok"
                            if ok:
                                successful_tools += 1
                            else:
                                failed_tools += 1
                            if response.name == "draw_batch":
                                if ok:
                                    batch_successes += 1
                                    batch_operations += result.get("batch_operations", 0)
                                else:
                                    batch_failures += 1
                            argument_corrections += result.get("argument_corrections", 0)
                            unchanged_tools += int(ok and result.get("canvas_changed") is False)
                            repeated_operations += result.get("repeated_operations", 0)
                            tool_duration_ms += result.get("tool_duration_ms", 0)
                            emit(
                                {
                                    "kind": "tool_result",
                                    "author": event.author,
                                    "name": response.name,
                                    "id": response.id,
                                    "result": result,
                                }
                            )
                            checkpoint("running", "in_progress")
                        if part.text and not part.thought:
                            visible.append(part.text)
                    if visible:
                        text = "".join(visible)
                        emit({"kind": "message", "author": event.author, "text": text})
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
    except TimeoutError:
        finish("interrupted", "timeout")
        raise
    except LlmCallsLimitExceededError as exc:
        finish("interrupted", "model_call_limit")
        raise PainterLimitError("model_call_limit") from exc
    except PainterLimitError as exc:
        finish("interrupted", exc.reason)
        raise
    except asyncio.CancelledError:
        finish("interrupted", "cancelled")
        raise
    except PainterError as exc:
        finish("failed", str(exc))
        raise
    except Exception as exc:
        finish("failed", type(exc).__name__)
        raise
    finish("completed", "finished_turn")
    return PaintingResult(
        png=png,
        summary=_safe(final_text.strip(), settings.api_key),
        revision=canvas.revision,
        trace=trace,
        tool_calls=tool_calls,
        successful_tools=successful_tools,
        model_id=_safe(settings.model_id, settings.api_key),
    )


def save_result(result: PaintingResult, output_root: Path) -> Path:
    """Publish a new complete demo bundle; never overwrite previous outputs."""
    journal = DemoJournal(output_root, progress=False)
    journal.start()
    for item in result.trace:
        journal.append(item)
    journal.checkpoint(
        result.png,
        {
            "run_id": journal.path.name,
            "status": "completed",
            "reason": "finished_turn",
            "created_at": datetime.now(UTC).isoformat(),
            "model_id": result.model_id,
            "image_sha256": snapshot_sha256(result.png),
            "revision": result.revision,
            "tool_calls": result.tool_calls,
            "successful_tools": result.successful_tools,
            "summary": result.summary,
        },
    )
    return journal.path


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
    parser.add_argument("--snapshots", action="store_true", help="Retain observed revision PNGs.")
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    journal = DemoJournal(args.output_dir, snapshots=args.snapshots)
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
                journal=journal,
            )
        )
        path = journal.path
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ValueError:
        print("Invalid subject, guidance, or execution limits. See --help.", file=sys.stderr)
        return 2
    except TimeoutError:
        print(
            f"Painter timeout reached ({args.timeout}s). Partial output retained.", file=sys.stderr
        )
        return 1
    except PainterLimitError as exc:
        print(f"{exc} Partial output retained.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Painter interrupted. Inspect the local run directory.", file=sys.stderr)
        return 130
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
