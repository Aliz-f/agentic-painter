# Native Painter–Critic workflow

One shared engine powers the CLI and the local web application. Native ADK manages the ordered loop; callbacks bind actual images, enforce limits and persist visible execution evidence.

```mermaid
sequenceDiagram
  participant A as Native ADK LoopAgent
  participant P as Painter
  participant J as Run journal
  participant C as Critic
  loop Up to 30 rounds
    A->>P: Current PNG and bounded feedback
    P->>P: Generic drawing tools
    P->>J: Save immutable round PNG
    A->>C: Exact saved PNG and prior feedback
    C->>J: Validated review and image hash
    alt STOP
      C->>A: Native exit_loop
    else CONTINUE
      C->>A: Finish turn
    end
  end
```

## Implementation

RunRequest and RunResult are framework-independent domain contracts. The application paint use case accepts a PaintingEngine port. AdkPaintingEngine composes fresh agents, canvas, session, and journal for each run. app.main is the CLI composition root. The root LoopAgent orders the existing Painter and Critic, max_iterations=30, and a single Runner.run_async invocation executes the workflow. Callbacks manage turn identity, snapshot creation and fresh image/context injection. Event iteration records visible output and validates persisted reviews and native escalation; it does not dispatch agent turns.

Each Painter completion saves one numbered PNG, re-reads those exact bytes and binds them to CriticInput. The complete review is validated against the current round and image hash and recorded before observing native loop exit. Latest review and bounded feedback remain in ADK state; all full reviews are saved in round artifacts. No binary image data enters textual session state. The bounded feedback copy prioritizes suggestions, then issues and strengths, then rationale, with a 4000-character maximum; full reviews are retained (subject to configured-secret redaction in artifacts). Production Painter requests are rebuilt from the original task, current-turn native tool exchanges, fresh PNG, latest bounded feedback and progress. Production Critic requests are rebuilt from the exact current PNG, task and textual feedback; neither agent replays earlier-round tool history. Request-only matched-tool-pair compaction targets 6000 Painter / 4000 Critic text characters, retaining at least two/one most recent eligible exchanges respectively. These are soft history targets, not hard provider token bounds; pre-isolation, original and sent history sizes are recorded. Complete native session history and visible journal are not compacted.

The native cap is always 30, with no minimum and no score-based approval. The default run-wide model request/transport-attempt budget is 900 and the run timeout is 1800 seconds. Configurable limits protect against unbounded model work and are interruptions, not successful cap completion. Per-turn policy now bounds native execution. When a Painter reaches a limit with existing artwork, before_model_callback returns an explicitly runtime-authored final summary through native ADK, without another external model call. The regular after-agent callback saves the current PNG and the genuine Critic evaluates it. Forced handoff with an untouched white canvas instead interrupts as painter_no_artwork. A natural summary remains possible at any time. The Critic must produce a valid review; no runtime-generated approval or replacement review is permitted.

The example environment file selects 40/40/10 per-turn call caps, while the table shows fallback values used when no override is supplied. The remaining safeguards and native 30-round cap are unchanged.

| Guard | Fallback if unset | CLI override |
|---|---:|---|
| Whole run | 1800 s | --timeout |
| First Painter model requests | 12 | --painter-calls |
| Refinement Painter model requests | 8 | --refinement-calls |
| Critic model requests | 5 | --critic-calls |
| First Painter time target | 600 s | --painter-seconds |
| Refinement Painter time target | 540 s | --refinement-seconds |
| Critic time target | 540 s | --critic-seconds |
| Logical model request deadline | 510 s | --model-request-seconds |
| Additional transport attempts | 3 | --model-retries |
| Initial retry backoff | 2 s | --retry-backoff-seconds |
| Individual transport attempt timeout | 120 s | --model-attempt-seconds |
| Outer drawing tool attempts per turn | 80 | --painter-tools |
| First Painter committed primitives | 100 | --painter-primitives |
| Refinement committed primitives | 50 | --refinement-primitives |
| Refinement cumulative significant pixel change | 35% | --refinement-change |

The native before-model boundary uses recent request latency to avoid starting another expensive Painter request near the turn target or the run deadline; reserves room for genuine Critic evaluation when possible. After at least one request in the Painter turn, if existing artwork is present and the remaining hard turn deadline cannot accommodate even one full configured provider attempt (or a shorter logical request budget), a truthful native handoff occurs with reason painter_request_time_reserve. The remaining logical/turn/run budget may truncate or prevent later retries. A reschedulable asyncio watchdog on the single Runner invocation enforces the earliest of global deadline, active model-request deadline and per-turn target plus 60 seconds grace. If an in-flight call or native activity hangs, cancellation interrupts the entire run (agent-specific request/turn timeout); it cannot safely resume the canceled ADK invocation. Cleanup callbacks must not overwrite the timeout, falsely save an incomplete turn or fabricate review. The watchdog is cooperative, not a guarantee against a blocked process, provider-side continued execution, or disk failure.

Five consecutive tool errors, three repeated/unchanged request-boundary image hashes or two successive repetition-heavy responses (at least half repeated committed primitives) trigger a bounded handoff. Batch remains declared after one adapter-validation failure so a corrected retry cannot become an unavailable-tool dispatch error; the batch circuit breaker still removes it after two consecutive failures. Complete, unambiguous transport envelopes can be removed or normalized before strict validation. Syntax-level compatibility may restore a missing opening quote only for an allowlisted field name, or one missing outer operation-closing brace only at otherwise complete `tool`/`arguments` object boundaries. Strict JSON reparse, duplicate-key checks, schema validation and atomic canvas validation still follow. Unknown fields, missing array delimiters, incomplete single operations and other malformed JSON remain rejected. All attempted valid-tool invocations are checked inside the existing serialized adapter. Invalid/unknown model tool attempts remain subject to model-call and time bounds. Three consecutive revisits of previously reviewed image hashes with CONTINUE interrupt as stalled_refinement after saving the current review; STOP and the native 30-round cap retain their existing priority. These are abnormal interruption policies, not additional successful termination rules.

