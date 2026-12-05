"""Evaluate one existing 200x200 RGB PNG through native ADK, without drawing."""

import argparse
import asyncio
import json
import logging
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
from app.infrastructure.agents.critic import (
    CRITIC_NAME,
    REVIEW_KEY,
    CriticError,
    CriticInput,
    build_critic,
    parse_review,
)
from app.infrastructure.agents.trace import safe_trace
from app.infrastructure.agents.vision import MAX_PNG_BYTES, VisionError

APP_NAME = "agentic_painter_critic_demo"
USER_ID = "local_critic"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "critic-demos"


@dataclass(frozen=True)
class CriticResult:
    review: dict[str, Any]
    trace: list[dict[str, Any]]
    elapsed_seconds: float
    model_requests_prepared: int
    escalated: bool


class CriticJournal:
    """One local review bundle, including the exact reviewed input and failures."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.path: Path | None = None

    def start(self, task: CriticInput) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / uuid4().hex
        self.path.mkdir()
        (self.path / "reviewed.png").write_bytes(task.png)
        (self.path / "conversation.jsonl").touch(exist_ok=False)
        print(f"Output directory: {self.path}", flush=True)

    def append(self, item: dict) -> None:
        with (self.path / "conversation.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(item, allow_nan=False) + "\n")

    def write_json(self, filename: str, data: dict) -> None:
        temporary = self.path / f".{filename}.tmp"
        temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(self.path / filename)


async def run_critic(
    settings: Settings,
    task: CriticInput,
    *,
    max_llm_calls: int = 4,
    timeout_seconds: int = 120,
    journal: CriticJournal | None = None,
) -> CriticResult:
    """Single Runner invocation; the native tool stores and ends the assessment."""
    if type(max_llm_calls) is not int or not 1 <= max_llm_calls <= 10:
        raise ValueError("max_llm_calls must be an integer in 1..10.")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 600:
        raise ValueError("timeout must be an integer in 1..600.")
    started = monotonic()
    created_at = datetime.now(UTC).isoformat()
    trace: list[dict] = []
    requests = 0
    escalated = False

    def emit(item):
        item = safe_trace(item, settings.api_key)
        trace.append(item)
        if journal is not None:
            journal.append(item)

    def status(value, reason):
        if journal is not None:
            journal.write_json(
                "summary.json",
                safe_trace(
                    {
                        "run_id": journal.path.name,
                        "status": value,
                        "reason": reason,
                        "created_at": created_at,
                        "model_id": settings.model_id,
                        "round_number": task.round_number,
                        "image_sha256": task.image_sha256,
                        "elapsed_seconds": round(monotonic() - started, 3),
                        "model_requests_prepared": requests,
                        "escalated": escalated,
                        "limits": {
                            "max_llm_calls": max_llm_calls,
                            "timeout_seconds": timeout_seconds,
                        },
                    },
                    settings.api_key,
                ),
            )

    if journal is not None:
        journal.start(task)
        status("running", "in_progress")
    emit({"kind": "message", "author": "user", "context": task.context()})
    try:
        agent = build_critic(settings, lambda: task)
        original_callback = agent.before_model_callback

        def before_model_callback(callback_context, llm_request):
            nonlocal requests
            original_callback(callback_context, llm_request)
            requests += 1
            emit({"kind": "model_request", "number": requests, "image_sha256": task.image_sha256})
            status("running", "in_progress")
            return None

        agent.before_model_callback = before_model_callback
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)
        runner = Runner(agent=agent, app_name=APP_NAME, session_service=sessions)
        message = types.Content(
            role="user", parts=[types.Part(text="Evaluate the supplied artwork.")]
        )
        async with asyncio.timeout(timeout_seconds):
            async with aclosing(
                runner.run_async(
                    user_id=USER_ID,
                    session_id=session.id,
                    new_message=message,
                    run_config=RunConfig(max_llm_calls=max_llm_calls),
                )
            ) as events:
                async for event in events:
                    if event.error_code == "LlmCallsLimitExceededError":
                        raise CriticError("model_call_limit")
                    if event.error_code or event.error_message:
                        raise CriticError("ADK returned an error event.")
                    if event.actions.escalate:
                        if event.author != CRITIC_NAME:
                            raise CriticError("Unexpected escalation author.")
                        escalated = True
                    for part in event.content.parts or [] if event.content else []:
                        if part.function_call:
                            call = part.function_call
                            emit(
                                {
                                    "kind": "tool_call",
                                    "author": event.author,
                                    "name": call.name,
                                    "id": call.id,
                                    "arguments": call.args or {},
                                }
                            )
                        if part.function_response:
                            reply = part.function_response
                            emit(
                                {
                                    "kind": "tool_result",
                                    "author": event.author,
                                    "name": reply.name,
                                    "id": reply.id,
                                    "result": reply.response or {},
                                }
                            )
                        if part.text and not part.thought:
                            emit({"kind": "message", "author": event.author, "text": part.text})
        final_session = await sessions.get_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session.id
        )
        stored = final_session.state.get(REVIEW_KEY) if final_session else None
        if not isinstance(stored, dict) or stored.get("image_sha256") != task.image_sha256:
            raise CriticError("Critic did not persist a valid review of the supplied image.")
        fields = {key: value for key, value in stored.items() if key != "image_sha256"}
        review = parse_review(json.dumps(fields), task.round_number)
        if escalated != (review.decision == "STOP"):
            raise CriticError("Review decision and native escalation disagree.")
        safe_review = safe_trace(stored, settings.api_key)
        if journal is not None:
            journal.write_json("review.json", safe_review)
        emit({"kind": "run_end", "status": "completed", "decision": review.decision})
        status("completed", "validated_review")
        return CriticResult(
            review=safe_review,
            trace=trace,
            elapsed_seconds=round(monotonic() - started, 3),
            model_requests_prepared=requests,
            escalated=escalated,
        )
    except (TimeoutError, asyncio.CancelledError) as exc:
        reason = "timeout" if isinstance(exc, TimeoutError) else "cancelled"
        emit({"kind": "run_end", "status": "interrupted", "reason": reason})
        status("interrupted", reason)
        raise
    except LlmCallsLimitExceededError:
        emit({"kind": "run_end", "status": "interrupted", "reason": "model_call_limit"})
        status("interrupted", "model_call_limit")
        raise
    except CriticError as exc:
        if str(exc) == "model_call_limit":
            emit({"kind": "run_end", "status": "interrupted", "reason": "model_call_limit"})
            status("interrupted", "model_call_limit")
        else:
            emit({"kind": "run_end", "status": "failed", "reason": "CriticError"})
            status("failed", "CriticError")
        raise
    except Exception as exc:
        emit({"kind": "run_end", "status": "failed", "reason": type(exc).__name__})
        status("failed", type(exc).__name__)
        raise


def read_png(path: Path) -> bytes:
    with path.open("rb") as file:
        png = file.read(MAX_PNG_BYTES + 1)
    if len(png) > MAX_PNG_BYTES:
        raise VisionError("Expected bounded PNG bytes.")
    return png


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--style", default="")
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--painter-summary", default="")
    parser.add_argument("--prior-feedback", default="")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-llm-calls", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    try:
        task = CriticInput(
            subject=args.subject,
            png=read_png(args.image),
            round_number=args.round,
            style=args.style,
            painter_summary=args.painter_summary,
            prior_feedback=args.prior_feedback,
        )
        settings = load_settings()
        journal = CriticJournal(args.output_dir)
        result = asyncio.run(
            run_critic(
                settings,
                task,
                max_llm_calls=args.max_llm_calls,
                timeout_seconds=args.timeout,
                journal=journal,
            )
        )
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (ValueError, OSError):
        print("Invalid PNG, task, output path or execution limits. See --help.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Critic interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Critic failed ({type(exc).__name__}). Inspect local diagnostics.", file=sys.stderr)
        return 1
    print(json.dumps(result.review, indent=2))
    print(f"PASS: validated {result.review['decision']} review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
