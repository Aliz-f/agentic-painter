"""One native ADK invocation for the complete Painter–Critic workflow."""

import asyncio
import json
from contextlib import aclosing
from pathlib import Path
from time import monotonic

from google.adk.agents import LoopAgent
from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.application.runs import RunJournal, RunService
from app.config import Settings
from app.domain.painting import MAX_ROUNDS, RunRequest, RunResult
from app.infrastructure.agents.critic import (
    CRITIC_NAME,
    REVIEW_KEY,
    CriticInput,
    build_critic,
    validate_review,
)
from app.infrastructure.agents.demo_context import (
    compact_history,
    drop_failed_batch_exchanges,
    drop_failed_coordinate_exchanges,
    history_text_chars,
)
from app.infrastructure.agents.evidence import EVIDENCE_VERSION, provenance, verify_run
from app.infrastructure.agents.painter import PAINTER_NAME, PainterRequest, build_painter
from app.infrastructure.agents.reliability import ReliableLiteLLMClient
from app.infrastructure.agents.trace import safe_trace
from app.infrastructure.agents.turn_policy import PainterTurnPolicy
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.canvas import Canvas
from app.infrastructure.persistence.sqlite import SQLiteRunStore

APP_NAME = "agentic_painter"
USER_ID = "local_painter"
PAINTER_CONTEXT = "[Agentic Painter: workflow round context]"
PAINTER_WORKFLOW_GUIDANCE = """
For this workflow, work efficiently within the provided per-turn budget. Round 1:
establish the complete composition with short ordered batches (prefer 2–5 primitives);
prioritize all essential recognizable objects before detail. Read background_operations_remaining:
up to two initial full-canvas base layers (prefer one; fill then gradient is allowed)
may precede all local drawing in round 1. Once local drawing begins or the allowance is
zero, never reset the canvas, including inside a batch. For a simple task use only
necessary primitives; as soon as the requested scene is visible, return final text and
let Critic review it. Never call a drawing tool to announce completion. Do not start over.
In later rounds, only repair the highest-priority one or two Critic issues; preserve
the successful parts and existing scale, palette and placement. Do not expand small
foreground elements into dominant objects or cover the sky, focal point or reflections.
Use small edits, not full-canvas fills or new complete compositions. Read refinement_budget:
remaining_net_pixels is the unused allowance relative to the round-start image, not
a license to repaint that many pixels indiscriminately. Prefer small bounding boxes
and thin strokes. After a pixel-budget rejection, make one smaller direct edit or
finish the turn; do not retry broad gradients. If a polyline leaves and re-enters
the canvas, split it into separate in-bounds strokes; never connect invisible segments.
Check recent review
history; if a repair failed, change the construction method rather than repeat it.
Keep silhouette dimensions proportional to neighboring objects; do not extend a small
object to the canvas edge just to improve visibility. Reconstruct the local background
before replacing a shape, and do not cover the replacement with a later opaque fill.
Transparent opacity=0 does not erase existing pixels. When correcting a shape, use a
small background-matched repair first, then draw the replacement. If recent scores
are flat or declining, concentrate on one repair and inspect it before adding more.
Inspect each result; avoid repeated identical operations and unnecessary polish. Do not exceed
the remaining primitive budget. If batch_available is false, use direct primitives.
After a malformed batch, use one direct primitive or a shorter corrected batch. Batch
remains available after one failure because hiding it can cause a wasted unavailable-tool
request; two consecutive counted failures still disable it. Coordinate-range rejections
and turn-policy deferrals do not count toward the batch breaker. The failed batch applied no operations;
never repeat its malformed JSON. Never
submit an empty batch, use prose, Markdown or backticks inside JSON, or mix a batch with
other drawing calls in the same response. If a restart is rejected, omit the reset and
submit only necessary local edits; no part of the rejected batch was applied.
If unresolved_tool_error is nonempty, use it to avoid repeating the last failed operation,
even across rounds. Submit only one corrected direct primitive or one short batch per response.
Use actual pixel coordinates 0..199 for direct tools and ordinary arrays. If planning on a
0..999 grid, explicitly declare normalized_1000 in the batch JSON envelope. Do not mix spaces.
Check all vertices, endpoints and box coordinates before sending.
Respect provider_attempts_remaining as well as model_calls_remaining; retries consume transport attempts.
If finish_now is true, return a concise truthful visible summary immediately.
The runtime may close a bounded Painter turn and forward the existing canvas for
independent review; this is not Critic approval or a claim that the art is complete.
"""


