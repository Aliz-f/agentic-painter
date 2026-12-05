# Agentic Painter

A multimodal multi-agent AI painting studio built with Google ADK, featuring autonomous Painter–Critic collaboration, iterative visual refinement, real-time monitoring, and local Docker deployment.

**Status:** Architecture v1.0 frozen; Phase 02 foundation in review. See [current project state](docs/PROJECT_STATE.md) for verified progress and next actions. Core painting workflow and real model results are not available yet.

```mermaid
flowchart LR
  U[CLI or local web] --> A[Shared application service]
  A --> P[ADK Painter]
  P --> X[200x200 PNG]
  X --> C[ADK Critic]
  C -->|Feedback| P
  C -->|Stop or cap| O[Images and logs]
```

## Design baseline
Python, Google ADK 2.14.1, LiteLLM 1.109.1, Gemma 4 through Lehmus AI, Pillow, FastAPI, SQLite, React/TypeScript/Vite, Figma design and local Docker Compose. Python dependencies are managed by uv; Ruff handles linting and formatting. No Nginx or production infrastructure.

Default subject: stylized northern lights over a snowy Finnish landscape with a moon, mountains, pine trees and a partially frozen lake.

## Documentation
- [Backend foundation and local probe](docs/FOUNDATION.md)
- [Project state / handoff](docs/PROJECT_STATE.md)
- [Architecture decisions](docs/decisions/README.md)
- [Changelog](CHANGELOG.md)
- [Specification](docs/SPEC.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Agent design](docs/AGENTS.md)
- [API](docs/API.md)
- [Data model](docs/DATA_MODEL.md)
- [Testing](docs/TESTING.md)
- [Roadmap](docs/ROADMAP.md)
- [Development workflow](docs/DEVELOPMENT.md)

Planning checks: run `python3 scripts/check_docs.py`. From Phase 02, the backend uses `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest` from `backend/`. A generated, committed `backend/requirements.txt` will preserve the course's exact pins for pip-compatible submission. Runtime installation and execution instructions, real images, conversation and observations will be added after implementation and validation. Lehmus access requires university network/VPN. Keep the key in local environment only.

## Current executable diagnostic
Use uv >=0.10.0,<1.0 (CI checks 0.10.0 and 0.13.13), copy `.env.example` to `.env` if it does not exist, and set your Lehmus key locally. Existing .env files need MODEL_ID and API_BASE from .env.example added without overwriting the key. Both provider values are configurable; keep the course defaults for assignment runs. Connect to university network/VPN. From `backend/`, run `uv sync --locked` followed by `uv run --locked python -m app.probe`. See [foundation instructions](docs/FOUNDATION.md). This is a text-only diagnostic, not the painting application.
