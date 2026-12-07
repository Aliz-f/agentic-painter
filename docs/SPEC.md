# Agentic Painter — Project specification v1.0

Status: v1.0 baseline, effective upon approval and merge of Phase 01 architecture-freeze PR. Source of mandatory requirements: Assignment 3 instructions supplied by the course. Additional requirements: local UI, Figma design, Docker Compose, PR workflow, CI/CD, economical Codex use, durable project handoff, uv and Ruff.

## Purpose
Build an autonomous two-agent digital painting studio that demonstrates tool use, multimodal evaluation, and feedback-driven refinement. The CLI must independently satisfy the assignment. The local web interface is an extension of the same engine, not another orchestrator.

## Scope and priorities
- P0 (assignment): Python >=3.11; google-adk==2.14.1; litellm==1.109.1; both LlmAgents use Lehmus Gemma 4 31B (openai/jwwqblcgkizlhxjjbkcp), API base https://api.lehmus-ai.oulu.fi/v1; actual PNG input to both; 200x200 persistent RGB canvas; at least three drawing tools; exact Painter then Critic order per round; Critic-only normal early exit or 30 rounds; ADK-native orchestration; immutable numbered PNGs, full visible conversation and README with actual observations.
- P1 (local application): modular Python backend, CLI, FastAPI REST/SSE, SQLite metadata, local files, React/TypeScript/Vite, Figma-designed UI, Docker Compose with two containers, run history, round selection, live progress, feedback and tool events, export.
- P2 (after P0/P1): quality chart (subjective scores), image comparison, metrics, optional GIF. No production hosting, Nginx, auth service, Redis, broker, Kubernetes or cloud deployment.

## Reproducibility
Backend uses Python 3.11 as the baseline, uv with committed `backend/pyproject.toml` and `backend/uv.lock`, and Ruff for lint/format. Export and commit `backend/requirements.txt` from the lock with exact course pins for pip compatibility. Installation, lock creation and validation happen in Phase 02; no unverified lockfile is included in planning.

## Default subject
Create a stylized winter landscape featuring green northern lights across a dark blue night sky, a moon, snow-covered mountains, pine trees and a partially frozen lake reflecting the aurora. Use harmonious colors, layered geometric shapes and a balanced composition.
User can supply another subject at run start. No pre-drawn artwork, subject-specific drawing functions or hardcoded refinement sequence.

## System behavior
```mermaid
flowchart TD
  U[Subject via CLI or web] --> R[Initialize isolated run and blank canvas]
  R --> P[Painter: inspect current PNG and feedback]
  P --> T[Generic drawing tools]
  T --> S[Save round PNG]
  S --> C[Critic: inspect actual PNG]
  C --> D{Critic requests stop?}
  D -- Yes --> F[Finalize outputs]
  D -- No --> L{30 rounds reached?}
  L -- Yes --> F
  L -- No --> P
```

## Acceptance and constraints
P0 complete only after real model execution on campus/VPN, evidence of both multimodal requests, actionable feedback applied in later rounds, valid saved images, final stop reason and full conversation. A failed/interrupted run is not successful completion. Do not fabricate model responses or images. CI mocks are evidence of software behavior, not model quality. Do not include secrets in code, prompts, logs, images, CI or exported bundles. External inference still needs network access even though the app is local.

See [requirements](REQUIREMENTS.md), [architecture](ARCHITECTURE.md), [agents](AGENTS.md), [API](API.md), [data](DATA_MODEL.md), [testing](TESTING.md), [roadmap](ROADMAP.md), [development workflow](DEVELOPMENT.md).

Resume work using [project state](PROJECT_STATE.md) and [decision records](decisions/README.md). Update these alongside the roadmap and changelog at phase boundaries.

## Owner-approved interruption extension (Phase 12.4.8)

The local web interface may explicitly interrupt its own active painting task on user confirmation. This is an exceptional, non-successful termination (`interrupted`, `cancelled_by_user`), not manual normal completion or approval. P0 Critic-only successful early exit and immutable 30-round cap remain unchanged. No pause/resume, delete, manual painting or direct provider cancellation guarantees.

## Owner-approved reliability extension (Phase 13.1)

Execution settings are validated once per run (CLI) or backend startup (web), with explicit CLI options overriding the exported environment, then root .env, then defaults. Invalid execution configuration rejects starts without affecting historical reads. Compose forwards the same settings only to the backend. The fixed 30-round cap, course model and versions, actual-image binding, native ADK loop and genuine Critic termination remain unchanged.

Default logical model request budget is 510 seconds, inclusive of attempts and backoff, with a fresh 120-second individual attempt limit. Initial Painter, refinement Painter, Critic and full-run limits are 600, 540, 540 and 1800 seconds respectively; existing bounded handoff and 60-second hard turn grace remain. At most three additional nonstreaming transport attempts (four total) may be made before ADK receives a response, within the earliest effective deadline and global attempt budget. Retry only connection/timeout failures or HTTP 408/429/500/502/503/504; honor Retry-After within the remaining budget. Never retry cancellation, authentication, rejected requests, unknown errors or a fully expired logical deadline. Never replay dispatched tools or agent turns. SDK retry settings are disabled at this boundary. Remote execution or billing cancellation cannot be guaranteed.

Record logical request identity, actual app-side attempts, elapsed time, retry decisions, safe error category, actionable hint and terminal context in durable evidence; no raw provider errors, headers, credentials or private response bodies. Web activity displays estimated elapsed/remaining time and attempt/backoff state; historical records lacking attempt data remain readable without invented measurements. Offline tests must exercise the native workflow, preservation of committed evidence, persistent and transient failures, cancellation, configuration validation, replay and browser presentation. Final-current-source live acceptance remains separate.

The fully resolved CLI/web configuration must provide at least `(MAX_MODEL_RETRIES + 1) * MODEL_ATTEMPT_SECONDS + MODEL_RETRY_BACKOFF_SECONDS * (2**MAX_MODEL_RETRIES - 1) + 1` seconds per logical request and each configured turn/run budget must be at least that logical deadline. The default 510 seconds accommodates four 120-second attempts plus 2/4/8-second backoff, with 16 seconds of additional slack. Later requests may be clipped by remaining enclosing deadlines or the attempt-count cap; Retry-After can also exhaust the budget. A full retry sequence is not an entitlement to extend a turn, run, or cancellation. The explicit text inference probe uses the same transport client and validated request settings.

A full logical request budget covers the maximum retry sequence, not the minimum time required to start a request. At an existing-artwork boundary the Painter may continue when one complete attempt fits the remaining hard turn deadline; retries are clipped by the actual remaining deadline. When even that attempt cannot fit, use the existing truthful native handoff and genuine Critic review. The previous full-request reserve was overly conservative for the 510-second request and 600/540-second turn targets. Preserve the existing other handoff, global reserve and cancellation policies.
