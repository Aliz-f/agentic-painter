# Phase 07 — Native Painter–Critic workflow

Scope: FR-01–11, T02–06 and T12, run-local parts of NFR-01/02/05/06/07. Phase 07 branch implementation; merge and real model validation are pending. No new dependencies or changes to frozen architecture. SQLite, restart recovery, REST/SSE and UI remain later phases.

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

Each Painter completion saves one numbered PNG, re-reads those exact bytes and binds them to CriticInput. The complete review is validated against the current round and image hash and recorded before observing native loop exit. Latest review and bounded feedback remain in ADK state; all full reviews are saved in round artifacts. No binary image data enters textual session state. The bounded feedback copy prioritizes suggestions, then issues and strengths, then rationale, with a 4000-character maximum; full reviews are retained (subject to configured-secret redaction in artifacts). The existing request-only matched-tool-pair compaction is reused as a soft limit, not a hard context bound. Complete native session history and visible journal are not compacted.

The native cap is always 30, with no minimum and no score-based approval. Default run-wide model request budget is 900 and timeout is 3600 seconds; configurable limits protect against unbounded model work and are interruptions, not successful cap completion. Painter receives advisory finishing context after 29 prepared requests in its current turn if the canvas has artwork; this does not impose a new termination rule. Unchanged successful turns can be reviewed; an unchanged image is not evidence of improvement. Model quality, runtime and context size remain live-validation questions. One active web run enforcement and restart reconciliation belong to Phase 08.

## Execute locally

Configure the existing root .env with course model settings and connect to university network/VPN. From backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest
    uv run --locked python -m app.main --help
    uv run --locked python -m app.main --subject "A red circle on a blue background" --max-llm-calls 60 --timeout 600

Medium and hard live tests (run individually, inspect outputs before proceeding):

    uv run --locked python -m app.main --subject "A mountain landscape at sunset with layered mountains, an orange sun, a reflective lake, pine trees and birds."
    uv run --locked python -m app.main --subject "A peaceful Japanese garden with cherry blossoms, a red arched wooden bridge, a turquoise koi pond, fish, lily pads, stones, bamboo and reflections."

No live provider requests in hosted CI. These examples are instructions, not observed results. Real execution can be slow; low budgets may interrupt rather than finish. Optional --style, --output-dir and --no-batch are available. No manual interaction during normal rounds.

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

Round images and reviews are immutable; summary and partial image are replaced atomically. The conversation log contains visible user data, agent text, tool calls/results and reviews as readable JSON lines. Events add monotonic sequence, UTC timestamp, round, turn lifecycle, request image hash, available usage metadata and context compaction counts. No hidden reasoning, raw provider requests, headers or image base64. Configured-secret redaction is targeted, not a general secret scanner; do not put unrelated secrets in task data. A normal completed status has critic_approved or max_rounds. Errors fail, timeouts/cancellation/model limits interrupt and preserve available evidence. A hard process kill or disk failure can leave running status; automatic recovery and transactional persistence are Phase 08.

## Acceptance

The deterministic test suite mocks only external LiteLLM completion and exercises actual native ADK. Verify immediate approval, two-round feedback, exact saved PNG identity, fresh Painter vision, 30 CONTINUE rounds, invalid review retry, explicit failure, budgets and timeout, run isolation and secret redaction. Initial CI passed documentation and lint but failed one journal formatting check. After correction, [code CI run 47569339686](https://github.com/Aliz-f/agentic-painter/actions/runs/47569339686) passed all jobs, including 300 tests on both uv 0.10.0 and 0.13.13 (14 new cases, 52 formatted Python files, 11 LoopAgent deprecation warnings per job). No warning suppression, pin changes or test weakening. Current-head CI must remain green before merge. Inspect first/middle/final images, feedback application, hashes, ordering, tool failures, actual latency, available token usage, preserved transcript and final reason. Record real results in this document and project state before owner-approved merge. No claim of live refinement yet.
