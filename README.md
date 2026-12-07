# Agentic Painter

**An autonomous, multimodal painting studio powered by Google ADK.**

Give the system a subject. A **Painter** creates a drawing with pixel tools, a **Critic** evaluates the actual image, and the two agents refine the same canvas over successive rounds. One native ADK loop controls their collaboration: every complete round consists of the Painter drawing or refining, followed by the Critic reviewing the saved image. Normal execution ends only on a validated Critic STOP or after 30 completed rounds.

| Capability | Description |
|---|---|
| Autonomous collaboration | Painter and Critic, with a maximum of 30 rounds |
| Real artwork | 200 × 200 RGB PNGs, 14 drawing primitives and an atomic batch tool |
| Interfaces | Standalone Python CLI, local browser studio and REST/SSE API |
| Observability | Live activity, model attempts, structured reviews and original round images |
| Reproducibility | Local run history, full visible conversation logs, verified exports and locked dependencies |

[Google ADK](https://google.github.io/adk-docs/) · Python · LiteLLM · Pillow · FastAPI · SQLite · React · TypeScript · Docker Compose

> **Recommended: Docker Compose.** The browser studio is the easiest way to inspect painting progress, compare saved rounds, and revisit earlier runs in your local history. The standalone CLI runs the same workflow without a graphical interface.

## Contents

| Getting started | System design | Reference |
|---|---|---|
| [Requirements and configuration](#requirements-and-configuration) | [Example artwork and observations](#example-artwork-and-observations) | [Configuration and timeouts](#configuration-and-timeouts) |
| [Docker Compose (recommended)](#run-with-docker-compose) | [Architecture](#architecture) | [Model and agent diagnostics](#model-and-agent-diagnostics) |
| [Standalone CLI](#run-the-cli) | [Architecture decisions](#architecture-decisions) | [Artifacts and verification](#artifacts-and-verification) |
| [Native web application](#run-the-web-application-without-docker) | [How agents stop](#how-agents-stop) | [Development and testing](#development-and-testing) |
| | | [Repository guide](#repository-guide) |

## Requirements and configuration

Choose an execution method first. Docker requires Docker Engine and Compose v2 on the host; the images provide the Python and Node environments. Native CLI requires Python, and native browser execution additionally requires Node.js.

| Component | Requirement |
|---|---|
| Python | 3.11 or newer; 3.11 is the tested baseline |
| Google ADK | Exactly `2.14.1` |
| LiteLLM | Exactly `1.109.1` |
| Image engine | Pillow, locked to 13.0.0 |
| Native development | uv ≥0.10.0, <1.0; pip is also supported for runtime installation |
| Web frontend | Node.js ≥22.12.0 and npm (not needed for CLI-only use) |
| Container deployment | Docker Engine and Compose v2 |
| Provider | A valid Lehmus credential and campus network/VPN access for the default endpoint |

### Setup

Clone the repository and create an ignored configuration file:

```bash
git clone https://github.com/Aliz-f/agentic-painter.git
cd agentic-painter
test -f .env || cp .env.example .env
```

### Model configuration

Edit `.env` locally. The reference configuration uses **Gemma 4 31B** on Lehmus for both agents (model ID `jwwqblcgkizlhxjjbkcp`):

```dotenv
MODEL_ID=openai/jwwqblcgkizlhxjjbkcp
API_BASE=https://api.lehmus-ai.oulu.fi/v1
LEHMUS_API_KEY=
```

Set `LEHMUS_API_KEY` to your valid credential. Connect to the university network or VPN. The `openai/` prefix selects LiteLLM's OpenAI-compatible chat-completions adapter, not a different model. Both agents use the same configured model and endpoint through ADK's `LiteLlm` integration. Keep this reference model and endpoint for reference-configuration verification. Other compatible vision-and-tool-capable models can be configured for independent experiments, but are not equivalent to the reference configuration. Never commit or publish credentials.

Configuration precedence: explicit CLI flags for execution limits > exported environment > root `.env` > built-in execution defaults. The provider key is required only for inference; the web application can read existing history without it. Connect to the university network or VPN when using the default Lehmus endpoint.

## Run with Docker Compose

**Recommended execution method.** Docker starts both the backend and browser studio with a single command and a persistent local data mount. Use it to view live progress, compare rounds side by side, read the Critic's feedback and browse earlier runs recorded in the same store.

First complete [configuration](#requirements-and-configuration), then from the repository root:

```bash
sh scripts/start.sh
docker compose ps
```

Open **http://127.0.0.1:5173**. The startup script creates the configured data directory, resolves host UID/GID and waits for both services' health checks. Only the frontend is published to localhost.

1. Enter a drawing subject, for example the [illustrative robot portrait](#example-artwork-and-observations), and start generation.
2. Follow the Painter and Critic activity; inspect each saved round and review as it appears.
3. Open **History** to revisit runs previously recorded in the same local store. Select two saved rounds of a run to compare them, or export the original PNGs and a terminal evidence ZIP.

Docker does not populate history with static example images or import file-only example folders. History shows the runs actually recorded in the mounted SQLite store.

### Common operations

| Action | Command |
|---|---|
| Check application health | `curl -fsS http://127.0.0.1:5173/api/health` |
| Follow backend logs | `docker compose logs -f backend` |
| Stop services | `docker compose down` |

Use the commands individually as needed.

Stopping containers preserves the host `data/` directory (or your configured `PAINTER_DATA_DIR`). Stop any active run before applying settings and run `sh scripts/start.sh` again to rebuild/recreate the services. A restart alone does not reload environment changes. Health checks verify local readiness, not remote model access.

### CLI inside Docker

Run the complete painting CLI in the same container environment, with no other active run:

```bash
docker compose run --rm --no-deps backend python -m app.main --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background."
```

This starts real inference. The same store lock prevents simultaneous CLI/web painting in the same store. See [deployment and troubleshooting](docs/DEPLOYMENT.md) for bind mounts, permissions and native-network fallback.

## Run the CLI

Use the standalone CLI when you want a terminal-only run. It does not require Docker, Node.js or a running web server. Use a Linux/POSIX local filesystem for the shared store lock. For visual comparison and history, prefer [Docker Compose](#run-with-docker-compose).

### Option A — uv (recommended for native execution)

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run from the repository root:

```bash
uv python install 3.11
cd backend
uv sync --locked
uv run --locked python -m app.main --help
uv run --locked python -m app.main --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background."
```

### Option B — Python virtual environment and pip

```bash
cd backend
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c "import google.adk; print(google.adk.__version__)"
python -m app.main --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background."
```

The expected ADK version is 2.14.1. The committed [runtime requirements](backend/requirements.txt) include the exact ADK and LiteLLM pins and their resolved runtime dependencies. Use `uv.lock` for reproducible development. Do not mix the pip and uv environments unintentionally.

### Subjects and optional settings

```bash
uv run --locked python -m app.main
uv run --locked python -m app.main --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background." --style "Flat geometric illustration"
uv run --locked python -m app.main --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background." --no-batch
```

Without `--subject`, the CLI draws:

> A stylized winter landscape with green northern lights across a dark blue night sky, a moon, snow-covered mountains, pine trees and a partially frozen lake reflecting the aurora.

The CLI prints the terminal reason and artifact directory. It returns nonzero for unsuccessful runs. See [how agents stop](#how-agents-stop) and the [complete CLI options](backend/README.md#cli-reference).

## Run the web application without Docker

This is the alternative to Docker for developers who already have Python/uv and Node.js installed. Complete the same root `.env` setup first.

Terminal 1, from `backend/`:

```bash
uv sync --locked
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Terminal 2, from `frontend/`:

```bash
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. To serve a built frontend locally instead, run `npm run build` then `npm run preview` (port 4173 in native mode). Keep the backend running. Interactive API documentation is at http://127.0.0.1:8000/docs. This is a local service without user authentication, not an Internet-facing deployment.

Example API calls (the POST starts real inference):

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -X POST http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"subject":"A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background."}'
curl -fsS http://127.0.0.1:8000/api/v1/runs
curl -N http://127.0.0.1:8000/api/v1/runs/RUN_ID/events
```

Replace `RUN_ID` with the returned run identifier. See the [API reference](docs/API.md) and [frontend guide](frontend/README.md) for all operations.

## Example artwork and observations

The following subject illustrates how to use the application and interpret its output. It is an **example prompt and possible workflow**, not a report of a particular completed experiment.

> A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background.

You can enter this subject in the Docker browser studio or run it from the standalone CLI. Each run starts with a new white 200 × 200 RGB canvas.

For more subjects, see the [12 example painting prompts](examples/prompts.md), organized into four easy, four medium and four hard prompts. Use them as inputs for your own runs; they do not represent generated results.

| Step | Illustrative behavior | Artifact produced on successful step completion |
|---|---|---|
| Painter, round 1 | Draw the robot's silhouette, face, eyes and antenna using generic drawing tools | `round_001.png` |
| Critic, round 1 | Inspect the actual PNG; identify strengths and possible issues, such as a weak smile; decide STOP or CONTINUE | `review_001.json` |
| Painter, round 2 (if CONTINUE) | Read the feedback and current canvas; make a targeted repair, for example thickening the smile while preserving the eyes | `round_002.png` |
| Critic, round 2 | Inspect the new image, assess the repair and decide whether more refinement is needed | `review_002.json` |

```mermaid
flowchart LR
  A["Subject prompt"] --> P["Painter creates artwork"]
  P --> F["Save round_001.png"]
  F --> C["Critic reviews actual image"]
  C --> R["Save review_001.json"]
  R --> D{"Decision"}
  D -->|CONTINUE| N["Next Painter turn<br/>Use feedback and existing canvas"]
  N --> F2["Save round_002.png"]
  F2 --> C2["Critic evaluates refinement"]
  D -->|STOP| S["Complete"]
```

The second round is conditional; the Critic may approve the first image or request many additional refinements. Tool choices, the number of rounds, feedback, scores and execution time are determined by the actual model responses, not hardcoded in the example.

### Where your run is saved

The default directory is `data/runs/RUN_ID/` on the host (inside Docker: `/app/data/runs/RUN_ID/`). Every successfully finished Painter turn saves its numbered PNG, and every valid Critic review saves a matching JSON file. The full visible conversation, ordered event history and summary are also recorded. Use the actual run ID printed by the CLI or shown in the studio. If a custom data directory is configured, use that location instead.

See [artifact layout and verification](#artifacts-and-verification) for filenames, meaning and validation commands. Docker is the recommended way to inspect and compare your own recorded runs in the browser.

### What to observe in your own results

- **Visual completeness:** does the image contain the requested subject, recognizable shapes and appropriate colors?
- **Actionable feedback:** does the Critic identify specific visual issues and suggest feasible changes?
- **Iterative improvement:** compare consecutive PNGs and check whether the Painter applied those suggestions while preserving successful features.
- **Limitations:** note any malformed tool calls, weak visual details, unexpected regressions, subjective score discrepancies or incomplete runs. A higher score alone does not establish improvement.

These observations should come from the actual images and feedback of the run being evaluated. See [evaluation methodology](docs/EVALUATION.md) for additional guidance.

## Architecture

The system is a **local modular monolith with an optional web interface**. CLI and web share one backend engine, and the engine delegates every round to Google ADK. No manual Python loop schedules the agents, and no separate framework or raw completion API is used for painting or evaluation. The standalone connectivity diagnostic checks metadata only.

### 1. System overview

```mermaid
flowchart TB
  CLI["CLI<br/>Python"] --> APP["Shared application service"]
  UI["Browser studio<br/>React + TypeScript"] --> WEB["Vite proxy"]
  WEB --> API["FastAPI<br/>REST + SSE"]
  API --> APP
  APP --> ENGINE["ADK painting engine"]
  ENGINE --> LOOP["LoopAgent<br/>Painter then Critic"]
  LOOP --> VISION["Actual PNG context and tools"]
  LOOP --> MODEL["LiteLLM model adapter"]
  MODEL --> PROVIDER["Multimodal model provider"]
  VISION --> CANVAS["Pillow canvas<br/>200 x 200 RGB"]
  ENGINE --> JOURNAL["Durable journal"]
  APP --> STORE[("SQLite metadata and events")]
  JOURNAL --> STORE
  JOURNAL --> FILES["Original PNGs, reviews and logs"]
  STORE --> API
  FILES --> API
```

The frontend sends a subject and observes the results. The backend owns configuration, run lifecycle, agents, canvas mutations, persistence and all provider requests. The local browser never receives the API key.

**Why:** sharing one engine eliminates duplicated painting behavior. A workstation application does not need distributed agent services or an external message broker.

### 2. Backend layers — lightweight Clean Architecture

```mermaid
flowchart TB
  subgraph Presentation
    CLI["CLI composition root"]
    API["API composition root"]
  end
  subgraph Application
    USE["Painting use case"]
    RUN["Run service and task ownership"]
    PORT["Engine and storage contracts"]
  end
  subgraph Domain
    REQ["RunRequest / RunResult"]
    LIMIT["Execution invariants"]
  end
  subgraph Infrastructure
    AG["ADK agent adapters"]
    CAN["Pillow drawing engine"]
    DB["SQLite and file adapters"]
  end
  CLI --> USE
  API --> RUN
  USE --> PORT
  RUN --> PORT
  USE --> REQ
  RUN --> REQ
  REQ --> LIMIT
  AG -. implements engine contract .-> PORT
  DB -. implements storage contracts .-> PORT
  AG --> CAN
  AG --> REQ
  CLI -. assembles adapters .-> AG
  API -. assembles adapters .-> DB
```

| Layer | Responsibility |
|---|---|
| Presentation | CLI input and exit status; HTTP and SSE transport |
| Application | Painting use case, active-run reservation, cancellation and metrics |
| Domain | Validated subject, execution settings, 30-round cap and result |
| Infrastructure | Google ADK, model reliability, drawing tools and durable storage |

**Why:** independent domain contracts and small application ports make canvas, agent and persistence behavior testable without a browser or external model. A lightweight layered structure avoids both a tightly coupled script and unnecessary enterprise abstraction.

### 3. Multi-agent orchestration — Generator–Critic

The Painter and Critic are separate `LlmAgent` instances using the same configured multimodal model through ADK's `LiteLlm` adapter. In the reference configuration, both use Gemma 4 31B. A single native `LoopAgent` with `max_iterations=30` invokes Painter then Critic, exactly once per complete round. Each agent can make multiple internal model and tool calls within its own turn.

```mermaid
sequenceDiagram
  participant L as ADK LoopAgent
  participant P as Painter
  participant X as Canvas and journal
  participant C as Critic
  participant S as ADK session
  loop At most 30 rounds
    L->>P: Subject + latest feedback + current PNG
    P->>X: Validated drawing tool calls
    X-->>P: Results and fresh image context
    P->>X: End turn and save numbered PNG
    L->>C: Subject + exact saved PNG + prior feedback
    C->>C: Visually assess actual pixels
    C->>S: Store validated review and image hash
    alt STOP
      C-->>L: Native exit_loop escalation
    else CONTINUE
      C-->>L: Finish review and retain feedback
    end
    Note over L,X: Observer verifies and persists review and completed round
  end
```

| Painter | Critic |
|---|---|
| Creates and refines artwork | Independently evaluates visual output |
| Can use 14 primitives and batch | Can submit a structured review |
| Receives the current canvas and latest feedback | Receives the exact saved round PNG |
| Ends its drawing turn; cannot approve the entire run | Decides STOP or CONTINUE; cannot draw |

**Why:** the Generator–Critic (Evaluator–Optimizer) pattern separates production from independent evaluation. Compared with a single self-reviewing agent, it gives feedback a distinct role. Native ADK owns turn order and escalation; the Python event iterator observes execution rather than manually invoking agents repeatedly.

### 4. Multimodal context and drawing tools

```mermaid
flowchart TD
  P["Painter chooses a tool"] --> A["ADK FunctionTool"]
  A --> N["Bounded argument normalization"]
  N --> V{"Strict validation"}
  V -->|Invalid| E["Structured error<br/>No pixel mutation"]
  E --> P
  V -->|Valid| T["Stage drawing operation or batch"]
  T --> R["Pillow renderer<br/>Geometry, effects, compositing"]
  R --> C["Commit RGB canvas"]
  C --> PNG["Exact PNG snapshot"]
  PNG --> I["ADK inline_data image/png"]
  I --> M["LiteLLM vision content"]
  M --> P
  PNG -->|At Painter turn end| F["Immutable round_NNN.png"]
  F --> CI["Critic input<br/>Exact saved bytes"]
```

The canvas is run-local and starts white. The Painter sees fresh PNGs before requests, including after tool execution. The Critic sees one frozen current-round image; prior feedback is passed as text. Latest task context is bounded for requests while the full visible journal is retained.

| Tool group | Available primitives |
|---|---|
| Composition | `fill_background`, `draw_rectangle`, `draw_rounded_rectangle`, `draw_ellipse`, `draw_polygon` |
| Lines and paths | `draw_line`, `draw_polyline`, `draw_bezier_curve`, `draw_arc` |
| Lighting and detail | `draw_gradient`, `draw_radial_gradient`, `draw_soft_brush`, `draw_points`, `draw_pattern` |
| Efficient composition | `draw_batch` — up to 20 allowlisted operations, committed atomically |

**Why:** actual pixel input avoids relying on the Painter's textual claim about an image. Generic tools let the model decide the composition without executing arbitrary generated code or drawing one pixel per request. Batch rollback prevents invalid tool arguments from partially damaging the artwork. A single current image avoids previous/current image confusion during review.

See [vision](docs/VISION.md), [tool signatures](docs/CANVAS.md), [Painter](docs/PAINTER.md) and [Critic](docs/CRITIC.md).

### 5. Persistence, evidence and recovery

```mermaid
flowchart LR
  W["Native workflow"] --> J["Run journal"]
  J --> F["Write, fsync and atomic rename"]
  F --> PNG["Original PNG and review files"]
  F -->|Register durable references| D[("SQLite<br/>Canonical metadata and events")]
  J -->|Other committed events| D
  D --> L["Conversation, JSONL and summary projections"]
  D --> H["History, metrics and SSE"]
  PNG --> X["Verified PNG and ZIP export"]
  D --> X
  R["Restart reconciliation<br/>Under exclusive store lock"] --> D
  R --> PNG
```

| Record | Purpose |
|---|---|
| Run | Subject, configuration, status, terminal reason and summary |
| Round | Round number, image/review paths and hashes, decisions and metrics |
| Event | Ordered visible execution history with stable per-run sequence IDs |
| Files | Immutable round images and reviews, full conversation and event projections |

One active run per store is enforced by a POSIX advisory file lock and a database constraint. Artifacts are published before registering their references. SQLite and the filesystem do not share an atomic transaction, so restart reconciliation quarantines orphans, marks unfinished runs interrupted and flags corrupt references. Lost native sessions are not resumed.

**Why:** SQLite avoids another service and preserves history across process/container restarts. Original PNG files remain directly viewable and portable. Canonical events allow replay and rebuilding projections, unlike in-memory history. See [data model](docs/DATA_MODEL.md).

### 6. REST, SSE and the browser studio

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as FastAPI
  participant T as Owned run task
  participant S as SQLite and artifacts
  B->>A: POST /api/v1/runs
  A->>T: Reserve and start native workflow
  T->>S: Persist queued run
  A-->>B: 202 + run ID
  B->>A: GET run detail and events
  T->>S: Commit execution events and round artifacts
  A->>S: Read durable event window
  A-->>B: SSE: activity and saved round updates
  B->>A: GET saved PNG and review
  A-->>B: Original artifact and feedback
  Note over B,A: Reconnect with Last-Event-ID
  B->>A: GET events after last cursor
  A-->>B: Replay committed events, then live
```

React components and hooks display backend-derived state. REST handles explicit start/cancel commands, history, reviews, metrics and downloads. SSE is a one-way stream of committed progress, with cursor-based reconnection. The task lifetime is independent of the browser connection.

**Why:** the commands are ordinary request/response operations, and progress predominantly flows from server to client. SSE provides replay without continuous browser polling or a bidirectional WebSocket/broker infrastructure. See [API contract](docs/API.md) and [frontend behavior](docs/FRONTEND.md).

### 7. Local deployment architecture

```mermaid
flowchart TB
  B["Local browser"]
  subgraph HOST["Workstation"]
    subgraph COMPOSE["Docker Compose network"]
      WEB["Frontend container<br/>React build + Vite preview<br/>5173"]
      API["Backend container<br/>FastAPI + Uvicorn<br/>8000, one worker"]
      WEB -->|Internal REST and SSE proxy| API
    end
    DATA["Host data directory<br/>SQLite + original artwork"]
    ENV["Ignored .env / exported environment"]
    API -->|Bind mount /app/data| DATA
    ENV -->|Backend settings only| API
  end
  B -->|127.0.0.1:5173 only| WEB
  API -->|HTTPS via host network or VPN| MODEL["Configured model provider"]
```

Only the frontend port is published on host loopback. Backend port 8000 remains internal to Compose. The data bind mount keeps history after container removal. Native operation uses the same backend and frontend without containers.

**Why:** two containers provide reproducible dependencies and isolation with minimal local complexity. Vite already supplies the required local REST/SSE proxy, so Nginx, Kubernetes, external database and cloud hosting are unnecessary. This is intentionally not an Internet-facing authenticated service.

### Architecture decisions

The design decisions and their alternatives are recorded in [ADRs](docs/decisions/README.md).

| Decision | Chosen approach and rationale | Trade-off / alternative |
|---|---|---|
| [ADR-001](docs/decisions/ADR-001-modular-monolith.md) | Modular monolith, lightweight Clean Architecture: shared logic and focused test boundaries | Less deployment complexity than microservices; one backend process |
| [ADR-002](docs/decisions/ADR-002-adk-loop-agent.md) | Native ADK Generator–Critic loop: independent review and framework-owned rounds | More inference than a single agent; avoid manual orchestration |
| [ADR-003](docs/decisions/ADR-003-sqlite-persistence.md) | SQLite plus original files: durable history and portable artifacts without another database container | Local storage and explicit cross-file reconciliation, not distributed transactions |
| [ADR-004](docs/decisions/ADR-004-rest-and-sse.md) | REST commands plus SSE: simple progress streaming and replay | Server-to-client updates; no need for bidirectional WebSocket or broker |
| [ADR-005](docs/decisions/ADR-005-local-docker-deployment.md) | Two-service Docker Compose: repeatable local environment and persistent data | Not a cluster or hosted service; remote inference still needs network access |
| [ADR-006](docs/decisions/ADR-006-no-nginx.md) | Vite proxy without Nginx: fewer services and same-origin local requests | Intended for local use, not public TLS termination |
| [ADR-007](docs/decisions/ADR-007-trunk-based-development.md) | Trunk-based development and offline CI: small reviewed changes and deterministic checks | Live model behavior needs separate experiments |
| [ADR-008](docs/decisions/ADR-008-python-tooling.md) | uv, lockfile, generated requirements and Ruff: reproducible runtime and quality checks | Dependency changes must update the lock and export together |
| [ADR-009](docs/decisions/ADR-009-durable-project-context.md) | Versioned technical documentation: decisions, instructions and contracts travel with source | Documentation must be maintained as behavior changes |

Additional implementation decisions include actual inline PNGs, generic validated tools, atomic batches, a bounded refinement policy, independent transport retries and explicit unsuccessful terminal states. See [full architecture](docs/ARCHITECTURE.md) and [workflow policies](docs/WORKFLOW.md).

## How agents stop

**Normal completion has exactly two conditions:** the Critic issues a validated STOP, or ADK finishes 30 complete Painter–Critic rounds. The Painter cannot terminate the workflow successfully. Finishing its drawing turn only hands the image to the Critic.

Keep three boundaries separate: ending a Painter turn, completing a reviewed round, and terminating the entire run. Operational failures and safety interruptions are explicitly unsuccessful outcomes, not additional normal stopping conditions.

### 1. Painter: finish drawing or hand off

The Painter normally stops calling tools and returns a concise visible summary of its changes. The workflow saves the current canvas and the Critic independently reviews it.

To avoid endless drawing, the runtime also has a bounded handoff policy:

| Handoff trigger | Purpose |
|---|---|
| Per-turn request cap | Bound first-turn and refinement model requests separately |
| Tool and primitive caps | Bound actual drawing work |
| Time target and remaining deadline reserves | Leave room for a genuine Critic review |
| Five consecutive tool errors | Avoid repeatedly issuing failing operations |
| Three repeated/unchanged request-boundary image hashes | Avoid stagnant drawing |
| Two repetition-heavy responses | Avoid repeatedly applying substantially the same operations |

When a guard triggers and artwork exists, the native before-model callback returns a clearly labeled runtime-authored handoff. The ordinary after-agent callback saves the current PNG. It does **not** invent a Critic decision or stop the native loop. If the guard finds an untouched blank canvas, the run is interrupted as `painter_no_artwork`. An actual first turn without committed drawing also cannot complete successfully.

```mermaid
flowchart TD
  P["Painter: inspect current PNG"] --> D{"Runtime guard reached?"}
  D -->|No| M["Native model request"]
  M --> R{"Agent response"}
  R -->|Tool calls| T["Validate and apply drawing"]
  T --> P
  R -->|Final visible summary| S["Save numbered PNG"]
  D -->|Yes| A{"Existing artwork?"}
  A -->|Yes| H["Explicit runtime handoff"]
  H --> S
  A -->|No| X["Interrupted: painter_no_artwork"]
  S --> C["Critic reviews actual saved image"]
```

Refinement also rejects destructive full-canvas resets and enforces a configurable significant pixel-change budget (35% by default). A rejected tool does not itself approve or complete a round. A rejected batch cannot partially mutate the image.

### 2. Critic: structured feedback and native termination

The Critic has no drawing tools. Its `submit_review` tool validates the current round number, strengths, issues, suggestions, rationale, decision and optional score. The runtime binds the review to the actual PNG's SHA-256.

- **CONTINUE:** retain actionable feedback and finish this Critic turn without escalation. The next Painter turn uses the existing canvas and latest feedback.
- **STOP:** record valid feedback in native session state and call ADK's `exit_loop`. The workflow verifies the review and escalation agree, then saves the review and completes the run.
- **Invalid review:** return a recoverable error within the Critic's remaining request/time budget. A plain-text STOP, missing required fields, wrong round or invalid review cannot count as approval.

The optional numerical score is subjective. There is no minimum score threshold, forced minimum number of rounds or automatic approval because the Painter ran out of budget. Model calls used to correct an invalid review stay within the same Critic turn; they do not create extra rounds.

### 3. Complete run: STOP or 30 rounds

```mermaid
flowchart TD
  A["Start run: round 1"] --> P["Native Painter turn"]
  P -->|Saved image| C["Native Critic turn"]
  C --> V{"Valid review?"}
  V -->|No| B{"Review budget remains?"}
  B -->|Yes| RETRY["Correct review within same Critic turn"]
  RETRY --> V
  B -->|No| I["Unsuccessful termination"]
  V -->|Yes| S["Store review in native session state"]
  S --> D{"Critic decision?"}
  D -->|STOP| E["Native exit_loop escalation"]
  E --> J["Observer persists review + round"]
  J --> OK["Completed: critic_approved"]
  D -->|CONTINUE| K["Observer persists review + round"]
  K --> N{"Round 30?"}
  N -->|Yes| CAP["Completed: max_rounds"]
  N -->|No| P2["Next round with feedback"]
  P2 --> P
  P -. exceptional failure or interruption .-> I
  C -. exceptional failure or interruption .-> I
  P2 -. stalled-refinement safety interruption .-> I
```

Only `critic_approved` and `max_rounds` are successful terminal reasons. A valid STOP on round 30 takes precedence over the round cap. The engine verifies the completed round evidence before publishing successful status. The runtime can interrupt a stalled refinement after three consecutive revisits of previously reviewed image hashes with CONTINUE; this is an exceptional unsuccessful outcome, not a Critic decision or another normal completion rule.

### 4. Transport attempts and execution deadlines

A failed model transport request is distinct from a failed drawing operation or rejected Critic review. The reliability adapter retries eligible transient provider errors before ADK receives a response. It never automatically repeats a whole agent turn or replays committed drawing tools.

```mermaid
flowchart TD
  A["Logical request<br/>At most 510 s"] --> B["Transport attempt<br/>At most 120 s"]
  B --> C{"Outcome"}
  C -->|Successful response| D["Return response to native ADK"]
  C -->|Retryable failure| E{"Attempts, time and call budget remain?"}
  E -->|Yes| W["Backoff: 2, 4, then 8 s<br/>Honor eligible Retry-After"]
  W --> B
  E -->|No| F["Propagate unsuccessful outcome"]
  C -->|Permanent error or cancellation| F
```

With the default profile, one initial attempt and three retries fit into a fresh 510-second request budget: `4 × 120 + 2 + 4 + 8 = 494 seconds`. A shorter remaining turn/run budget, attempt cap, provider-directed delay or cancellation can prevent all four attempts from occurring. Success ends retries immediately. The actual watchdog is cooperative, not a guarantee of upstream cancellation.

| Deadline | Default |
|---|---:|
| Entire run | 1,800 s (30 min) |
| Initial Painter turn target | 600 s (10 min) |
| Refinement / Critic turn targets | 540 s each (9 min) |
| Logical request | 510 s (8 min 30 s) |
| Individual provider attempt | 120 s (2 min) |

Turn targets have a 60-second hard-deadline grace, bounded by the overall deadline. The earliest remaining run, turn or logical request deadline controls the watchdog. The Painter reserves time for one full attempt where applicable rather than requiring time for all retries at every request boundary.

### 5. Unsuccessful termination and recovery

| Outcome | Examples | Result |
|---|---|---|
| Completed | Valid Critic STOP or 30 fully reviewed rounds | Successful result, preserved images and reviews |
| Interrupted | Timeouts, call limits, no artwork, stalled refinement, explicit cancellation or abandoned run after restart | Not successful; retain committed evidence and available partial image |
| Failed | Unrecoverable provider/model, workflow or artifact error | Not successful; persist a safe diagnostic and available evidence |

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> completed: Valid STOP or round cap
  running --> interrupted: Limits or cancellation
  running --> failed: Unrecoverable error
  queued --> interrupted: Abandoned reservation
  queued --> failed: Startup failure
  completed --> failed: Later artifact integrity error
  interrupted --> failed: Later artifact integrity error
```

The CLI returns success only after successful native completion. The web Stop generation control requests an **interruption**, not Critic approval. Closing the browser does not stop inference. Restart recovery preserves committed evidence but does not resume a lost native agent session.

See [workflow](docs/WORKFLOW.md), [retry and timeout configuration](#configuration-and-timeouts), [Critic validation](docs/CRITIC.md) and [state lifecycle](docs/DATA_MODEL.md).

## Configuration and timeouts

All durations are seconds. The committed [`.env.example`](.env.example) defines the following profile. The [stop and retry section](#how-agents-stop) explains how these limits interact.

| Setting | Example value |
|---|---:|
| `RUN_TIMEOUT_SECONDS` | 1800 (30 minutes) |
| `PAINTER_TURN_SECONDS` | 600 |
| `REFINEMENT_TURN_SECONDS` | 540 |
| `CRITIC_TURN_SECONDS` | 540 |
| `MODEL_REQUEST_SECONDS` | 510 |
| `MODEL_ATTEMPT_SECONDS` | 120 |
| `MAX_MODEL_RETRIES` | 3 additional retries |
| `MODEL_RETRY_BACKOFF_SECONDS` | 2 (then 4 and 8) |
| `MAX_LLM_CALLS` | 900 |
| `MAX_PAINTER_CALLS` / `MAX_REFINEMENT_CALLS` / `MAX_CRITIC_CALLS` | 40 / 40 / 10 |
| `ENABLE_BATCH` | true |
| `MAX_PAINTER_TOOLS` | 80 |
| `MAX_PAINTER_PRIMITIVES` / `MAX_REFINEMENT_PRIMITIVES` | 100 / 50 |
| `MAX_REFINEMENT_CHANGE` | 0.35 |

If per-agent call caps are omitted, native/Compose fallbacks are 12/8/5. These are ceilings, not quality targets. Transient timeouts, connections and eligible HTTP 408/429/500/502/503/504 failures may retry; authentication and malformed-request errors do not retry automatically. Explicit local environment settings override the defaults.

See [all settings and supported ranges](docs/DEPLOYMENT.md#execution-settings) and [workflow policies](docs/WORKFLOW.md).

## Model and agent diagnostics

From `backend/` with the configured environment. These are isolated diagnostics; only connectivity and offline verification avoid inference. The other commands can consume model quota.

| Purpose | Command |
|---|---|
| DNS/TCP/TLS and authenticated metadata | `uv run --locked python -m app.connectivity` |
| Text response and retry behavior | `uv run --locked python -m app.probe` |
| Randomized image understanding | `uv run --locked python -m app.vision_probe` |
| Autonomous single-agent drawing | `uv run --locked python -m app.painter_demo --subject "A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background."` |
| Independent visual review | `uv run --locked python -m app.critic_demo --image PATH --subject "ACTUAL SUBJECT"` |

For the standalone Critic, use an original 200×200 RGB PNG generated by your own run and its actual subject, for example `../data/runs/RUN_ID/round_001.png`. Replace `RUN_ID` with the actual run identifier. The Painter demo writes under `data/painter-demos/`; the Critic demo under `data/critic-demos/`. These are isolated diagnostics, not the full iterative workflow. For Docker, use the equivalent `docker compose exec backend python -m app.<module>` command and container-visible image paths. Use `--help` on CLI/demo entry points to inspect their supported parameters.

The text probe asks for Paris and uses the same bounded retry transport as the complete painting workflow. The vision probe verifies a randomized actual PNG. Metadata access does not establish inference access, and text success alone does not establish image or tool capability. A provider with an unsupported `/models` endpoint may fail metadata checks while inference remains available. Run diagnostics sequentially and investigate safe failure information rather than repeatedly restarting runs.

## Artifacts and verification

Default local storage layout (illustrative run with two reviewed rounds):

```text
data/
  painter.sqlite3
  painter.run.lock
  runs/<run_id>/
    round_001.png
    review_001.json
    round_002.png
    review_002.json
    conversation.log
    events.jsonl
    summary.json
```

Each successful Painter turn saves one immutable numbered PNG. Each valid Critic review records the same PNG's SHA-256. The full visible conversation includes agent messages, tool calls/results and reviews, not private reasoning or authentication data. Incomplete runs may include `partial.png`, and are labeled failed or interrupted. The UI provides original PNG downloads and terminal ZIP exports.

For a completed run you generated, verify its files offline from `backend/` (replace `RUN_ID`):

```bash
uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source
```

For the configured reference Lehmus model, additionally use the existing `--require-assignment` strict configuration flag. It checks recorded reference model ID, endpoint, lock hash, Python and pinned package versions. An alternate model does not pass that reference configuration check. The flag is not necessary for ordinary internal verification.

With the native API running, validate its HTTP artifacts, events, conversation and metrics:

```bash
uv run --locked python -m app.validate_backend --run-id RUN_ID
```

The strict HTTP validator requires the reference model configuration and current source. For the recommended Docker setup, verify your run with the following commands:

```bash
docker compose exec backend python -m app.verify_run /app/data/runs/RUN_ID --require-current-source --require-assignment
docker compose exec backend python -m app.validate_backend --run-id RUN_ID
```

For an alternate compatible model, omit `--require-assignment` from `app.verify_run` to check ordinary internal consistency and the source fingerprint; the strict HTTP validator still checks the reference configuration. These checks make no provider calls and do not modify a run. They check internal consistency, not upstream authenticity or artistic quality. See [artifact storage](docs/DATA_MODEL.md) and [verification guide](docs/BACKEND_VALIDATION.md).

## Development and testing

From the repository root:

```bash
python3 scripts/check_docs.py
python3 scripts/test_startup.py
```

From `backend/`:

```bash
uv lock --check
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

From `frontend/`:

```bash
npm ci --ignore-scripts
npm run typecheck
npm test
npm run build
node tests/check-production.mjs
```

CI tests locked dependencies, deterministic ADK workflows, tool/canvas contracts, persistence and recovery, API and SSE, browser behavior, Compose and artifact integrity. CI never calls Lehmus. ADK 2.14.1 may print a LoopAgent deprecation warning; the pinned version supports the native mechanism used here. See [testing](docs/TESTING.md) and [development guide](docs/DEVELOPMENT.md).

## Repository guide

| Area | Documentation |
|---|---|
| Backend runtime and entry points | [backend/README.md](backend/README.md) |
| Domain and application services | [domain](backend/app/domain/README.md), [application](backend/app/application/README.md) |
| Agents, prompts and native orchestration | [agent modules](backend/app/infrastructure/agents/README.md), [prompts](backend/prompts/README.md), [workflow](docs/WORKFLOW.md) |
| Canvas and primitives | [canvas module](backend/app/infrastructure/canvas/README.md), [tool contract](docs/CANVAS.md) |
| SQLite and file storage | [persistence module](backend/app/infrastructure/persistence/README.md), [data model](docs/DATA_MODEL.md) |
| REST/SSE | [API module](backend/app/presentation/api/README.md), [API reference](docs/API.md) |
| Browser studio | [frontend/README.md](frontend/README.md), [frontend behavior](docs/FRONTEND.md) |
| Tests and operations | [backend tests](backend/tests/README.md), [scripts](scripts/README.md), [deployment](docs/DEPLOYMENT.md) |
| Example prompts and evaluation | [12 painting prompts](examples/prompts.md), [evaluation methodology](docs/EVALUATION.md) |
| Technical reference | [documentation index](docs/README.md), [architecture decisions](docs/decisions/README.md) |

## License

[MIT](LICENSE).
