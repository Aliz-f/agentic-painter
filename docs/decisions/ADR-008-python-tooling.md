# ADR-008: uv dependency management and Ruff quality gates

Status: accepted. Date: 2026-12-05.

## Context and decision
Python 3.11 baseline. backend/pyproject.toml defines exact runtime pins and dependency groups; commit uv.lock and generated runtime-only requirements.txt. Use uv sync --locked and Ruff lint/format in local development and CI; Docker consumes runtime dependencies from same lock. Use uv >=0.10.0,<1.0, with 0.10.0 as the canonical requirements export version. CI also tests 0.13.13; Docker uses 0.13.13.

## Alternatives considered
pip-only with manually maintained requirements (drift); Poetry/Pipenv (one tooling workflow preferred); Black plus isort plus separate lint tool (redundant tooling).

## Consequences and validation
Reproducible environments and consistent quality with minimal tools; pip export retained for portable runtime installation. CI validates lock and export consistency.

```mermaid
flowchart LR
  P[pyproject.toml] --> U[uv.lock]
  U --> E[requirements.txt]
  U --> S[Locked env]
  S --> R[Ruff and pytest]
  U --> D[Docker runtime]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
