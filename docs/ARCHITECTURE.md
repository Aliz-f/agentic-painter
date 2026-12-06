# Architecture v1.0 — frozen

## Decisions
Client–server monorepo; lightweight Clean Architecture and modular monolith backend; Generator–Critic via ADK LoopAgent; component-based frontend; REST and SSE; SQLite plus local file storage; two local Compose services. No Nginx, production deployment, external broker or microservices.

```mermaid
flowchart TD
  B[Browser localhost:5173] --> V
  subgraph Local Docker Compose
    V[React + TypeScript + Vite]
    V -->|REST and SSE via Vite proxy| A[FastAPI + Uvicorn]
    A --> M[Application run service]
    M --> E[ADK adapter: Runner + LoopAgent]
    E --> P[Painter LlmAgent]
    E --> C[Critic LlmAgent]
    P --> D[Pillow drawing tools]
    D --> X[Isolated canvas]
    X -->|PNG parts| P
    X -->|PNG parts| C
    E --> O[Event and snapshot adapters]
    O --> S[(SQLite + PNGs + logs in bind mount)]
  end
  P --> L[LiteLLM]
  C --> L
  L --> G[Lehmus AI Gemma 4 via campus or VPN]
  CLI[CLI entry point] --> M
```

## Dependency rules
Domain defines run/round/feedback/events and invariants; application defines use cases and ports; infrastructure implements ADK, Pillow, SQLite/files and events; presentation holds CLI and API. Domain/application do not import FastAPI, ADK or concrete storage. A composition root wires implementations. Keep interfaces small; no speculative abstraction.

```mermaid
flowchart LR
  P[Presentation] --> A[Application]
  A --> D[Domain]
  I[Infrastructure] --> A
  I --> D
  R[Composition root] --> I
  R --> P
```

## Proposed layout
- backend/app/domain, application, infrastructure/{agents,canvas,persistence,events}, presentation/{api,cli}, config.py, main.py
- backend/prompts, backend/tests, backend/pyproject.toml, backend/uv.lock, backend/.python-version, backend/requirements.txt, backend/Dockerfile
- frontend/src/{components,features,pages,hooks,services,types}, frontend/Dockerfile
- docs/, scripts/, .github/workflows/, examples/ (sanitized evidence), data/ (ignored local state), compose.yaml, .env.example, README.md, AGENTS.md, CHANGELOG.md; docs/PROJECT_STATE.md and docs/decisions/ hold handoff state and ADRs.

## Python tooling and dependency architecture
Use Python 3.11 baseline, uv-managed project environment in backend/, exact course runtime pins, dev dependency group for Ruff and pytest, centralized Ruff settings in pyproject.toml. uv.lock is committed; requirements.txt is a generated runtime-only, pip-compatible export (no editable local project). Use locked sync in local development and CI; backend image consumes the same lock with runtime-only dependencies. Pin the uv tool version consistently across CI and Docker once validated. Node dependencies remain separate under frontend/ with npm lockfile. See [ADR-008](decisions/ADR-008-python-tooling.md).

```mermaid
flowchart LR
  P[pyproject.toml] --> U[uv lock]
  U --> L[uv.lock]
  L --> S[uv sync locked]
  L --> E[requirements.txt export]
  S --> R[Ruff and pytest]
  L --> D[Backend container runtime sync]
  E --> A[Pip compatible submission]
```

## Canvas implementation
The run-local [canvas engine](CANVAS.md) is a concrete Pillow infrastructure component. CanvasTools exposes fourteen generic, typed bound primitives plus a bounded atomic batch, validates through Canvas and reports recoverable argument errors. Validation, geometry, effects and rendering are separate modules. Optional 4x anti-aliased RGBA overlays composite onto the same RGB image; no new rendering dependency. The same 200x200 RGB image persists across a run; PNG bytes are immutable snapshots. No ADK imports in the canvas module. Phase 05 [Painter factory](PAINTER.md) wraps the 14 primitives and scalar JSON batch in ADK FunctionTools; Phase 04 [vision adapter](VISION.md) converts exact canvas PNG bytes to inline image parts via a run-local before-model callback. The Painter's run-local drawing adapter serializes native mutations; the single-turn demo adds transient latency-aware budget context, conservative request-only compaction, repeated-operation audit, model/tool measurements and optional checkpoint PNGs without altering ADK orchestration. The single-turn demo is a diagnostic only, not a competing orchestrator; the same factory is reused by the native multi-agent workflow. Phase 06 [Critic factory](CRITIC.md) binds an immutable per-turn round input, injects its exact PNG before each request and exposes only submit_review. The tool stores validated feedback and image hash in session state, then requests native ADK loop escalation only for STOP. A single-agent diagnostic tests the contract; Phase 07 connects the two agents through the native workflow. Production Critic receives one exact current PNG plus prior textual feedback; optional previous-image comparison remains diagnostic only.

