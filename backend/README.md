# Backend

The Python backend contains the complete native ADK workflow, independent command-line tools, local persistence, and FastAPI REST/SSE interface. The browser is optional. Runtime requirements are Python ≥3.11, ADK 2.14.1, LiteLLM 1.109.1, Pillow, FastAPI, Uvicorn, Pydantic, python-dotenv, HTTPX and OpenAI SDK; exact versions are resolved in `uv.lock` and exported to `requirements.txt`.

## Setup

From repository root, copy `.env.example` to `.env` only if it does not exist. Keep the provider key private. Both agents use `MODEL_ID`, `API_BASE` and `LEHMUS_API_KEY`. The example uses Gemma 4 31B at the Lehmus endpoint; connect to campus/VPN before inference. Alternate models must support image input and tool calling. See [configuration](../docs/DEPLOYMENT.md#execution-settings).

From this directory:

```bash
uv sync --locked
uv run --locked python -m app.main --help
uv run --locked python -m app.main --subject "A red circle on a blue background"
```

For a pip runtime environment, use `python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install -r requirements.txt` and `python -m app.main`. Native execution uses a POSIX local file lock. Docker commands are in the [root guide](../README.md#run-with-docker-compose).

## CLI reference

`python -m app.main` accepts:

| Flag | Purpose / corresponding environment setting |
|---|---|
| `--subject` | Nonblank subject (1–2000 characters); default northern-lights landscape |
| `--style` | Optional style text, up to 1000 characters |
| `--output-dir` | Run root, default `../data/runs` |
| `--max-llm-calls` | `MAX_LLM_CALLS` |
| `--timeout` | `RUN_TIMEOUT_SECONDS` |
| `--painter-calls` | `MAX_PAINTER_CALLS` |
| `--refinement-calls` | `MAX_REFINEMENT_CALLS` |
| `--critic-calls` | `MAX_CRITIC_CALLS` |
| `--painter-seconds` | `PAINTER_TURN_SECONDS` |
| `--refinement-seconds` | `REFINEMENT_TURN_SECONDS` |
| `--critic-seconds` | `CRITIC_TURN_SECONDS` |
| `--model-request-seconds` | `MODEL_REQUEST_SECONDS` |
| `--model-attempt-seconds` | `MODEL_ATTEMPT_SECONDS` |
| `--model-retries` | `MAX_MODEL_RETRIES` |
| `--retry-backoff-seconds` | `MODEL_RETRY_BACKOFF_SECONDS` |
| `--batch` / `--no-batch` | `ENABLE_BATCH` |
| `--painter-tools` | `MAX_PAINTER_TOOLS` |
| `--painter-primitives` | `MAX_PAINTER_PRIMITIVES` |
| `--refinement-primitives` | `MAX_REFINEMENT_PRIMITIVES` |
| `--refinement-change` | `MAX_REFINEMENT_CHANGE` |

CLI overrides take precedence over exported variables and the root environment file. Durations are seconds. Coordinated deadline validation still applies to overrides. Call/round/time guards are not successful exits; only Critic approval or 30 completed rounds are. Exit 0 means successful completion, 2 invalid request/configuration, 1 unsuccessful execution/conflicting active run, and 130 keyboard interruption. Read the resulting summary and terminal reason.

## Other executable modules

Run with `uv run --locked python -m app.<module>` (or `python -m app.<module>` in the pip environment).

| Module | Command/behavior |
|---|---|
| `connectivity` | Checks direct DNS, TCP, certificate-verified TLS and authenticated GET /models. No completion. |
| `probe` | Real text-only ADK probe; expects Paris; shares the production retry policy. |
| `vision_probe` | Real randomized 200×200 PNG recognition through ADK. |
| `painter_demo` | `--subject TEXT`; standalone drawing; `--help` lists its independent budgets and snapshots. |
| `critic_demo` | `--image PATH --subject TEXT`; standalone structured review, does not mutate the image. |
| `verify_run` | `RUN_DIRECTORY [--require-current-source] [--require-assignment]`; offline completed-bundle verification. |
| `validate_backend` | `--run-id RUN_ID [--port 8000]`; read-only strict HTTP validation of a completed current-source reference-model run. |

Standalone demos and vision probe have their own diagnostic budgets; they are not the complete painting workflow. The text, image and agent diagnostics use real inference; CI only uses offline fixtures and a local test HTTP adapter.

## REST service

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Visit http://127.0.0.1:8000/docs. One worker and one active run per store. The API owns its background task independently of a browser connection; reads work without a configured key. For the frontend proxy and Compose see [deployment](../docs/DEPLOYMENT.md). Full endpoint contract: [API](../docs/API.md).

## Module map

```mermaid
flowchart TD
  CLI[app.main] --> A[application]
  API[presentation.api] --> A
  A --> D[domain]
  A --> W[infrastructure.agents]
  W --> C[infrastructure.canvas]
  A --> P[infrastructure.persistence]
  W --> P
```

| Module/package | Responsibility |
|---|---|
| `app/config.py` | Secret-safe provider settings, 17 public execution controls and coordinated validation |
| `app/main.py` | CLI parsing, shared run service, exit status and progress |
| [domain](app/domain/README.md) | Framework-independent RunRequest/RunResult and immutable round cap |
| [application](app/application/README.md) | Run reservation, task ownership, metrics, use-case interfaces |
| [agents](app/infrastructure/agents/README.md) | Model factory, Painter/Critic, native loop, image context, drawing policy, reliability, journal and evidence |
| [canvas](app/infrastructure/canvas/README.md) | Pillow engine, geometry, effects, atomic tools and argument validation |
| [persistence](app/infrastructure/persistence/README.md) | SQLite canonical records, file durability, recovery and ZIP exports |
| [presentation/api](app/presentation/api/README.md) | Local FastAPI, validated request/response contract and ordered SSE |
| [prompts](prompts/README.md) | Distinct Painter/Critic role instructions |
| [tests](tests/README.md) | Offline unit, integration, provider-adapter, process and artifact validation |

## Development

```bash
uv lock --check
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

Use uv 0.10.0 for the canonical requirements export:

```bash
uv export --locked --format requirements-txt --no-dev --no-emit-project --no-hashes --no-header --output-file requirements.txt
```

Do not hand-edit the generated export. Keep the ADK/LiteLLM pins unchanged. A successful offline test run does not establish real provider availability. See [testing](../docs/TESTING.md), [development](../docs/DEVELOPMENT.md) and [evaluation](../docs/EVALUATION.md).
