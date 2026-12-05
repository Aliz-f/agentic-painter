"""One native ADK invocation for the complete Painter–Critic workflow."""

import asyncio
import json
from contextlib import aclosing
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from google.adk.agents import LoopAgent
from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import Settings
from app.domain.painting import MAX_ROUNDS, RunRequest, RunResult
from app.infrastructure.agents.critic import (
    CRITIC_NAME,
    REVIEW_KEY,
    CriticInput,
    build_critic,
    validate_review,
)
from app.infrastructure.agents.demo_context import compact_history
from app.infrastructure.agents.painter import PAINTER_NAME, PainterRequest, build_painter
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.agents.workflow_journal import WorkflowJournal
from app.infrastructure.canvas import Canvas

APP_NAME = "agentic_painter"
USER_ID = "local_painter"
PAINTER_CONTEXT = "[Agentic Painter: workflow round context]"


class WorkflowError(RuntimeError):
    """The native workflow did not complete consistently."""


class WorkflowLimitError(WorkflowError):
    """Execution budget reached, not a normal round-cap completion."""


def bounded_feedback(review: dict | None) -> str:
    """Prioritize complete suggestions and issues; bound only the context copy."""
    if review is None:
        return ""
    lines = [f"Round {review['round_number']}: {review['decision']}"]
    for field in ("suggestions", "issues", "strengths"):
        for item in review[field]:
            line = f"{field}: {item}"
            if len("\n".join([*lines, line])) <= 4000:
                lines.append(line)
    remaining = 4000 - len("\n".join(lines))
    if remaining > 12:
        lines.append(("rationale: " + review["rationale"])[: remaining - 1])
    return "\n".join(lines)


