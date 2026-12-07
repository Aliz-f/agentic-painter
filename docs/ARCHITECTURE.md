# Architecture

Agentic Painter is a local modular monolith with an optional browser frontend. Its core is a Python application that runs one native Google ADK Painter–Critic loop, with a persistent pixel canvas and local evidence storage. CLI and web use the same domain and application contracts.

```mermaid
flowchart TD
  CLI[CLI] --> S[Application run service]
  UI[React browser] --> V[Vite same-origin proxy]
  V --> API[FastAPI REST/SSE]
  API --> S
  S --> D[RunRequest and RunResult]
  S --> E[ADK painting engine]
  E --> P[Painter LlmAgent]
  E --> C[Critic LlmAgent]
  P --> T[Validated canvas tools]
  T --> X[Run-local 200 x 200 RGB canvas]
  X --> C
  C -->|Validated feedback| P
  P --> M[LiteLLM model adapter]
  C --> M
  M --> L[Configured provider]
  S --> DB[(SQLite)]
  E --> J[Durable journal]
  J --> DB
  J --> F[Original PNGs, reviews and logs]
  DB --> API
  F --> API
```

## Design boundaries

| Layer | Responsibility |
|---|---|
| Presentation | CLI argument parsing, FastAPI local request/response, SSE |
| Application | Run service, owner reservation, task cancellation, metrics |
| Domain | Immutable subject/limit/result contracts, fixed 30-round cap |
| Infrastructure — agents | Native ADK factories, workflow, vision, tool adaptation, retry and evidence |
| Infrastructure — canvas | Strict Pillow raster primitives and atomic operations |
| Infrastructure — persistence | Canonical SQLite state/events, original file artifacts and export |
| Frontend | Real API-backed run workspace and history, no provider connection |

Dependencies flow through small application ports; the domain does not depend on ADK, Pillow, SQLite or FastAPI. The application assembles concrete adapters at the CLI or web composition root. Keep architecture simple: one backend, not a network of agent microservices.

## Agent execution

The Generator–Critic pattern separates construction and evaluation. The Painter receives the original subject, latest feedback and the actual current PNG; it calls drawing tools. On turn completion the engine saves one immutable numbered image and binds the exact saved bytes to the Critic. The Critic submits a validated review and either stops through native ADK escalation or permits another round. The root `LoopAgent` owns the turn order and iteration limit; there is one Runner invocation. Python event iteration observes and records the workflow, never manually schedules agent turns.

The same canvas persists across rounds. Fresh run-local instances avoid cross-run state leakage. Feedback stored in the ADK session is bounded for subsequent requests, while full reviews and visible conversation remain durable. The production Critic receives a single current PNG, not earlier images; the Painter receives current-turn tool history and current visual context.

[Workflow](WORKFLOW.md) · [Agent design](AGENTS.md) · [Vision](VISION.md) · [Canvas](CANVAS.md)

## Reliability and persistence

A transport wrapper retries transient failures before the framework sees a response. Each attempt has a separate timeout and shares bounded logical, turn and run deadlines. It does not replay tool side effects or whole turns. Existing Painter artwork may be handed off truthfully to the Critic when a bounded policy requires it; an absent or invalid Critic review never becomes approval.

The application reserves one active run per local store with a POSIX advisory lock and a database constraint. The API owns its asynchronous task independently of SSE. SQLite is the canonical ordered event and metadata source. Original artifacts use atomic publication; canonical JSONL/conversation/summary projections can be reconstructed after a crash. Reconcile under the same lock, preserve committed evidence, mark abandoned runs interrupted and flag corruption. Do not resume a lost native agent session.

[Data model](DATA_MODEL.md) · [API](API.md) · [Deployment](DEPLOYMENT.md)

## Local deployment

```mermaid
flowchart LR
  B[Browser on localhost] -->|127.0.0.1:5173| F[Vite frontend container]
  F -->|internal backend:8000| A[FastAPI container]
  A -->|bind mount /app/data| D[(Host data directory)]
  A -->|HTTPS via host network/VPN| P[Model provider]
```

Docker Compose runs exactly two services. The frontend serves built assets with Vite preview and proxies REST/SSE. The backend uses one Uvicorn worker, a locked Python environment and local data bind mount. Only the frontend loopback port is published. Secrets belong to the backend environment, never the frontend bundle. Native development uses the same architecture without Docker. The app has no user authentication or public-hosting hardening; keep it local.

## Decisions and constraints

See [architecture decision records](decisions/README.md). Preserve native ADK orchestration, real PNG input, fixed canvas and round cap, distinct roles, explicit terminal states, local storage and reproducible dependency pins. Do not interpret internal evidence validation as proof of provider authenticity or artistic quality. Real output depends on the configured model and network.
