# Agentic Painter

**Project context:** Individual AI Engineering course project at the University of Oulu, designed and developed by Alireza Fadaei.

**Two AI agents that draw, review and improve a digital painting together.**

Enter a subject. The Painter draws on a 200×200 pixel canvas, and the Critic looks at the actual image and suggests improvements. They take turns until the Critic approves the painting or 30 rounds are complete.

Built with [Google ADK](https://google.github.io/adk-docs/), LiteLLM, Python, Pillow, FastAPI, SQLite, React and Docker Compose.

> [!TIP]
> **Recommended: Docker Compose.** Start the browser studio to follow live painting progress, compare saved rounds, inspect feedback and revisit your local painting history.

## Contents

| Getting started | How it works | Examples and reference |
|---|---|---|
| [1. Features](#1-what-you-can-do) | [4. Browser studio](#4-browser-studio) | [8. Example prompts and observations](#8-example-artwork-and-observations) |
| [2. Setup](#2-requirements-and-configuration) | [5. Architecture and design decisions](#5-architecture) | [9. Saved files and verification](#9-artifacts-and-verification) |
| [3. Run the project](#3-run-the-project) | [6. Execution hierarchy and stopping](#6-how-agents-stop) | [10. Diagnostics](#10-model-and-agent-diagnostics) |
| | [7. Settings and timeouts](#7-configuration-and-timeouts) | [11. Testing](#11-development-and-testing) |
| | | [12. Project guides](#12-repository-guide) |
| | | [13. License](#13-license) |

---

<a name="what-you-can-do"></a>

## 1. What you can do

| Feature | What it does |
|---|---|
| Generate and refine | Autonomous Painter–Critic collaboration using native ADK |
| Draw actual images | 14 drawing primitives and an atomic batch tool |
| Watch execution | Live agent messages, tool calls, request timers and retries |
| Explore history | Saved PNGs, Critic feedback, scores, conversation and metrics |
| Compare rounds | View two saved images from the same run side by side |
| Export | Download original PNGs or a complete terminal run ZIP |
| Control execution | Start one run at a time, cancel if necessary, preserve existing work |
| Use different interfaces | Browser studio, Python CLI and local REST/SSE API |

---

<a name="requirements-and-configuration"></a>

## 2. Requirements and configuration

| Docker (recommended) | Native execution |
|---|---|
| Docker Engine and Compose v2 | Python 3.11+ (3.11 tested), uv or pip |
| Python and Node are provided by the images | Node.js 22.12+ and npm for the browser only |

The backend pins **Google ADK 2.14.1** and **LiteLLM 1.109.1**. See [requirements.txt](backend/requirements.txt) and [uv.lock](backend/uv.lock).

<a name="setup"></a>

### 2.1. Setup

```bash
git clone https://github.com/Aliz-f/agentic-painter.git
cd agentic-painter
test -f .env || cp .env.example .env
```

Edit the root `.env`. Both agents share the reference model, Gemma 4 31B, through ADK's LiteLlm adapter:

```dotenv
MODEL_ID=openai/jwwqblcgkizlhxjjbkcp
API_BASE=https://api.lehmus-ai.oulu.fi/v1
LEHMUS_API_KEY=
```

Set a valid key. The `openai/` prefix selects the OpenAI-compatible adapter. Other compatible models need image input and tool calling; they do not pass the strict reference-model check.

> [!IMPORTANT]
> Connect to the university network or VPN for Lehmus inference. Never commit your credential.

You can browse bundled example runs and existing local history without a model key. See [provider setup](docs/FOUNDATION.md).

---

## 3. Run the project

Complete [setup and configuration](#2-requirements-and-configuration) first, then **choose one** of the following execution methods. You do not need to run all three.

| Method | When to choose it |
|---|---|
| [3.1. Docker Compose](#run-with-docker-compose) **(recommended)** | The easiest way to use the complete browser studio, view saved paintings, compare rounds and inspect feedback. |
| [3.2. Standalone CLI](#run-the-cli) | Run paintings directly in a terminal without Docker or a browser. |
| [3.3. Native web application](#run-the-web-application-without-docker) | Develop or debug the backend and frontend separately without Docker. |

> [!TIP]
> Most users should choose Docker Compose. It starts the backend and frontend together, with persistent local storage. The CLI and native web instructions below are alternatives, not additional setup steps.

<a name="run-with-docker-compose"></a>
<a name="3-run-with-docker-compose"></a>

### 3.1. Docker Compose (recommended)

From the repository root:

```bash
sh scripts/start.sh
```

Open **http://127.0.0.1:5173**.

1. Open History to explore the bundled recorded examples without inference, or enter a subject from the [12 example prompts](examples/prompts.md) and start a painting with a valid model key.
2. Watch the agents work and inspect saved rounds, feedback and metrics.
3. Open History to revisit earlier runs in the same store. Compare rounds or export their files.

The script builds and starts both containers, creates the data directory and waits for health checks. Data stays in `data/` (or `PAINTER_DATA_DIR`) when containers stop. On first Docker startup with an uninitialized store, the validated [example seed](examples/README.md#4-preloaded-history) supplies real historical runs. Existing stores are never replaced or merged with the examples. The separate file-only robot example is not automatically imported.

| Operation | Command |
|---|---|
| Check containers | `docker compose ps` |
| Check health | `curl -fsS http://127.0.0.1:5173/api/health` |
| Follow backend logs | `docker compose logs -f backend` |
| Stop services | `docker compose down` |

After changing `.env`, stop any active run and rerun `sh scripts/start.sh` to recreate the services. Health checks do not prove model access.

<a name="cli-inside-docker"></a>

#### Optional: run the CLI inside Docker

This is optional. If you prefer to generate a painting from the terminal while using the Docker environment, make sure no other painting is active, then run:

```bash
docker compose run --rm --no-deps backend python -m app.main --subject "A friendly blue robot portrait"
```

The CLI and browser share the same engine and store lock. See [deployment and troubleshooting](docs/DEPLOYMENT.md).

<a name="run-the-cli"></a>
<a name="4-run-the-cli"></a>

### 3.2. Standalone CLI (alternative)

Skip this method if you are using Docker Compose. The native CLI works without Docker, Node.js or a web server. Configure `.env` first and use a local POSIX filesystem for the run lock. Choose either uv or pip for installing the Python environment, not both.

<a name="option-a--uv-recommended-for-native-execution"></a>

#### Option A — uv (recommended for native CLI)

```bash
cd backend
uv sync --locked
uv run --locked python -m app.main --subject "A friendly blue robot portrait"
```

<a name="option-b--pip"></a>

#### Option B — pip

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c "import google.adk; print(google.adk.__version__)"
python -m app.main --subject "A friendly blue robot portrait"
```

The version check should print `2.14.1`. The CLI accepts optional `--style`, `--output-dir`, `--no-batch` and execution limits. Without a subject, it draws a winter landscape with northern lights, mountains, pine trees and a partially frozen lake.

Use `python -m app.main --help` in the pip environment or `uv run --locked python -m app.main --help` with uv. The CLI prints the terminal reason and output path; unsuccessful runs return nonzero. See the [complete CLI reference](backend/README.md#cli-reference).

<a name="run-the-web-application-without-docker"></a>
<a name="5-run-the-web-application-without-docker"></a>

### 3.3. Native web application (alternative)

Skip this method if you are using Docker Compose. To run the browser studio directly on your machine, configure the root `.env` and open two terminals. Both the backend and frontend are required for this method.

**Backend**, from `backend/`:

```bash
uv sync --locked
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

**Frontend**, from `frontend/`:

```bash
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. For a built frontend, use `npm run build` and `npm run preview` (native preview port 4173). The backend must remain running. Interactive API documentation is at http://127.0.0.1:8000/docs.

See [frontend setup](frontend/README.md) and [REST/SSE endpoints with curl examples](docs/API.md). This is an unauthenticated local application, not a public hosting service.

---

## 4. Browser studio

The browser is the easiest way to see what the agents are doing, inspect their work and explore the saved history. Start it using [Docker Compose](#run-with-docker-compose).

> [!NOTE]
> The images in this section are exported from the original Figma design. They illustrate the layout using sample states and historical placeholder values, not screenshots of a new painting run. The descriptions below reflect the current React implementation, which includes additional controls and diagnostics. Actual images, feedback and metrics come from the backend.

### 4.1. Start a painting

![Figma design preview of the three-panel painting studio, with history sidebar, subject form and execution inspector](docs/images/frontend/studio.png)

Enter a subject (up to 2,000 characters), or use the suggested subject. The header shows backend connectivity and whether the model is configured. Only one painting can run at a time; opening or closing the browser does not automatically start or stop inference.

After starting, the central workspace shows the full prompt, run status, timestamps, stop reason, reviewed-round count, saved 200×200 PNG and round timeline. Select a round or follow the latest saved image. Use **Stop generation** to interrupt an active run.

### 4.2. Execution inspector

The four tabs on the right answer different questions about the selected run.

| Activity — What is happening? | Feedback — What does the Critic think? |
|---|---|
| ![Figma Activity inspector preview showing agent stages and events](docs/images/frontend/activity.png) | ![Figma Feedback inspector preview showing selected-round review](docs/images/frontend/feedback.png) |

| Logs — What did the agents say and do? | Metrics — How much work was recorded? |
|---|---|
| ![Figma Logs inspector preview showing messages and tool payloads](docs/images/frontend/logs.png) | ![Figma Metrics inspector preview showing execution counters and per-round summaries](docs/images/frontend/metrics.png) |

**What the current application displays:**

| Tab | Data and controls |
|---|---|
| **Activity** | Painter/Critic stages, ordered events with sequence IDs and timestamps, current agent/round/request number, effective request budget, current attempt and retry backoff, estimated elapsed and remaining seconds, last response duration, transport errors and terminal diagnostics. Includes event pagination and stream reconnection. Timers are estimates; the backend enforces the limits. |
| **Feedback** | The selected round's recorded strengths, issues, suggestions, rationale, optional score (0–10) and STOP/CONTINUE decision. Pending, incomplete or invalid reviews are clearly distinguished. A STOP decision is not a substitute for checking the overall run status. |
| **Logs** | Visible user and agent messages, separate tool calls/results, expandable JSON arguments and results, tool call IDs, recorded reviews, runtime handoffs and run-end reasons. Each entry has an author, sequence number and timestamp; refresh and pagination are available. No hidden reasoning is shown. |
| **Metrics** | Elapsed time, prepared requests, reviewed rounds, tool calls/results/errors, successful primitives, Painter and Critic request counts, provider attempts/retries/errors, per-round status, duration, score and primitive count, plus expandable raw model usage reports when recorded. Metrics are observed checkpoints, not billing records; aggregate token totals and billing data are unavailable. Raw usage reports may overlap and must not be summed. |

The current Activity and Metrics views go beyond the original Figma design: they distinguish a logical request from its provider attempts and retries. The live request timer follows recorded events, while the selected-round feedback stays tied to the saved image. Missing data is displayed as unavailable rather than invented.

### 4.3. Revisit saved paintings

![Figma design preview of the run history screen](docs/images/frontend/history.png)

History lists saved executions newest first, including their subject, creation time, status and stop reason. Open any recorded run, refresh the list or load more records. Failed and interrupted executions remain inspectable and are not presented as successful paintings.

### 4.4. Compare rounds, scores and export

![Figma design preview of side-by-side round comparison and Critic score chart](docs/images/frontend/comparison.png)

Select two intact saved PNGs from the same run to compare them side by side. The current score chart displays recorded subjective scores and decisions per round; selecting a scored round opens its snapshot. Missing or invalid scores are not zero, and higher scores do not prove visual improvement.

Use **Download PNG** for an original saved round, or **Export ZIP** for available terminal execution evidence. Invalid images and affected reviews are withheld rather than replaced with placeholders. These actions read the saved artifacts and do not start a new model request.

See [frontend guide](frontend/README.md), [implementation details](docs/FRONTEND.md) and [Figma design reference](docs/UI_DESIGN.md).

---

<a name="architecture"></a>

<a name="6-architecture"></a>

<a name="4-architecture"></a>

## 5. Architecture

<a name="1-overall-system"></a>

<a name="61-overall-system"></a>

<a name="41-overall-system"></a>

### 5.1. Overall system

**One shared backend.** Both interfaces use a single Python backend engine. This is a **modular monolith**: the modules have separate responsibilities, but we do not need a separate service for every agent.

```mermaid
flowchart TD
  CLI["Python CLI"] --> APP["Shared run service"]
  WEB["React browser studio"] --> API["Vite proxy + FastAPI"]
  API --> APP
  APP --> ADK["Native ADK painting engine"]
  ADK --> M["LiteLLM + multimodal model"]
  ADK --> C["Pillow canvas and drawing tools"]
  APP --> DB[("SQLite")]
  ADK --> DB
  ADK --> F["Original images, reviews and logs"]
  DB --> API
  F --> API
```

<a name="2-backend-layers"></a>

<a name="62-backend-layers"></a>

<a name="42-backend-layers"></a>

### 5.2. Backend layers

**Separation of responsibilities.** We use a lightweight Clean Architecture to keep the painting rules separate from frameworks and storage.

| Layer | Responsibility |
|---|---|
| Presentation | CLI, HTTP and event-stream interfaces |
| Application | Start runs, manage one active run, cancellation and metrics |
| Domain | Subject, result, execution limits and the fixed 30-round cap |
| Infrastructure | ADK agents, model connection, canvas tools, SQLite and files |

The CLI and API assemble the concrete adapters. The domain does not depend on ADK, Pillow, FastAPI or SQLite. This makes the rules and individual components easier to test. See the [full architecture](docs/ARCHITECTURE.md).

<a name="3-multi-agent-orchestration--generatorcritic"></a>

<a name="63-multi-agent-orchestration--generatorcritic"></a>

<a name="43-multi-agent-orchestration--generatorcritic"></a>

### 5.3. Multi-agent orchestration — Generator–Critic

**Two agents, one native loop.** One native ADK `LoopAgent(max_iterations=30)` manages two distinct `LlmAgent` instances in order. Python observes one Runner event stream; it does not manually invoke the agents in a loop.

```mermaid
sequenceDiagram
  participant L as ADK LoopAgent
  participant P as Painter
  participant X as Canvas
  participant C as Critic
  loop Up to 30 rounds
    L->>P: Subject + current PNG + feedback
    P->>X: Draw using tools
    X-->>P: Updated image context
    P->>X: Finish turn and save PNG
    L->>C: Exact saved PNG
    C->>C: Visually evaluate the drawing
    C-->>L: Validated review
    alt STOP
      Note over C,L: Native exit_loop
    else CONTINUE
      Note over C,P: Feedback for the next round
    end
  end
```

| Painter | Critic |
|---|---|
| Creates or modifies the drawing | Evaluates the actual saved PNG |
| Sees the canvas before model requests | Sees one frozen current-round image |
| Uses drawing tools and latest feedback | Returns strengths, issues, suggestions, rationale, optional score and STOP/CONTINUE |
| Cannot approve the whole painting | Cannot draw or modify the canvas |

**Why this pattern?** A separate evaluator gives the Painter a clear source of feedback. The next turn can focus on specific repairs instead of starting again. Native ADK manages the order and stopping decision.

<a name="4-images-and-drawing-tools"></a>

<a name="64-images-and-drawing-tools"></a>

<a name="44-images-and-drawing-tools"></a>

### 5.4. Images and drawing tools

**Actual pixels, not text descriptions.** The model chooses tools, and Pillow renders the result.

```mermaid
flowchart TD
  P["Painter chooses a tool"] --> V{"Valid drawing parameters?"}
  V -->|No| E["Return error without changing pixels"]
  E --> P
  V -->|Yes| R["Pillow renders the operation"]
  R --> X["Commit current RGB canvas"]
  X --> I["Actual PNG as ADK inline_data"]
  I --> P
  X -->|End of Painter turn| F["Save numbered PNG"]
  F --> C["Critic receives exact PNG bytes"]
```

The white 200×200 RGB canvas persists through the rounds of one run. ADK passes actual PNG bytes through LiteLLM, not just a description of the artwork. The Painter gets fresh image context and the Critic gets the exact saved image. The full visible conversation is kept, while each request receives only relevant context.

| Tools | Purpose |
|---|---|
| `fill_background`, `draw_rectangle`, `draw_rounded_rectangle`, `draw_ellipse`, `draw_polygon` | Backgrounds and shapes |
| `draw_line`, `draw_polyline`, `draw_bezier_curve`, `draw_arc` | Lines and curves |
| `draw_gradient`, `draw_radial_gradient`, `draw_soft_brush`, `draw_points`, `draw_pattern` | Lighting, shading and detail |
| `draw_batch` | Up to 20 operations, all applied together or none |

Generic tools draw many pixels at once and let the model choose the composition. Strict validation and atomic batches prevent invalid operations from partially changing the canvas. Refinement guards protect earlier work against broad resets. See [all tool signatures](docs/CANVAS.md), [vision](docs/VISION.md) and [agent instructions](backend/prompts/README.md).

<a name="5-storage-and-recovery"></a>

<a name="65-storage-and-recovery"></a>

<a name="45-storage-and-recovery"></a>

### 5.5. Storage and recovery

**Keep paintings and history locally.** SQLite tracks the run and its original files.

```mermaid
flowchart LR
  W["Painting engine"] --> J["Run journal"]
  J --> F["Original PNGs and reviews"]
  J --> D[("SQLite metadata and ordered events")]
  D --> L["Conversation and summary files"]
  D --> H["History, metrics and SSE"]
  F --> Z["Verified PNG and ZIP downloads"]
  D --> Z
```

SQLite stores run history, rounds and ordered events; files store original images and reviews. One active run per store is enforced by a file lock and database constraint. Files are written atomically before their references are registered. On restart, the app reconciles abandoned runs and flags corrupt artifacts. It does not resume a lost agent session.

<a name="6-browser-communication"></a>

<a name="66-browser-communication"></a>

<a name="46-browser-communication"></a>

### 5.6. Browser communication

**Commands and live updates.** REST sends commands and SSE streams progress.

```mermaid
flowchart LR
  B["React browser"] -->|REST: start, cancel, read| A["FastAPI"]
  A --> T["Owned painting task"]
  T --> S[("Local store")]
  S --> A
  A -->|SSE: committed events| B
```

REST handles commands, history, reviews, metrics and downloads. SSE sends live updates and can replay committed events after a disconnect. Closing the browser does not cancel the backend task. There is no model key or model client in the frontend.

<a name="7-docker-deployment"></a>

<a name="67-docker-deployment"></a>

<a name="47-docker-deployment"></a>

### 5.7. Docker deployment

**Two containers, one local store.** The frontend connects to the backend over the internal network.

```mermaid
flowchart LR
  B["Browser on localhost"] -->|127.0.0.1:5173| F["Frontend: React + Vite"]
  F -->|Internal backend:8000| A["Backend: FastAPI + one Uvicorn worker"]
  A -->|Bind mount /app/data| D[("Host data directory")]
  A -->|HTTPS via host network or VPN| M["Model provider"]
```

Only the frontend port is exposed to localhost. The backend holds the model configuration and the mounted data. Two containers are enough; there is no separate database server, message broker, Nginx or Kubernetes.

<a name="architecture-decisions"></a>

<a name="68-architecture-decisions"></a>

<a name="48-architecture-decisions"></a>

### 5.8. Architecture decisions

These are the nine documented architecture decisions (ADRs), in plain language.

| Decision | Why we chose it |
|---|---|
| [001 — Modular monolith](docs/decisions/ADR-001-modular-monolith.md) | Shared CLI/web engine, independent modules and simpler deployment than microservices |
| [002 — Native ADK loop](docs/decisions/ADR-002-adk-loop-agent.md) | Framework-managed turns and independent visual review, rather than manual loops |
| [003 — SQLite and files](docs/decisions/ADR-003-sqlite-persistence.md) | Persistent history and portable original artwork without a database service |
| [004 — REST and SSE](docs/decisions/ADR-004-rest-and-sse.md) | Simple commands and reconnectable progress updates without WebSocket infrastructure |
| [005 — Docker Compose](docs/decisions/ADR-005-local-docker-deployment.md) | Reproducible two-container local setup with persistent data |
| [006 — No Nginx](docs/decisions/ADR-006-no-nginx.md) | Vite already provides the local same-origin proxy |
| [007 — Trunk-based development](docs/decisions/ADR-007-trunk-based-development.md) | Small reviewed changes, offline tests and one stable main branch |
| [008 — Python tooling](docs/decisions/ADR-008-python-tooling.md) | uv, locked requirements and Ruff for consistent installation and checks |
| [009 — Documentation with code](docs/decisions/ADR-009-durable-project-context.md) | Design decisions and usage instructions stay with the implementation |

Trade-offs: more inference than a single agent, local storage rather than distributed transactions, local-only networking rather than public hosting, and separate live-model evaluation rather than provider calls in CI. The linked [ADRs](docs/decisions/README.md) explain alternatives and consequences in detail.

---

<a name="how-agents-stop"></a>

<a name="7-how-agents-stop"></a>

<a name="5-how-agents-stop"></a>

## 6. How agents stop

<a name="execution-hierarchy"></a>

<a name="71-execution-hierarchy"></a>

<a name="51-execution-hierarchy"></a>

### 6.1. Execution hierarchy

A run contains rounds. A round contains exactly one Painter turn followed by one Critic turn. Each turn can make several logical model requests. Each request can use multiple transport attempts.

The diagram shows one representative round and one Painter request using the settings in `.env.example`. Every request in either agent follows the same attempt policy.

```mermaid
flowchart TB
  subgraph RUN["Painting run — up to 30 minutes and 30 rounds"]
    direction TB
    subgraph ROUND["One round"]
      direction TB
      subgraph PAINTER["Painter turn — initial 10 min / refinement 9 min"]
        direction TB
        subgraph REQUEST["One logical LLM request — up to 510 seconds"]
          direction TB
          A1["Attempt 1 — up to 120s"] -->|Failure + 2s wait| A2["Attempt 2 — up to 120s"]
          A2 -->|Failure + 4s wait| A3["Attempt 3 — up to 120s"]
          A3 -->|Failure + 8s wait| A4["Attempt 4 — up to 120s"]
        end
        MORE["On success: use response and tools<br/>Make more requests if needed"]
        REQUEST --> MORE
      end
      PAINTER --> SAVE["Save round image"]
      SAVE --> CRITIC["Critic turn — 9 min target<br/>Same request and retry policy"]
    end
    CRITIC --> NEXT["Valid review: STOP or CONTINUE"]
  end
```

| Level | Meaning |
|---|---|
| Attempt | One actual request sent to the model provider |
| Logical request | One intended model response, including possible retries |
| Turn | All requests and tool operations of one agent |
| Round | One Painter turn followed by one Critic turn |
| Run | The whole painting process, including all rounds |

The arrows between attempts apply only to retryable failures with enough remaining budget. A successful response skips all further retries. A new turn has a fresh turn budget, but the overall 30-minute clock never resets.

<a name="normal-completion-and-exceptional-stops"></a>

<a name="72-normal-completion-and-exceptional-stops"></a>

<a name="52-normal-completion-and-exceptional-stops"></a>

### 6.2. Normal completion and exceptional stops

```mermaid
flowchart TD
  P["Painter draws or refines"] --> S["Save round PNG"]
  S --> C["Critic reviews actual image"]
  C --> V{"Valid review?"}
  V -->|No, budget remains| C
  V -->|No, budget exhausted| I["Interrupted or failed"]
  V -->|Yes| D{"Critic decision"}
  D -->|STOP| OK["Completed: critic_approved"]
  D -->|CONTINUE| N{"30 rounds reached?"}
  N -->|Yes| CAP["Completed: max_rounds"]
  N -->|No| P
  P -. Timeout or other interruption .-> I
  C -. Timeout or other interruption .-> I
```

> [!IMPORTANT]
> **Only a valid Critic STOP or 30 fully reviewed rounds completes a run successfully.** STOP uses ADK's native `exit_loop` mechanism. The score is optional and subjective; it does not control stopping.

| Situation | What happens |
|---|---|
| Painter finishes naturally | Save image and let Critic review |
| Painter reaches a guard with existing artwork | Hand off to Critic with an explicitly labeled runtime summary |
| Painter has no artwork when stopped by a guard | Interrupt; do not fabricate a drawing |
| Critic returns invalid feedback | Allow correction within the same turn's budget |
| Critic returns CONTINUE | Start another round unless the cap or safety interruption applies |
| Critic returns valid STOP | Complete the run |
| 30 reviewed rounds | Complete the run even if Critic says CONTINUE |
| Exhausted timeout/retries, invalid review budget, cancellation or stalled refinement | Unsuccessful interruption/failure; keep committed evidence |

Painter guards include request, time, tool and primitive limits, five consecutive tool errors, three repeated/unchanged request-boundary images and two repetition-heavy responses. The Painter may hand off earlier to leave time and calls for Critic review. The 25% refinement pixel-change guard rejects overly broad changes; it is not an approval condition. Three consecutive revisits of previously reviewed image hashes with CONTINUE can interrupt stalled refinement. Valid STOP and the round cap have priority over this stall check.

<a name="examples-of-retries"></a>

<a name="73-examples-of-retries"></a>

<a name="53-examples-of-retries"></a>

### 6.3. Examples of retries

| Scenario | Result |
|---|---|
| Response arrives after 15s | One request, one attempt, continue immediately |
| First attempt times out; second replies in 30s | One request, two attempts, about 152s total (120 + 2 + 30) |
| Four attempts all time out | About 494s total (4 × 120 + 2 + 4 + 8); interrupt |
| Only 180s remain at the start of an allowed request | First attempt up to 120s, 2s wait, second attempt up to about 58s |
| Authentication or invalid request error | No automatic retry |
| User cancels | Stop the run unsuccessfully and preserve committed files |

**Which deadline wins?** The earliest remaining run, turn or logical request deadline always wins. The turn targets have 60 seconds of hard-deadline grace, still bounded by the overall run. A timeout during an in-flight call interrupts the entire run rather than automatically handing off. Only transient transport failures are retried; drawing tools and whole turns are never replayed. A provider's Retry-After can consume more of the budget. The watchdog is cooperative and cannot guarantee cancellation at the provider.

See [detailed workflow policies](docs/WORKFLOW.md) and [Critic review validation](docs/CRITIC.md).

---

<a name="configuration-and-timeouts"></a>

<a name="8-configuration-and-timeouts"></a>

<a name="6-configuration-and-timeouts"></a>

## 7. Configuration and timeouts

These are the values in [`.env.example`](.env.example), not required durations or call counts.

| Setting | Value |
|---|---:|
| `RUN_TIMEOUT_SECONDS` | 1800 (30 min) |
| `PAINTER_TURN_SECONDS` | 600 (10 min, hard deadline 660s) |
| `REFINEMENT_TURN_SECONDS` | 540 (9 min, hard deadline 600s) |
| `CRITIC_TURN_SECONDS` | 540 (9 min, hard deadline 600s) |
| `MODEL_REQUEST_SECONDS` | 510 |
| `MODEL_ATTEMPT_SECONDS` | 120 |
| `MAX_MODEL_RETRIES` | 3 additional retries |
| `MODEL_RETRY_BACKOFF_SECONDS` | 2 (then 4 and 8) |
| `MAX_LLM_CALLS` | 900 logical requests and separately 900 provider attempts |
| `MAX_PAINTER_CALLS` / `MAX_REFINEMENT_CALLS` / `MAX_CRITIC_CALLS` | 40 / 40 / 10 |
| `ENABLE_BATCH` | true |
| `MAX_PAINTER_TOOLS` | 80 per turn |
| `MAX_PAINTER_PRIMITIVES` / `MAX_REFINEMENT_PRIMITIVES` | 100 / 50 |
| `MAX_REFINEMENT_CHANGE` | 0.25 (25%) |

The request budget must cover all configured attempts, backoff and one second of margin (495s minimum with these settings). The configured turn and run budgets must each be at least the request budget. If the three per-agent call caps are omitted, native/Compose fallbacks are 12/8/5. Remaining time can still shorten any request or attempt.

Configuration precedence: CLI execution flags > exported environment > root `.env` > built-in defaults. See [all supported ranges and troubleshooting](docs/DEPLOYMENT.md#execution-settings).

---

<a name="example-artwork-and-observations"></a>

<a name="9-example-artwork-and-observations"></a>

<a name="7-example-artwork-and-observations"></a>

## 8. Example artwork and observations

Try this illustrative subject:

> A friendly blue robot portrait with yellow eyes, a curved smile, and a small antenna on a pale gray background.

Or choose from [12 example prompts](examples/prompts.md): four easy, four medium and four hard.

| Step | Possible behavior | Saved artifact |
|---|---|---|
| Painter, round 1 | Draw the robot's face and antenna | `round_001.png` |
| Critic, round 1 | Identify a weak smile and request improvement | `review_001.json` |
| Painter, round 2 | Refine the smile while preserving the eyes | `round_002.png` |
| Critic, round 2 | Evaluate the change and choose STOP or CONTINUE | `review_002.json` |

This illustrates a possible workflow, not recorded results. The actual model chooses the tools, feedback, number of rounds and scores. The second round occurs only if the Critic requests more work and the run can continue.

When evaluating your paintings, check whether the requested objects are recognizable, whether the feedback is specific and whether the next PNG actually applies that feedback without losing useful details. Note regressions and limitations as well as improvements. A higher Critic score alone is not proof of better artwork.

See the [evaluation guide](docs/EVALUATION.md).

---

<a name="artifacts-and-verification"></a>

<a name="10-artifacts-and-verification"></a>

<a name="8-artifacts-and-verification"></a>

## 9. Artifacts and verification

For a run with two reviewed rounds, the default storage looks like this:

```text
data/
  painter.sqlite3
  painter.run.lock
  runs/RUN_ID/
    round_001.png
    review_001.json
    round_002.png
    review_002.json
    conversation.log
    events.jsonl
    summary.json
```

Each finished Painter turn saves its original PNG. Each valid review is bound to the exact image hash. The conversation includes visible agent messages, tool calls/results and reviews, not private reasoning. Interrupted or failed runs can retain `partial.png`. The browser supports original PNG and terminal ZIP downloads.

Verify a completed run offline, replacing `RUN_ID` with its ID:

```bash
docker compose exec backend python -m app.verify_run /app/data/runs/RUN_ID --require-current-source
```

Add `--require-assignment` for the strict reference-model, endpoint, dependency and provenance checks. This flag rejects alternate models. To validate a matching reference-model run through the local HTTP API:

```bash
docker compose exec backend python -m app.validate_backend --run-id RUN_ID
```

For native execution, run `uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source` or `uv run --locked python -m app.validate_backend --run-id RUN_ID` from `backend/` with the API running for the HTTP check. Use your actual output directory if customized. These read-only checks make no provider calls; they verify consistency, not artistic quality or upstream authenticity.

See [data model](docs/DATA_MODEL.md) and [verification guide](docs/BACKEND_VALIDATION.md).

---

<a name="model-and-agent-diagnostics"></a>

<a name="11-model-and-agent-diagnostics"></a>

<a name="9-model-and-agent-diagnostics"></a>

## 10. Model and agent diagnostics

Run inside the started Docker backend:

| Purpose | Command |
|---|---|
| DNS/TCP/TLS and model metadata | `docker compose exec backend python -m app.connectivity` |
| Text inference and retries | `docker compose exec backend python -m app.probe` |
| Actual image understanding | `docker compose exec backend python -m app.vision_probe` |
| Painter only | `docker compose exec backend python -m app.painter_demo --subject "A friendly blue robot portrait"` |
| Critic only | `docker compose exec backend python -m app.critic_demo --image /app/data/runs/RUN_ID/round_001.png --subject "ACTUAL SUBJECT"` |

For native execution, replace `docker compose exec backend python` with `uv run --locked python` from `backend/` and use host-visible image paths. The demos save under `data/painter-demos/` and `data/critic-demos/`. Only the connectivity check avoids inference. A successful metadata response does not prove model inference, vision or tool support. Use one experiment at a time. See [backend diagnostics](backend/README.md#other-executable-modules).

---

<a name="development-and-testing"></a>

<a name="12-development-and-testing"></a>

<a name="10-development-and-testing"></a>

## 11. Development and testing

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

CI tests native ADK behavior using offline model fixtures, canvas operations, persistence, HTTP/SSE, browser behavior, Compose, locked dependencies and artifact integrity. CI never calls Lehmus. The pinned ADK version may print a LoopAgent deprecation warning but supports the native mechanism.

See [testing](docs/TESTING.md) and [development](docs/DEVELOPMENT.md).

---

<a name="repository-guide"></a>

<a name="13-repository-guide"></a>

<a name="11-repository-guide"></a>

## 12. Repository guide

| Area | Detailed guide |
|---|---|
| Backend runtime and CLI | [backend](backend/README.md) |
| Domain and application | [domain](backend/app/domain/README.md) · [application](backend/app/application/README.md) |
| Agents, prompts and workflow | [agents](backend/app/infrastructure/agents/README.md) · [prompts](backend/prompts/README.md) · [workflow](docs/WORKFLOW.md) |
| Canvas and vision | [canvas](backend/app/infrastructure/canvas/README.md) · [tools](docs/CANVAS.md) · [vision](docs/VISION.md) |
| Database and files | [persistence](backend/app/infrastructure/persistence/README.md) · [data model](docs/DATA_MODEL.md) |
| HTTP and streaming | [API module](backend/app/presentation/api/README.md) · [API reference](docs/API.md) |
| Browser | [frontend](frontend/README.md) · [frontend behavior](docs/FRONTEND.md) |
| Tests and operations | [tests](backend/tests/README.md) · [scripts](scripts/README.md) · [deployment](docs/DEPLOYMENT.md) |
| Example prompts and evaluation | [12 prompts](examples/prompts.md) · [evaluation](docs/EVALUATION.md) |
| Design and reference | [architecture](docs/ARCHITECTURE.md) · [ADRs](docs/decisions/README.md) · [all documentation](docs/README.md) |

---

<a name="license"></a>

<a name="14-license"></a>

<a name="12-license"></a>

## 13. License

[MIT](LICENSE).