class AdkPaintingEngine:
    """Run-local composition; callbacks observe turns, never schedule agents."""

    def __init__(self, settings: Settings, output_root: Path, *, progress: bool = False):
        self.settings = settings
        self.output_root = output_root
        self.progress = progress

    async def run(self, request: RunRequest) -> RunResult:
        journal = WorkflowJournal(self.output_root, self.settings.api_key, progress=self.progress)
        canvas = Canvas()
        started = monotonic()
        created_at = datetime.now(UTC).isoformat()
        number = 0
        requests = 0
        turn_requests = 0
        review = None
        snapshot = None
        painter_summary = ""
        stage = "ready"
        escalated = False
        rounds = []

        def status(value, reason):
            journal.json_file(
                "summary.json",
                {
                    "run_id": journal.path.name,
                    "subject": request.subject,
                    "style": request.style,
                    "status": value,
                    "stop_reason": reason,
                    "created_at": created_at,
                    "model_id": self.settings.model_id,
                    "elapsed_seconds": round(monotonic() - started, 3),
                    "model_requests_prepared": requests,
                    "rounds_completed": len(rounds),
                    "rounds": rounds,
                    "limits": {
                        "max_rounds": MAX_ROUNDS,
                        "max_llm_calls": request.max_llm_calls,
                        "timeout_seconds": request.timeout_seconds,
                    },
                },
            )

        def emit(kind, **payload):
            journal.emit(kind, number, **payload)

        def prepare(llm_request, author, png):
            nonlocal requests, turn_requests
            llm_request.contents, omitted = compact_history(llm_request.contents)
            requests += 1
            turn_requests += 1
            emit(
                "model_request",
                author=author,
                number=requests,
                image_sha256=snapshot_sha256(png),
                compacted_pairs=omitted,
            )

        def before_painter(context):
            nonlocal number, stage, snapshot, painter_summary, turn_requests
            if stage != "ready" or number >= MAX_ROUNDS or escalated:
                raise WorkflowError("Unexpected Painter turn.")
            if number and (review is None or review["decision"] != "CONTINUE"):
                raise WorkflowError("Missing previous CONTINUE review.")
            number += 1
            stage = "painting"
            snapshot = None
            painter_summary = ""
            turn_requests = 0
            context.state["round_number"] = number
            context.state["painter_summary"] = ""
            context.state["previous_review"] = review
            context.state["latest_feedback"] = bounded_feedback(review)
            emit("turn_start", author=PAINTER_NAME)

        def after_painter(context):
            nonlocal snapshot, stage, painter_summary
            if stage != "painting":
                raise WorkflowError("Unexpected Painter completion.")
            summary = context.state.get("painter_summary")
            if not isinstance(summary, str) or not summary.strip():
                raise WorkflowError("Painter ended without a visible summary.")
            painter_summary = summary
            png = canvas.png_bytes()
            name = f"round_{number:03d}.png"
            journal.png_file(name, png, immutable=True)
            snapshot = (journal.path / name).read_bytes()
            if snapshot != png:
                raise WorkflowError("Saved round bytes differ from canvas.")
            stage = "snapshot_saved"
            emit("snapshot", author=PAINTER_NAME, image_sha256=snapshot_sha256(snapshot))
            emit("turn_end", author=PAINTER_NAME)

        def critic_input():
            if stage != "reviewing" or snapshot is None:
                raise WorkflowError("Critic requires a saved round snapshot.")
            return CriticInput(
                subject=request.subject,
                style=request.style,
                png=snapshot,
                round_number=number,
                painter_summary=painter_summary[:4000],
                prior_feedback=bounded_feedback(review),
            )

        def accept_review(stored, native_stop):
            nonlocal review, stage, escalated
            if stage != "reviewing" or snapshot is None or not isinstance(stored, dict):
                raise WorkflowError("Unexpected Critic review.")
            digest = snapshot_sha256(snapshot)
            if stored.get("image_sha256") != digest:
                raise WorkflowError("Critic reviewed a different image.")
            parsed = validate_review(
                {key: value for key, value in stored.items() if key != "image_sha256"}, number
            )
            if native_stop != (parsed.decision == "STOP"):
                raise WorkflowError("Critic decision and native escalation disagree.")
            review = {**parsed.as_json(), "image_sha256": digest}
            journal.json_file(f"review_{number:03d}.json", review, immutable=True)
            rounds.append(
                {
                    "round_number": number,
                    "image": f"round_{number:03d}.png",
                    "review": f"review_{number:03d}.json",
                    "image_sha256": digest,
                    "decision": parsed.decision,
                    "score": parsed.score,
                }
            )
            escalated = native_stop
            stage = "ready"
            emit("review", author=CRITIC_NAME, review=review)
            emit("turn_end", author=CRITIC_NAME)
            status("running", "in_progress")

        status("running", "in_progress")
        journal.png_file("partial.png", canvas.png_bytes())
        emit("message", author="user", subject=request.subject, style=request.style)
        try:
            painter = build_painter(self.settings, canvas, enable_batch=request.enable_batch)
            critic = build_critic(self.settings, critic_input)
            painter_model = painter.before_model_callback
            critic_model = critic.before_model_callback
            critic_before = critic.before_agent_callback

            def painter_request(context, llm_request):
                result = painter_model(context, llm_request)
                context_data = {
                    "subject": request.subject,
                    "style": request.style,
                    "round_number": number,
                    "feedback": bounded_feedback(review),
                    "model_calls_remaining": max(0, request.max_llm_calls - requests - 1),
                    "seconds_remaining": max(
                        0, int(request.timeout_seconds - (monotonic() - started))
                    ),
                    "finish_now": turn_requests >= 29 and canvas.revision > 0,
                }
                llm_request.contents = [
                    content
                    for content in llm_request.contents
                    if not (
                        content.role == "user"
                        and len(content.parts or []) == 1
                        and (content.parts[0].text or "").startswith(PAINTER_CONTEXT + "\n")
                    )
                ]
                llm_request.contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part(text=PAINTER_CONTEXT + "\n" + json.dumps(context_data))],
                    )
                )
                prepare(llm_request, PAINTER_NAME, canvas.png_bytes())
                return result

            def before_critic(context):
                nonlocal stage, turn_requests
                if stage != "snapshot_saved":
                    raise WorkflowError("Critic must follow a completed Painter turn.")
                stage = "reviewing"
                turn_requests = 0
                emit("turn_start", author=CRITIC_NAME)
                return critic_before(context)

            def critic_request(context, llm_request):
                result = critic_model(context, llm_request)
                prepare(llm_request, CRITIC_NAME, snapshot)
                return result

            painter.before_agent_callback = before_painter
            painter.after_agent_callback = after_painter
            painter.before_model_callback = painter_request
            critic.before_agent_callback = before_critic
            critic.before_model_callback = critic_request
            workflow = LoopAgent(
                name="painting_workflow", sub_agents=[painter, critic], max_iterations=MAX_ROUNDS
            )
            sessions = InMemorySessionService()
            session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)
            runner = Runner(agent=workflow, app_name=APP_NAME, session_service=sessions)
            async with asyncio.timeout(request.timeout_seconds):
                async with aclosing(
                    runner.run_async(
                        user_id=USER_ID,
                        session_id=session.id,
                        new_message=PainterRequest(request.subject, request.style).message(),
                        run_config=RunConfig(max_llm_calls=request.max_llm_calls),
                    )
                ) as events:
                    async for event in events:
                        if event.error_code == "LlmCallsLimitExceededError":
                            raise WorkflowLimitError("model_call_limit")
                        if event.error_code or event.error_message:
                            raise WorkflowError("ADK returned an error event.")
                        for part in event.content.parts or [] if event.content else []:
                            if part.function_call:
                                call = part.function_call
                                emit(
                                    "tool_call",
                                    author=event.author,
                                    name=call.name,
                                    id=call.id,
                                    arguments=call.args or {},
                                )
                            if part.function_response:
                                reply = part.function_response
                                emit(
                                    "tool_result",
                                    author=event.author,
                                    name=reply.name,
                                    id=reply.id,
                                    result=reply.response or {},
                                )
                                if event.author == PAINTER_NAME:
                                    journal.png_file("partial.png", canvas.png_bytes())
                            if part.text and not part.thought:
                                emit("message", author=event.author, text=part.text)
                        if event.usage_metadata:
                            emit(
                                "usage",
                                author=event.author,
                                usage=event.usage_metadata.model_dump(exclude_none=True),
                            )
                        stored = event.actions.state_delta.get(REVIEW_KEY)
                        if stored is not None:
                            if event.author != CRITIC_NAME:
                                raise WorkflowError("Unexpected review author.")
                            accept_review(stored, bool(event.actions.escalate))
                        elif event.actions.escalate:
                            raise WorkflowError("Escalation without a validated Critic review.")
            final_session = await sessions.get_session(
                app_name=APP_NAME, user_id=USER_ID, session_id=session.id
            )
            if (
                stage != "ready"
                or review is None
                or len(rounds) != number
                or final_session is None
                or final_session.state.get(REVIEW_KEY) != review
            ):
                raise WorkflowError("Incomplete native workflow.")
            if escalated:
                reason = "critic_approved"
            elif number == MAX_ROUNDS and review["decision"] == "CONTINUE":
                reason = "max_rounds"
            else:
                raise WorkflowError("Native workflow ended before STOP or the round cap.")
            emit("run_end", status="completed", reason=reason)
            status("completed", reason)
            (journal.path / "partial.png").unlink(missing_ok=True)
            return RunResult(journal.path, number, reason)
        except (
            TimeoutError,
            asyncio.CancelledError,
            WorkflowLimitError,
            LlmCallsLimitExceededError,
        ) as exc:
            if isinstance(exc, TimeoutError):
                reason = "timeout"
            elif isinstance(exc, asyncio.CancelledError):
                reason = "cancelled"
            else:
                reason = "model_call_limit"
            journal.png_file("partial.png", canvas.png_bytes())
            emit("run_end", status="interrupted", reason=reason)
            status("interrupted", reason)
            raise
        except Exception as exc:
            journal.png_file("partial.png", canvas.png_bytes())
            emit("run_end", status="failed", reason=type(exc).__name__)
            status("failed", type(exc).__name__)
            raise