## Runtime
A run factory constructs fresh agents, canvas, session and run-specific callbacks/tools. Start a single Runner invocation; consume events for logging only. ADK controls all turns. Painter completion snapshot is saved before Critic evaluation; Critic reads that exact snapshot. Prefer current image plus latest feedback rather than accumulating stale images in model context; retain full transcript outside model context. Phase 04 uses a native before-model callback and tests the pinned LiteLlm conversion offline; the owner reported a successful local vision probe on 2026-12-05 (see [validation record](VISION.md#validation-record)). The full workflow must verify the exact saved snapshot/agent binding.

Single Uvicorn worker, one active run, in-process task owned by run service (not SSE connection). Persist event before publishing; replay using event ID. Browser disconnect never stops run. Restart marks unfinished runs interrupted; no automatic continuation. Unexpected errors stop with failed status; no fabricated feedback.

## Local deployment
Frontend Vite binds 0.0.0.0 inside container, publish 127.0.0.1:5173 only; proxy /api to http://backend:8000. Backend Uvicorn binds internal 0.0.0.0:8000; no host port necessary. Backend receives MODEL_ID, API_BASE and LEHMUS_API_KEY from ignored .env or exported variables; never expose the key to frontend. `.env.example` provides the non-secret required model and endpoint and leaves only the key blank. Bind mount ./data to backend data directory. Compose health check and frontend startup dependency; no production reverse proxy. CLI can run locally or through compose run backend with explicit CLI command. Phase 08 provides a per-store process-level exclusive lock shared by CLI and the web service; do not bypass it or use different output roots with the same database layout. Verify VPN/DNS from backend container.

## Freeze policy
Review this baseline and requirements in PR. Phase 00 merge establishes the draft; Phase 01 review and explicit freeze PR merge constitute architecture v1.0 approval. Subsequent meaningful changes require a small ADR and PR. Exact third-party versions beyond course pins, uv lock resolution, callbacks, provider timeouts and Figma layout remain implementation validation decisions. The freeze is a design baseline, not proof of working dependencies or provider compatibility. See [ADR index](decisions/README.md).

Phase 07 implementation uses the existing factories, a framework-independent application engine port and CLI composition root, and a local file journal for assignment evidence. See [workflow](WORKFLOW.md). Phase 08 adds SQLite persistence; Phase 09 adds the local REST/SSE API; real multi-round execution and verified historical original-PNG evidence have been observed. Final-current-source and recorded assignment configuration validation remain pending for delivery. See [project state](PROJECT_STATE.md).

## Phase 08 integration boundary

Phase 08 moved run ownership above the ADK adapter. The application service must allocate an explicit run ID and persist `queued` before background execution, so a later API can return HTTP 202 immediately. Inject small run, round, event and artifact ports into the workflow; do not make an API parse an infrastructure-created output path or wait for `PaintingEngine.run()` to finish. Keep the existing single native Runner invocation inside the engine.

Filesystem and SQLite writes cannot share one atomic transaction. Phase 08 therefore writes a temporary artifact, fsyncs and atomically renames it, commits metadata/event references, and reconciles orphan or missing files at startup. DB events become canonical; conversation and JSONL files are projections/exports. Enforce one active run with a process-level lock shared by CLI and web paths. Add FastAPI or SQLite packages as direct dependencies only when application code imports them; do not rely on ADK transitive dependencies.

```mermaid
flowchart LR
  C[CLI or API] --> S[Application run service]
  S --> R[Run repository port]
  S --> E[Event and artifact ports]
  S --> A[ADK painting engine]
  A --> E
  R --> D[(SQLite)]
  E --> F[Local files and durable events]
```

Phase 08 implements the above boundary: `RunService.reserve()` holds exclusive ownership, creates a queued application UUID, and yields a one-shot `PreparedRun` with `execute()`. CLI composes the service with `SQLiteRunStore` and the existing engine; its compatibility `run()` method delegates to the same service. Phase 09 RunTaskOwner retains the reservation context in an independent asyncio task until execution terminates, not in an HTTP request or SSE subscriber. The injected journal exposes file, event, checkpoint and terminal operations; SQLite is never imported by application/domain. Snapshot/review files are durable before the corresponding metadata and event transaction. The canonical event and final manifest transition commit together; projections are rebuilt on startup under the lock. See [data model](DATA_MODEL.md). No change to frozen architecture or dependency pins.

## Phase 09 integration

The FastAPI composition root `app.presentation.api.main` configures one store and application task owner in lifespan. Startup reconciles under the shared process lock; if CLI holds it, allow initialized history reads without interruption. POST awaits durable queued allocation, not inference. Shutdown cancels and joins the owned task. Owner-approved explicit user cancellation targets only the matching active task held by the local API owner; the cancellation reason travels through the existing journal lifecycle, with reservation fallback before engine execution. The exclusive lock is released only after cleanup. CLI-owned runs cannot be cancelled by this API. CLI, API and tests use the same domain request limits and native ADK engine. Storage calls are short; synchronous read endpoints use the framework thread pool, and SSE reads its bounded windows via asyncio.to_thread. Metrics and export read metadata and events from a single SQLite snapshot. SQLite status and high-water are read atomically, followed by ordered durable cursor pages; the live loop uses the same durable source rather than a transient event queue. This is a concrete implementation choice within ADR-004, not client-side polling. Local browser requests are guarded by trusted Host and loopback Origin/fetch-metadata checks, compatible with the planned same-origin Vite proxy. This is not authentication; localhost-only exposure remains mandatory. No broker, additional service, schema change or frontend. FastAPI, Pydantic and Uvicorn are now explicit runtime dependencies and HTTPX a test dependency, using the previously resolved versions. See [API](API.md).

Phase 13 implements the existing deployment architecture. Vite serves built UI via preview in the frontend container; same-origin proxy and local-only publishing unchanged. Backend image preserves repository-relative app, prompts, lock and data paths. See [deployment guide](DEPLOYMENT.md).
