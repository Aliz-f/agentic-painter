# Agentic Painter

A local, multimodal AI painting studio built with Google ADK. Two autonomous agents collaborate on a persistent 200 × 200 pixel canvas: a Painter draws with generic tools, and a Critic sees the actual image, evaluates it and returns actionable feedback. A native ADK loop repeats this process until the Critic approves the artwork or 30 rounds are reached.

Use the command line for a complete standalone workflow, or the browser studio for live activity, history, reviews, comparison and image/ZIP downloads. All artwork and execution records are stored locally.

## Contents

- [Features and architecture](#features-and-architecture)
- [Requirements and configuration](#requirements-and-configuration)
- [Run with Docker Compose](#run-with-docker-compose)
- [Run the CLI](#run-the-cli)
- [Run the web application without Docker](#run-the-web-application-without-docker)
- [Model and agent diagnostics](#model-and-agent-diagnostics)
- [Configuration and timeouts](#configuration-and-timeouts)
- [Example artwork and observations](#example-artwork-and-observations)
- [Artifacts and verification](#artifacts-and-verification)
- [Development and testing](#development-and-testing)
- [Repository guide](#repository-guide)

## Features and architecture

- Distinct ADK `LlmAgent` instances, shared configured multimodal model, and a single native `LoopAgent` with `max_iterations=30`.
- Real image input to both agents, fresh before Painter requests and frozen from the saved round for Critic requests.
- Fourteen drawing primitives and one atomic batch tool; opacity, curves, gradients, patterns, outlines and soft brushes.
- Structured Critic feedback and image-bound reviews, with native Critic-only early exit.
- Persistent PNGs, full visible conversation and tool activity, execution metrics and local SQLite history.
- Bounded retries, timeout budgets, recovery and explicit unsuccessful interruption handling.
- FastAPI REST/SSE and a React/TypeScript interface, with local-only deployment.

```mermaid
flowchart LR
  U[CLI or web studio] --> S[Shared run service]
  S --> L[Native ADK LoopAgent]
  L --> P[Painter LlmAgent]
  P -->|Drawing tools| X[200 x 200 RGB canvas]
  X -->|Frozen PNG| C[Critic LlmAgent]
  C -->|CONTINUE and feedback| P
  C -->|STOP or round 30| E[Completed run]
  X --> D[(SQLite and local files)]
  E --> D
  D --> W[History and exports]
```

### Design decisions

**Generator–Critic (Evaluator–Optimizer).** The Painter specializes in creating visual content; the independent Critic specializes in examining pixels and proposing improvements. Separating generation from evaluation creates a feedback loop and allows the Critic to decide when the drawing is sufficiently complete. ADK manages the turns: Python consumes a single Runner event stream and saves results, rather than manually calling agents in a loop.

**Tools instead of generated image code.** A deterministic Pillow engine rasterizes validated parameters. Lines, rectangles, ellipses and polygons build shapes; gradients, soft brushes and curves add shading and detail; patterns and points draw many pixels at once. Atomic batching reduces interaction overhead and prevents partially applied invalid batches. No subject-specific drawing routine is necessary. A tool request is selected by the Painter, not a hardcoded image plan.

**Actual vision.** Before each model request, an inline `image/png` part carries the current canvas (Painter) or the exact saved round PNG (Critic). The Critic cannot draw. Its validated review tool records strengths, issues, concrete suggestions and a decision; STOP requests native ADK loop exit only after the review is recorded. CONTINUE makes the feedback available to the next Painter turn.

**Local modular monolith.** The CLI and web backend share the same engine, not separate orchestrators. SQLite stores durable metadata and events, the filesystem stores original images and logs, and SSE streams committed activity. Two containers are sufficient for the web studio; no separate database server, message broker or reverse proxy is required.

See [architecture](docs/ARCHITECTURE.md), [agent design](docs/AGENTS.md) and [drawing tools](docs/CANVAS.md).

## Requirements and configuration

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

Clone the repository and create an ignored configuration file:

```bash
git clone https://github.com/Aliz-f/agentic-painter.git
cd agentic-painter
test -f .env || cp .env.example .env
```

Edit `.env` locally. The default configuration uses the Gemma 4 31B multimodal model on Lehmus:

```dotenv
MODEL_ID=openai/jwwqblcgkizlhxjjbkcp
API_BASE=https://api.lehmus-ai.oulu.fi/v1
LEHMUS_API_KEY=
```

Fill the blank key with a valid credential. The `openai/` prefix selects LiteLLM's OpenAI-compatible chat-completions adapter. Both agents share the configured model and endpoint. A different compatible model can be configured locally if it supports **both image input and tool calling**; its quality, latency and availability must be checked independently. The reference model remains the default. Never commit or publish credentials; revoke or replace any exposed key.

Configuration precedence: explicit CLI flags for execution limits > exported environment > root `.env` > built-in execution defaults. The provider key is required only for inference; the web application can read existing history without it. Connect to the university network or VPN when using the default Lehmus endpoint.

## Run with Docker Compose

Recommended for the complete browser application. From the repository root:

```bash
sh scripts/start.sh
docker compose ps
```

Open **http://127.0.0.1:5173**. The script creates the data directory, uses host UID/GID defaults and starts both containers with health checks. The browser only communicates with the local frontend proxy; the backend port is internal. Enter a subject and start a run. Observe saved rounds and reviews in the studio, compare images, and export the original evidence bundle.

```bash
curl -fsS http://127.0.0.1:5173/api/health
docker compose logs -f backend
docker compose down
```

Stopping containers preserves the host `data/` directory. Stop any active run before applying settings and run `sh scripts/start.sh` again to rebuild/recreate the services. A restart alone does not reload environment changes. Health checks verify local readiness, not remote model access.

Run the complete painting CLI in the same container environment, with no other active run:

```bash
docker compose run --rm --no-deps backend python -m app.main --subject "A red circle on a blue background"
```

This starts real inference. The same store lock prevents simultaneous CLI/web painting in the same store. See [deployment and troubleshooting](docs/DEPLOYMENT.md) for bind mounts, permissions and native-network fallback.

## Run the CLI

The native CLI does not require Docker, Node.js or a running web server. Use a Linux/POSIX local filesystem for the shared store lock.

### Option A — uv (recommended)

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run from the repository root:

```bash
uv python install 3.11
cd backend
uv sync --locked
uv run --locked python -m app.main --help
uv run --locked python -m app.main --subject "A red circle on a blue background"
```

### Option B — Python virtual environment and pip

```bash
cd backend
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c "import google.adk; print(google.adk.__version__)"
python -m app.main --subject "A red circle on a blue background"
```

The expected ADK version is 2.14.1. The committed [runtime requirements](backend/requirements.txt) include the exact ADK and LiteLLM pins and their resolved runtime dependencies. Use `uv.lock` for reproducible development. Do not mix the pip and uv environments unintentionally.

### Subjects and optional settings

```bash
uv run --locked python -m app.main
uv run --locked python -m app.main --subject "A mountain landscape at sunset" --style "Flat geometric illustration"
uv run --locked python -m app.main --subject "A red circle on a blue background" --no-batch
```

Without `--subject`, the CLI draws:

> A stylized winter landscape with green northern lights across a dark blue night sky, a moon, snow-covered mountains, pine trees and a partially frozen lake reflecting the aurora.

Every normal round is Painter followed by Critic. The run is successful only on a validated Critic STOP or 30 completed rounds. Time/call limits and cancellation can interrupt a run, and are explicitly not successful completion. The CLI prints the terminal reason and artifact directory and returns a nonzero exit code for unsuccessful runs. See the [complete CLI options](backend/README.md#cli-reference).

## Run the web application without Docker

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
  -d '{"subject":"A red circle on a blue background"}'
curl -fsS http://127.0.0.1:8000/api/v1/runs
curl -N http://127.0.0.1:8000/api/v1/runs/RUN_ID/events
```

Replace `RUN_ID` with the returned run identifier. See the [API reference](docs/API.md) and [frontend guide](frontend/README.md) for all operations.

## Model and agent diagnostics

These commands are independent diagnostic entry points. Run from `backend/` with the configured environment. Only the metadata connectivity check and verifiers avoid inference; the others can consume model quota.

| Purpose | Command |
|---|---|
| DNS/TCP/TLS and authenticated metadata | `uv run --locked python -m app.connectivity` |
| Text response and retry behavior | `uv run --locked python -m app.probe` |
| Randomized image understanding | `uv run --locked python -m app.vision_probe` |
| Autonomous single-agent drawing | `uv run --locked python -m app.painter_demo --subject "A red circle on a blue background"` |
| Independent visual review | `uv run --locked python -m app.critic_demo --image ../examples/robot-portrait/round_001.png --subject "A friendly blue robot portrait"` |

For the standalone Critic, use the actual subject of the image for a meaningful assessment. The Painter demo writes under `data/painter-demos/`; the Critic demo under `data/critic-demos/`. These are isolated diagnostics, not the full iterative workflow. For Docker, use the equivalent `docker compose exec backend python -m app.<module>` command and container-visible image paths. Use `--help` on CLI/demo entry points to inspect their supported parameters.

The text probe asks for Paris and uses the same bounded retry transport as the complete painting workflow. The vision probe verifies a randomized actual PNG. Metadata access does not establish inference access, and text success alone does not establish image or tool capability. A provider with an unsupported `/models` endpoint may fail metadata checks while inference remains available. Run diagnostics sequentially and investigate safe failure information rather than repeatedly restarting runs.

## Configuration and timeouts

All durations are seconds. The committed `.env.example` explicitly sets the following operational profile:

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

If per-agent call caps are omitted, native/Compose fallbacks are 12/8/5. These are ceilings, not required numbers of calls. Turn targets have an additional 60-second hard-deadline grace, bounded by the overall run deadline. Four full attempts plus 2/4/8-second waits take 494 seconds, within the 510-second logical request deadline. Remaining turn/run time, provider-directed retry delay, cancellation and call limits may stop retries earlier. Only the failed transport request is retried, not prior drawing tools or agent turns. Authentication and malformed-request errors do not retry automatically.

See [all settings and supported ranges](docs/DEPLOYMENT.md#execution-settings) and [workflow policies](docs/WORKFLOW.md).

## Example artwork and observations

The repository includes an original, completed two-round robot portrait run using the configured Gemma 4 model. The exact subject was:

> A friendly blue robot portrait centered on a pale gray background, with a rounded square head, two glowing yellow eyes, a small top antenna, a smiling mouth, circular ear bolts, darker blue panel lines, metallic highlights, and a soft shadow.

| Round 1 | Round 2 |
|---|---|
| ![Robot portrait, first round](examples/robot-portrait/round_001.png) | ![Robot portrait, second round](examples/robot-portrait/round_002.png) |
| Critic: CONTINUE, 6/10 | Critic: STOP, 10/10 |

The first round established a recognizable robot with yellow eyes, blue head, ear bolts, panel lines and shading. Its smile was small and thin, blending into a horizontal panel line, and the antenna stem was visually weak. The Critic requested a thicker curved smile and a clearer antenna. In the next round the Painter used a line and an arc, making both features more prominent without broadly repainting the head or losing the eyes and highlights.

The recorded run took 89.582 seconds, with nine prepared model requests, two reviewed rounds, five successful drawing tool invocations and 20 committed primitives. The final refinement changed 272 significantly different pixels (0.68% of the canvas). The changes are visible but modest: the portrait remains a stylized, simple geometric drawing, and the score of 10 is the Critic's subjective judgment, not an objective guarantee of perfection.

The [original example](examples/robot-portrait/README.md) includes all saved PNGs, both reviews, full visible conversation, event trace and summary. It was generated with an earlier source revision and predates some current provenance fields; the original records are preserved unchanged. It passes internal verification but does not establish a fresh run of the current code. Earlier recorded experiments ranged from a simple one-round red circle (16.836 seconds) to a ten-round Japanese garden (1230.836 seconds). Complex outputs sometimes regressed or received optimistic scores; interrupted runs remained explicitly unsuccessful. Those other originals are not bundled here. See [examples and evaluation](docs/EVALUATION.md) for the recorded measurements, repeatable prompts and limitations.

## Artifacts and verification

A complete run is stored in `data/runs/<run_id>/`:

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

Verify the included example offline, from `backend/`:

```bash
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

Verify a newly generated completed run:

```bash
uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source
```

For the configured reference Lehmus model, additionally use the existing `--require-assignment` strict configuration flag. It checks recorded reference model ID, endpoint, lock hash, Python and pinned package versions. An alternate model does not pass that reference configuration check. The flag is not necessary for ordinary internal verification.

With the native API running, validate its HTTP artifacts, events, conversation and metrics:

```bash
uv run --locked python -m app.validate_backend --run-id RUN_ID
```

This strict HTTP validator requires the reference model configuration and current source. Docker equivalents:

```bash
docker compose exec backend python -m app.verify_run /app/data/runs/RUN_ID --require-current-source --require-assignment
docker compose exec backend python -m app.validate_backend --run-id RUN_ID
```

These checks make no provider calls and do not modify a run. They check internal consistency, not upstream authenticity or artistic quality. See [artifact storage](docs/DATA_MODEL.md) and [verification guide](docs/BACKEND_VALIDATION.md).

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

CI tests locked dependencies, deterministic ADK workflows, tool/canvas contracts, persistence and recovery, API and SSE, browser behavior, Compose and the preserved example. CI never calls Lehmus. ADK 2.14.1 may print a LoopAgent deprecation warning; the pinned version supports the native mechanism used here. See [testing](docs/TESTING.md) and [development guide](docs/DEVELOPMENT.md).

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
| Examples and analysis | [examples](examples/README.md), [evaluation](docs/EVALUATION.md) |
| Technical reference | [documentation index](docs/README.md), [architecture decisions](docs/decisions/README.md) |

## License

[MIT](LICENSE).
