# Backend

**The Python engine behind Agentic Painter.** The CLI and web API share the native ADK workflow, drawing tools and local storage. You can use the backend without a browser.

## Contents

[1. Setup](#1-setup) · [2. CLI reference](#2-cli-reference) · [3. Other executable modules](#3-other-executable-modules) · [4. REST service](#4-rest-service) · [5. Module map](#5-module-map) · [6. Development](#6-development)

---

<a name="setup"></a>

## 1. Setup

Python 3.11+ is required. Google ADK is pinned to 2.14.1 and LiteLLM to 1.109.1. Pillow, FastAPI, Uvicorn, Pydantic, python-dotenv, HTTPX and the OpenAI SDK are also locked in `uv.lock` and exported to `requirements.txt`.

### 1.1. Configure the model

From the repository root, copy `.env.example` to `.env` only if it does not exist. Set `MODEL_ID`, `API_BASE` and `LEHMUS_API_KEY`. Both agents use the same model. The reference is Gemma 4 31B on Lehmus; connect to campus or VPN. Other models must support image input and tool calling. Keep your key private.

### 1.2. Choose how to run

> [!TIP]
> [Docker Compose](../README.md#run-with-docker-compose) is the recommended way to use the full studio. The commands below are for native terminal use instead.

From `backend/` with uv:

```bash
uv sync --locked
uv run --locked python -m app.main --help
uv run --locked python -m app.main --subject "A red circle on a blue background"
```

For pip instead, use `python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install -r requirements.txt` and `python -m app.main`. Native execution needs a local POSIX filesystem for the run lock.

See [configuration](../docs/DEPLOYMENT.md#execution-settings).

---

<a name="cli-reference"></a>

## 2. CLI reference

`python -m app.main` accepts the following flags.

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

CLI flags override exported variables and the root environment file. Durations are seconds. The settings must satisfy the related request, turn and run deadline rules.

| Exit code | Meaning |
|---|---|
| 0 | Critic approved or 30 rounds completed |
| 2 | Invalid request or configuration |
| 1 | Unsuccessful execution or another active run |
| 130 | Keyboard interruption |

A call or time limit is not successful completion. Check the saved summary and terminal reason.

---

<a name="other-executable-modules"></a>

## 3. Other executable modules

Run each module with `uv run --locked python -m app.<module>` (or `python -m app.<module>` in the pip environment).

| Module | Command/behavior |
|---|---|
| `connectivity` | Checks direct DNS, TCP, certificate-verified TLS and authenticated GET /models. No completion. |
| `probe` | Real text-only ADK probe; expects Paris; shares the production retry policy. |
| `vision_probe` | Real randomized 200×200 PNG recognition through ADK. |
| `painter_demo` | `--subject TEXT`; standalone drawing; `--help` lists its independent budgets and snapshots. |
| `critic_demo` | `--image PATH --subject TEXT`; standalone structured review, does not mutate the image. |
| `verify_run` | `RUN_DIRECTORY [--require-current-source] [--require-assignment]`; offline completed-bundle verification. |
| `validate_backend` | `--run-id RUN_ID [--port 8000]`; read-only strict HTTP validation of a completed current-source reference-model run. |

The demos and vision probe have their own limits. They do not execute the full two-agent loop. The text, image and agent diagnostics use real inference; CI uses offline fixtures and a local test HTTP adapter.

---

<a name="rest-service"></a>

## 4. REST service

Start the local API from `backend/`:

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Open http://127.0.0.1:8000/docs. Use one worker and one active run per store. The API owns the painting task even if the browser disconnects. History reads work without a configured key.

See [deployment](../docs/DEPLOYMENT.md) and [API endpoints](../docs/API.md).

---

<a name="module-map"></a>

## 5. Module map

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
| `app/config.py` | Provider settings, 17 execution controls and validation |
| `app/main.py` | CLI parsing, shared run service, exit status and progress |
| [domain](app/domain/README.md) | RunRequest, RunResult and fixed round cap |
| [application](app/application/README.md) | Run reservation, task ownership, metrics, use-case interfaces |
| [agents](app/infrastructure/agents/README.md) | Model factory, Painter/Critic, native loop, image context, drawing policy, reliability, journal and evidence |
| [canvas](app/infrastructure/canvas/README.md) | Pillow engine, geometry, effects, atomic tools and argument validation |
| [persistence](app/infrastructure/persistence/README.md) | SQLite records, original files, recovery and ZIP export |
| [presentation/api](app/presentation/api/README.md) | Local FastAPI, validated request/response contract and ordered SSE |
| [prompts](prompts/README.md) | Distinct Painter/Critic role instructions |
| [tests](tests/README.md) | Offline unit, integration, provider-adapter, process and artifact validation |

---

<a name="development"></a>

## 6. Development

### 6.1. Check and test

```bash
uv lock --check
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

### 6.2. Export dependencies

Use uv 0.10.0 for the canonical requirements export:

```bash
uv export --locked --format requirements-txt --no-dev --no-emit-project --no-hashes --no-header --output-file requirements.txt
```

Do not edit the generated requirements by hand or change the ADK/LiteLLM pins. Offline tests do not prove that the real model provider is available.

See [testing](../docs/TESTING.md), [development](../docs/DEVELOPMENT.md) and [evaluation](../docs/EVALUATION.md).
