# ADR-008: uv dependency management and Ruff quality gates

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
Python 3.11 baseline. backend/pyproject.toml defines exact course pins and dependency groups; commit uv.lock and generated runtime-only requirements.txt. Use uv sync --locked and Ruff lint/format in local development and CI; Docker consumes runtime dependencies from same lock. Phase 02 permits uv >=0.10.0,<1.0 locally, with 0.10.0 as the canonical lock/export and initial Docker version; CI also tests 0.13.13 to support the owner's installed version.

## Alternatives considered
pip-only with manually maintained requirements (drift); Poetry/Pipenv (user prefers uv); Black plus isort plus separate lint tool (redundant tooling).

## Consequences and validation
Reproducible environments and consistent quality with minimal tools; pip export retained for grader. Lock/version compatibility not validated until Phase 02.

```mermaid
flowchart LR
  P[pyproject.toml] --> U[uv.lock]
  U --> E[requirements.txt]
  U --> S[Locked env]
  S --> R[Ruff and pytest]
  U --> D[Docker runtime]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