class WorkflowError(RuntimeError):
    """The native workflow did not complete consistently."""


class WorkflowLimitError(WorkflowError):
    """Execution budget reached, not a normal round-cap completion."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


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
        store = SQLiteRunStore(self.output_root, self.settings.api_key, progress=self.progress)
        return await RunService(self, store).run(request)

    async def execute(self, request: RunRequest, journal: RunJournal) -> RunResult:
        canvas = Canvas()
        started = monotonic()
        loop = asyncio.get_running_loop()
        owner_task = asyncio.current_task()
        global_deadline = loop.time() + request.timeout_seconds
        watchdog = None
        deadline_reason = "timeout"
        turn_deadline = global_deadline
        created_at = journal.created_at
        number = 0
        requests = 0
        provider_attempts = 0
        provider_retries = 0
        provider_errors = 0
        last_provider_error = None
        last_model_error = None
        active_attempt = None
        turn_requests = 0
        critic_requests = 0
        critic_errors = 0
        last_critic_error = None
        turn_started = started
        last_model_started = None
        recent_latency = []
        painter_turn_history: list[types.Content] = []
        painter_policy = PainterTurnPolicy(request, canvas)
        blank_png = canvas.png_bytes()
        painter_end_reason = "model_summary"
        painter_metrics = {}
        unchanged_rounds = 0
        reviewed_hashes = set()
        review = None
        snapshot = None
        painter_summary = ""
        stage = "ready"
        escalated = False
        rounds = []
        run_provenance = None

        def termination_diagnostic(reason):
            hints = {
                "timeout": "Overall run deadline reached. Review RUN_TIMEOUT_SECONDS.",
                "painter_request_timeout": (
                    "Painter request deadline reached. Check model load and VPN; "
                    "review MODEL_REQUEST_SECONDS."
                ),
                "critic_request_timeout": (
                    "Critic request deadline reached. Check model load and VPN; "
                    "review MODEL_REQUEST_SECONDS."
                ),
                "painter_turn_timeout": "Painter hard turn deadline reached. Review turn budgets.",
                "critic_turn_timeout": "Critic hard turn deadline reached. Review CRITIC_TURN_SECONDS.",
                "model_call_limit": "Model request or transport attempt budget exhausted.",
                "model_malformed_function_call": "Model returned invalid tool-call JSON. Inspect the agent and request; no turn replay.",
                "model_token_limit": "Model response reached its output token limit. Inspect the request complexity.",
                "model_response_error": "ADK could not process the model response. Inspect the recorded agent and request.",
                "cancelled_by_user": "User interrupted the run; existing evidence is retained.",
                "cancelled": "Execution cancelled; check local server or shutdown.",
                "painter_no_artwork": "Painter did not commit drawing before the execution guard stopped it.",
                "critic_call_limit": "Critic exhausted its allowed requests without a valid review.",
                "critic_turn_time_limit": "Critic exhausted its turn time without a valid review.",
                "stalled_refinement": "Repeated reviewed image hashes without Critic approval.",
            }
            hint = hints.get(reason)
            if hint is None and last_provider_error is not None:
                hint = last_provider_error["hint"]
            return {
                "reason": reason,
                "hint": hint or "Inspect recorded activity, tool results and local evidence.",
                "round_number": number,
                "stage": stage,
                "request_number": requests or None,
                "agent": {"painting": PAINTER_NAME, "reviewing": CRITIC_NAME}.get(stage),
                "attempt": active_attempt,
                "model_error": last_model_error,
                "request_elapsed_seconds": (
                    round(monotonic() - last_model_started, 3)
                    if last_model_started is not None
                    else None
                ),
            }

        def summary_data(value, reason):
            return {
                "evidence_version": EVIDENCE_VERSION,
                "provenance": run_provenance,
                "batch_enabled": request.enable_batch,
                "critic_previous_image_comparison": False,
                "run_id": journal.path.name,
                "subject": request.subject,
                "style": request.style,
                "status": value,
                "stop_reason": reason,
                "created_at": created_at,
                "model_id": self.settings.model_id,
                "elapsed_seconds": round(monotonic() - started, 3),
                "model_requests_prepared": requests,
                "provider_attempts": provider_attempts,
                "provider_retries": provider_retries,
                "provider_errors": provider_errors,
                "transport_evidence_version": 1,
                "last_provider_error": last_provider_error,
                "termination_diagnostic": (
                    termination_diagnostic(reason) if value in ("failed", "interrupted") else None
                ),
                "rounds_completed": len(rounds),
                "active_round": number,
                "active_stage": stage,
                "painter_progress": painter_policy.metrics(),
                "critic_progress": {
                    "model_requests": critic_requests,
                    "rejected_reviews": critic_errors,
                    "last_rejection": last_critic_error,
                },
                "rounds": rounds,
                "limits": {
                    "max_rounds": MAX_ROUNDS,
                    "max_llm_calls": request.max_llm_calls,
                    "timeout_seconds": request.timeout_seconds,
                    "max_painter_calls": request.max_painter_calls,
                    "max_refinement_calls": request.max_refinement_calls,
                    "max_critic_calls": request.max_critic_calls,
                    "painter_turn_seconds": request.painter_turn_seconds,
                    "refinement_turn_seconds": request.refinement_turn_seconds,
                    "critic_turn_seconds": request.critic_turn_seconds,
                    "model_request_seconds": request.model_request_seconds,
                    "model_attempt_seconds": request.model_attempt_seconds,
                    "max_model_retries": request.max_model_retries,
                    "model_retry_backoff_seconds": request.model_retry_backoff_seconds,
                    "turn_grace_seconds": 60,
                    "max_painter_tools": request.max_painter_tools,
                    "max_painter_primitives": request.max_painter_primitives,
                    "max_refinement_primitives": request.max_refinement_primitives,
                    "max_refinement_change": request.max_refinement_change,
                },
            }

        def status(value, reason):
            journal.json_file("summary.json", summary_data(value, reason))

        def emit(kind, **payload):
            journal.emit(kind, number, **payload)

        def cancelling():
            return (watchdog is not None and watchdog.expired()) or (
                owner_task is not None and owner_task.cancelling() > 0
            )

        def ensure_active():
            if watchdog is not None and watchdog.expired():
                raise TimeoutError(deadline_reason)
            if owner_task is not None and owner_task.cancelling():
                raise asyncio.CancelledError

        def arm_watchdog(author=None, *, in_flight=True):
            """Cancel the single native invocation if an in-flight turn stalls."""
            nonlocal deadline_reason
            if watchdog is None or cancelling():
                return
            deadline, reason = global_deadline, "timeout"
            if author is not None:
                if in_flight:
                    request_deadline = loop.time() + request.model_request_seconds
                    if request_deadline < deadline:
                        deadline, reason = request_deadline, f"{author}_request_timeout"
                if turn_deadline < deadline:
                    deadline, reason = turn_deadline, f"{author}_turn_timeout"
            deadline_reason = reason
            watchdog.reschedule(deadline)

        def record_latency():
            nonlocal last_model_started
            if last_model_started is not None:
                recent_latency.append(monotonic() - last_model_started)
                del recent_latency[:-3]
                last_model_started = None

        def remaining_transport():
            deadline = watchdog.when() if watchdog is not None else global_deadline
            return max(0.0, deadline - loop.time())

        def transport_report(author, kind, **payload):
            nonlocal provider_attempts, provider_retries, provider_errors, last_provider_error
            nonlocal active_attempt
            ensure_active()
            if kind == "model_attempt":
                provider_attempts += 1
                provider_retries += payload["attempt"] > 1
                active_attempt = payload["attempt"]
                last_provider_error = None
            elif payload["outcome"] == "error":
                provider_errors += 1
                last_provider_error = {**payload, "author": author, "number": requests}
            else:
                last_provider_error = None
                record_latency()
                # Tool execution is governed by the turn/global deadlines, not
                # the completed network request's deadline.
                arm_watchdog(author, in_flight=False)
            emit(kind, author=author, number=requests, **payload)

        def prepare(llm_request, author, png, *, prior_history_chars=None):
            nonlocal requests, turn_requests, last_model_started, critic_requests, active_attempt
            if provider_attempts >= request.max_llm_calls:
                raise WorkflowLimitError("model_call_limit")
            before_chars = history_text_chars(llm_request.contents)
            failed_pairs = 0
            coordinate_pairs = 0
            if author == PAINTER_NAME:
                llm_request.contents, failed_pairs = drop_failed_batch_exchanges(
                    llm_request.contents
                )
                llm_request.contents, coordinate_pairs = drop_failed_coordinate_exchanges(
                    llm_request.contents
                )
            llm_request.contents, omitted = compact_history(
                llm_request.contents,
                char_limit=6000 if author == PAINTER_NAME else 4000,
                retain_exchanges=2 if author == PAINTER_NAME else 1,
            )
            requests += 1
            turn_requests += 1
            if author == CRITIC_NAME:
                critic_requests += 1
            last_model_started = monotonic()
            active_attempt = None
            arm_watchdog(author)
            emit(
                "model_request",
                author=author,
                number=requests,
                request_timeout_seconds=request.model_request_seconds,
                effective_timeout_seconds=round(remaining_transport(), 3),
                max_attempts=request.max_model_retries + 1,
                image_sha256=snapshot_sha256(png),
                compacted_pairs=omitted,
                failed_batch_pairs_omitted=failed_pairs,
                failed_coordinate_pairs_omitted=coordinate_pairs,
                previous_image_sha256=None,
                turn_request=turn_requests,
                original_history_chars=before_chars,
                prior_history_chars=prior_history_chars,
                sent_history_chars=history_text_chars(llm_request.contents),
            )
            status("running", "in_progress")

        def before_painter(context):
            nonlocal number, stage, snapshot, painter_summary, turn_requests
            nonlocal turn_started, painter_end_reason, painter_metrics, turn_deadline
            nonlocal critic_requests, critic_errors, last_critic_error
            ensure_active()
            if stage != "ready" or number >= MAX_ROUNDS or escalated:
                raise WorkflowError("Unexpected Painter turn.")
            if number and (review is None or review["decision"] != "CONTINUE"):
                raise WorkflowError("Missing previous CONTINUE review.")
            number += 1
            stage = "painting"
            painter_policy.start(number)
            painter_turn_history.clear()
            critic_requests = 0
            critic_errors = 0
            last_critic_error = None
            painter_end_reason = "model_summary"
            painter_metrics = {}
            turn_started = monotonic()
            seconds = (
                request.painter_turn_seconds if number == 1 else request.refinement_turn_seconds
            )
            turn_deadline = loop.time() + seconds + 60
            snapshot = None
            painter_summary = ""
            turn_requests = 0
            context.state["round_number"] = number
            context.state["painter_summary"] = ""
            context.state["previous_review"] = review
            context.state["latest_feedback"] = bounded_feedback(review)
            emit("round_started")
            emit("turn_start", author=PAINTER_NAME)
            status("running", "in_progress")

        def after_painter(context):
            nonlocal snapshot, stage, painter_summary, painter_metrics
            if cancelling():
                return None
            record_latency()
            arm_watchdog()
            if stage != "painting":
                raise WorkflowError("Unexpected Painter completion.")
            summary = context.state.get("painter_summary")
            if not isinstance(summary, str) or not summary.strip():
                raise WorkflowError("Painter ended without a visible summary.")
            if number == 1 and painter_policy.primitives == 0:
                raise WorkflowLimitError("painter_no_artwork")
            painter_summary = summary
            png = canvas.png_bytes()
            name = f"round_{number:03d}.png"
            journal.png_file(name, png, immutable=True)
            snapshot = (journal.path / name).read_bytes()
            if snapshot != png:
                raise WorkflowError("Saved round bytes differ from canvas.")
            stage = "snapshot_saved"
            emit(
                "snapshot",
                author=PAINTER_NAME,
                image_sha256=snapshot_sha256(snapshot),
                painter_summary=painter_summary,
            )
            painter_metrics = {
                **painter_policy.metrics(),
                "model_requests": turn_requests,
                "elapsed_seconds": round(monotonic() - turn_started, 3),
                "end_reason": painter_end_reason,
            }
            emit("turn_end", author=PAINTER_NAME, **painter_metrics)
            status("running", "in_progress")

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
                # The provider confused previous/current images in live runs. Prior
                # feedback remains textual; production review sees one exact PNG.
                previous_png=None,
            )

        def accept_review(stored, native_stop):
            nonlocal review, stage, escalated, unchanged_rounds
            record_latency()
            arm_watchdog()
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
                    "painter": painter_metrics,
                    "critic_model_requests": turn_requests,
                    "critic_rejected_reviews": critic_errors,
                    "critic_elapsed_seconds": round(monotonic() - turn_started, 3),
                }
            )
            unchanged_rounds = unchanged_rounds + 1 if digest in reviewed_hashes else 0
            reviewed_hashes.add(digest)
            escalated = native_stop
            stage = "ready"
            emit(
                "review",
                author=CRITIC_NAME,
                review=review,
                duration_ms=round(
                    (painter_metrics["elapsed_seconds"] + monotonic() - turn_started) * 1000
                ),
            )
            emit("turn_end", author=CRITIC_NAME)
            emit("round_completed")
            status("running", "in_progress")
            if not native_stop and number < MAX_ROUNDS and unchanged_rounds >= 3:
                raise WorkflowLimitError("stalled_refinement")

        status("running", "in_progress")
        journal.png_file("partial.png", canvas.png_bytes())
        emit("message", author="user", subject=request.subject, style=request.style)
        try:
            painter = build_painter(
                self.settings, canvas, enable_batch=request.enable_batch, policy=painter_policy
            )
            painter.instruction += PAINTER_WORKFLOW_GUIDANCE
            critic = build_critic(self.settings, critic_input)
            for agent in (painter, critic):
                agent.model.llm_client = ReliableLiteLLMClient(
                    request,
                    remaining_transport,
                    lambda: request.max_llm_calls - provider_attempts,
                    lambda kind, author=agent.name, **payload: transport_report(
                        author, kind, **payload
                    ),
                    reserve_attempts=int(agent.name == PAINTER_NAME),
                )
            run_provenance = provenance(
                painter.instruction, critic.instruction, api_base=self.settings.api_base
            )
            painter_model = painter.before_model_callback
            critic_model = critic.before_model_callback
            critic_before = critic.before_agent_callback
            critic_after = critic.after_agent_callback

            def painter_request(context, llm_request):
                nonlocal painter_end_reason
                ensure_active()
                record_latency()
                png = canvas.png_bytes()
                if turn_requests:
                    painter_policy.observe_request_boundary(png)
                call_limit = (
                    request.max_painter_calls if number == 1 else request.max_refinement_calls
                )
                seconds_limit = (
                    request.painter_turn_seconds if number == 1 else request.refinement_turn_seconds
                )
                elapsed = monotonic() - turn_started
                remaining = request.timeout_seconds - (monotonic() - started)
                # Reserve time for a genuine Critic request; never fabricate a review.
                estimated = max(recent_latency, default=15)
                reserve = max(30, min(request.critic_turn_seconds, estimated + 15))
                reason = painter_policy.reason
                if reason is None and turn_requests >= call_limit:
                    reason = "painter_call_limit"
                if reason is None and elapsed >= seconds_limit:
                    reason = "painter_turn_time_limit"
                if (
                    reason is None
                    and turn_requests
                    and png != blank_png
                    and elapsed + estimated >= seconds_limit
                ):
                    reason = "painter_time_reserve"
                if reason is None and turn_requests and remaining <= reserve + estimated:
                    reason = "critic_time_reserve"
                if (
                    reason is None
                    and turn_requests
                    and request.max_llm_calls - max(requests, provider_attempts) <= 2
                ):
                    reason = "critic_call_reserve"
                if (
                    reason is None
                    and turn_requests
                    and png != blank_png
                    # A retry sequence may use less than its full request budget.
                    # Reserve one complete attempt; the watchdog still bounds retries.
                    and turn_deadline - loop.time()
                    <= min(request.model_attempt_seconds, request.model_request_seconds)
                ):
                    reason = "painter_request_time_reserve"
                if reason:
                    if png == blank_png:
                        raise WorkflowLimitError("painter_no_artwork")
                    painter_end_reason = reason
                    painter_policy.reason = reason
                    unchanged = png == painter_policy.initial_png
                    detail = (
                        "No net canvas change this turn."
                        if unchanged
                        else ("The current canvas contains committed drawing changes.")
                    )
                    text = (
                        f"[Runtime handoff: {reason}] {detail} "
                        "The Painter turn was bounded by execution policy; "
                        "the Critic must independently assess the actual image."
                    )
                    arm_watchdog()
                    emit("painter_handoff", author=PAINTER_NAME, reason=reason, text=text)
                    # Native ADK receives an explicitly runtime-authored final response,
                    # not a fabricated model assessment. No manual dispatch or escalation.
                    return LlmResponse(
                        content=types.Content(role="model", parts=[types.Part(text=text)])
                    )
                # Current pixels and bounded validated feedback describe all prior rounds.
                # Preserve native current-turn tool exchanges without replaying older turns.
                prior_chars = history_text_chars(llm_request.contents)
                llm_request.contents = [
                    PainterRequest(request.subject, request.style).message(),
                    *painter_turn_history,
                ]
                result = painter_model(context, llm_request)
                context_data = {
                    "subject": request.subject,
                    "style": request.style,
                    "canvas": {
                        "width": 200,
                        "height": 200,
                        "coordinate_min": 0,
                        "coordinate_max": 199,
                    },
                    "round_number": number,
                    "feedback": bounded_feedback(review),
                    "recent_review_history": [
                        {key: item[key] for key in ("round_number", "decision", "score")}
                        for item in rounds[-3:]
                    ],
                    "previous_repair_tools": (
                        rounds[-1]["painter"].get("committed_tool_counts", {}) if rounds else {}
                    ),
                    "current_change_bounds": painter_policy.metrics()["changed_bounds"],
                    "refinement_budget": painter_policy.refinement_budget(png),
                    "batch_available": "draw_batch" in llm_request.tools_dict,
                    "background_reset_allowed": painter_policy.background_reset_allowed,
                    "background_operations_remaining": painter_policy.background_operations_remaining,
                    "last_tool_error": painter_policy.last_error,
                    "unresolved_tool_error": painter_policy.recovery_error,
                    "coordinate_recovery": (
                        "For a 0..999 plan, use one draw_batch with operations JSON object "
                        '{"coordinate_space":"normalized_1000","operations":[...]}. '
                        "Every position in that batch uses 0..999; sizes remain in pixels. "
                        "Otherwise use 0..199 pixel positions. Example: normalized 560 maps "
                        "to pixel 112, 260 to 52, 540 to 108. Choose the space explicitly."
                        if painter_policy.recovery_code == "coordinate_range"
                        else None
                    ),
                    "committed_primitives_this_turn": painter_policy.primitives,
                    "model_calls_remaining": max(0, request.max_llm_calls - requests - 1),
                    "provider_attempts_remaining": max(
                        0, request.max_llm_calls - provider_attempts - 1
                    ),
                    "seconds_remaining": max(0, int(remaining)),
                    "turn_calls_remaining": call_limit - turn_requests,
                    "turn_seconds_remaining": max(0, int(seconds_limit - elapsed)),
                    "primitives_remaining": painter_policy.primitive_limit
                    - painter_policy.primitives,
                    "tool_calls_remaining": painter_policy.tool_limit - painter_policy.attempts,
                    "finish_now": png != blank_png
                    and (
                        turn_requests >= call_limit - 1
                        or elapsed + estimated >= seconds_limit
                        or painter_policy.primitives >= painter_policy.primitive_limit - 5
                    ),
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
                painter_policy.start_request()
                prepare(llm_request, PAINTER_NAME, png, prior_history_chars=prior_chars)
                return result

            def before_critic(context):
                nonlocal stage, turn_requests, turn_started, turn_deadline
                ensure_active()
                if stage != "snapshot_saved":
                    raise WorkflowError("Critic must follow a completed Painter turn.")
                stage = "reviewing"
                turn_requests = 0
                turn_started = monotonic()
                turn_deadline = loop.time() + request.critic_turn_seconds + 60
                emit("turn_start", author=CRITIC_NAME)
                status("running", "in_progress")
                return critic_before(context)

            def after_critic(context):
                if cancelling():
                    return None
                return critic_after(context)

            def critic_request(context, llm_request):
                ensure_active()
                record_latency()
                if turn_requests >= request.max_critic_calls:
                    raise WorkflowLimitError("critic_call_limit")
                if monotonic() - turn_started >= request.critic_turn_seconds:
                    raise WorkflowLimitError("critic_turn_time_limit")
                prior_chars = history_text_chars(llm_request.contents)
                result = critic_model(context, llm_request)
                prepare(llm_request, CRITIC_NAME, snapshot, prior_history_chars=prior_chars)
                return result

            painter.before_agent_callback = before_painter
            painter.after_agent_callback = after_painter
            painter.before_model_callback = painter_request
            critic.before_agent_callback = before_critic
            critic.after_agent_callback = after_critic
            critic.before_model_callback = critic_request
            workflow = LoopAgent(
                name="painting_workflow", sub_agents=[painter, critic], max_iterations=MAX_ROUNDS
            )
            sessions = InMemorySessionService()
            session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)
            runner = Runner(agent=workflow, app_name=APP_NAME, session_service=sessions)
            async with asyncio.timeout_at(global_deadline) as watchdog:
                async with aclosing(
                    runner.run_async(
                        user_id=USER_ID,
                        session_id=session.id,
                        new_message=PainterRequest(request.subject, request.style).message(),
                        run_config=RunConfig(max_llm_calls=request.max_llm_calls),
                    )
                ) as events:
                    async for event in events:
                        ensure_active()
                        if event.error_code == "LlmCallsLimitExceededError":
                            raise WorkflowLimitError("model_call_limit")
                        if event.error_code or event.error_message:
                            code = getattr(event.error_code, "value", event.error_code)
                            last_model_error = {
                                "MALFORMED_FUNCTION_CALL": "model_malformed_function_call",
                                "MAX_TOKENS": "model_token_limit",
                            }.get(str(code), "model_response_error")
                            raise WorkflowError(last_model_error)
                        if (
                            event.author == PAINTER_NAME
                            and stage == "painting"
                            and event.content is not None
                            and any(
                                part.function_call or part.function_response
                                for part in event.content.parts or []
                            )
                        ):
                            painter_turn_history.append(event.content.model_copy(deep=True))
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
                                    payload = reply.response or {}
                                    if "status" not in payload and "error" in payload:
                                        painter_policy.observe_dispatch_error(payload["error"])
                                    journal.png_file("partial.png", canvas.png_bytes())
                                elif (
                                    event.author == CRITIC_NAME
                                    and reply.name == "submit_review"
                                    and (reply.response or {}).get("status") != "ok"
                                ):
                                    critic_errors += 1
                                    last_critic_error = str(
                                        (reply.response or {}).get("message", "Review rejected.")
                                    )[:400]
                                    status("running", "in_progress")
                            if part.text and not part.thought:
                                source = (
                                    "runtime_guard"
                                    if event.author == PAINTER_NAME
                                    and part.text.startswith("[Runtime handoff:")
                                    and painter_end_reason != "model_summary"
                                    else "model"
                                )
                                emit("message", author=event.author, text=part.text, source=source)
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
            ensure_active()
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
            journal.flush()
            verify_run(
                journal.path,
                manifest=safe_trace(summary_data("completed", reason), self.settings.api_key),
                pending_completion=True,
            )
            journal.finish(summary_data("completed", reason))
            return RunResult(journal.path, number, reason)
        except (
            TimeoutError,
            asyncio.CancelledError,
            WorkflowLimitError,
            LlmCallsLimitExceededError,
        ) as exc:
            if isinstance(exc, TimeoutError):
                reason = deadline_reason if watchdog and watchdog.expired() else "provider_timeout"
            elif isinstance(exc, asyncio.CancelledError):
                reason = getattr(journal, "cancellation_reason", "cancelled")
            elif isinstance(exc, WorkflowLimitError):
                reason = exc.reason
            else:
                reason = "model_call_limit"
            journal.png_file("partial.png", canvas.png_bytes())
            journal.finish(summary_data("interrupted", reason))
            raise
        except Exception as exc:
            if journal.terminal:
                raise
            if watchdog is not None and watchdog.expired():
                journal.png_file("partial.png", canvas.png_bytes())
                journal.finish(summary_data("interrupted", deadline_reason))
                raise TimeoutError(deadline_reason) from exc
            journal.png_file("partial.png", canvas.png_bytes())
            failure = last_provider_error
            reason = (
                failure["failure_kind"]
                if failure is not None and failure["failure_kind"] != "provider_unclassified"
                else last_model_error or type(exc).__name__
            )
            result_status = "interrupted" if reason == "provider_timeout" else "failed"
            journal.finish(summary_data(result_status, reason))
            raise