At most two initial full-canvas base operations may precede all local drawing in round 1. Subsequent fills and near-opaque full-size rectangle/gradient resets are rejected before mutation, including in an atomic batch. During refinements, a forked canvas previews normalized operations with the same renderer; reject the whole operation/batch if the cumulative fraction of pixels with any RGB channel changed by more than 20 from the start-of-round image exceeds the configured limit. This protects broad areas, not semantic quality, and can reject a legitimate major repair; set --refinement-change 1 to disable the pixel budget for an intentional experiment (restart protection remains). The initial canvas is not subject to this pixel cap. Painter guidance now prioritizes recognizable features, small ordered batches and one or two local repairs per refinement. Critic checks requested features and relationships against actual pixels, including reflections, object legibility and scale; does not reward effort or a runtime handoff. No forced minimum rounds or score gate.

Shared CLI/API run ownership enforces one active run per store and restart reconciliation; see [data model](DATA_MODEL.md).

## Execute locally

Configure the existing root .env with the reference model settings or a compatible alternate model; connect to the university network/VPN for Lehmus. From backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest
    uv run --locked python -m app.main --help
    uv run --locked python -m app.main --subject "A red circle on a blue background" --max-llm-calls 60

Medium and hard live tests (run individually, inspect outputs before proceeding):

    uv run --locked python -m app.main --subject "A mountain landscape at sunset with layered mountains, an orange sun, a reflective lake, pine trees and birds."
    uv run --locked python -m app.main --subject "A peaceful Japanese garden with cherry blossoms, a red arched wooden bridge, a turquoise koi pond, fish, lily pads, stones, bamboo and reflections."

No live provider requests in hosted CI. Run experiments sequentially and retain the exact subject and settings. The default limits are engineering starting points, not experimentally validated optimal budgets. Real execution can be slow; low budgets may interrupt rather than finish. Optional --style, --output-dir and --no-batch are available. No manual interaction during normal rounds.

## Artifacts

    data/runs/<uuid>/
      round_001.png
      review_001.json
      round_002.png
      review_002.json
      conversation.log
      events.jsonl
      summary.json
      partial.png (only on running/unsuccessful runs)

Round images and reviews are immutable; summary and partial image are replaced atomically. The conversation log contains visible user data, agent text, tool calls/results and reviews as readable JSON lines. Events add monotonic sequence, UTC timestamp, round, turn lifecycle, request image hash, available usage metadata and context compaction counts. Runtime handoffs are distinct events and messages marked source=runtime_guard; summary includes active round/stage, Painter progress and per-round request counts, elapsed time, end reason, tool attempts/errors, committed primitives, repeats and significant pixel change. No hidden reasoning, raw provider requests, headers or image base64. Configured-secret redaction is targeted, not a general secret scanner; do not put unrelated secrets in task data. A normal completed status has critic_approved or max_rounds. Errors fail, timeouts/cancellation/model limits interrupt and preserve available evidence. A hard process kill or disk failure can leave a running checkpoint; local persistence reconciles abandoned ownership and preserves committed evidence on restart.

## Model request reliability

```mermaid
flowchart TD
  R[Prepare one logical request] --> A[Attempt: up to 120 seconds]
  A --> Q{Provider response?}
  Q -->|Success| D[Return response to native ADK]
  Q -->|Transient error| B{Attempts and deadline remain?}
  B -->|Yes| W[Backoff 2 / 4 / 8 seconds]
  W --> A
  B -->|No| F[Record unsuccessful outcome]
  Q -->|Permanent error| F
```

The run-local transport client owns retries, disables SDK retry knobs, and never redispatches a previously committed tool. A fresh request allows one initial call plus three retries. Each attempt is capped at 120 seconds, the request at 510 seconds, and the complete run at 1800 seconds. A full four-timeout sequence consumes 494 seconds plus scheduling overhead. The minimum valid request budget is:

```text
(retries + 1) * attempt_seconds + backoff_seconds * (2^retries - 1) + 1
```

The configured turn and run budgets must each be at least the request budget. The earliest *remaining* enclosing deadline takes priority, and late requests may have fewer or shorter attempts. Timeouts, transient network/remote disconnects and HTTP 408/429/500/502/503/504 are eligible; authentication, invalid request, unsupported and unknown errors are not. A valid Retry-After can lengthen the delay within the remaining budget. Cancelled or streaming requests are not retried. The physical attempt cap and logical request cap are counted separately.

At an existing-artwork boundary the Painter reserves enough time for one full attempt, not the entire worst-case retry sequence, so the 510-second maximum does not force premature handoff. Other reserve and quality policies still apply. The Critic must return a real valid review; no generated runtime approval is allowed.

Each request, attempt, outcome and retry decision is recorded with its identity and safe timing/status information. The UI displays estimates; backend deadlines are authoritative. See [configuration](DEPLOYMENT.md#execution-settings), [transport evidence](DATA_MODEL.md#transport-evidence), [API diagnostics](API.md#execution-diagnostics) and [evaluation](EVALUATION.md).

## Verification

The native-loop tests use offline provider fixtures and cover immediate STOP, multi-round feedback, exact saved PNG binding, 30 CONTINUE rounds, invalid review recovery, limits, retries, cancellation and artifact integrity. A run is mechanically successful only when its saved image/review/terminal records agree. Real visual quality and provider latency require observation of actual model runs. Use [verification](BACKEND_VALIDATION.md) on preserved originals.
