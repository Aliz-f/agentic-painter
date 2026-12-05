# Changelog

Phase-based history. Entries on a pending branch describe proposed changes, not merged releases. GitHub merge state is authoritative.

```mermaid
flowchart LR
  A[Phase 00 baseline merged] --> B[Phase 01 merged]
  B --> C[Phase 02 foundation in review]
```

## Phase 02 — foundation (pending review/merge)
- Add backend project configuration (uv 0.10.0, Python 3.11, required course pins), Ruff/pytest, safe configuration, ADK model factory, text probe and offline tests.
- Add backend CI and reproducible dependency export workflow; actual resolution and live provider result require verification.
- [Foundation instructions](docs/FOUNDATION.md).

## Phase 01 — architecture freeze (merged 2026-12-05)
- [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2), squash merge daf6ac020e55e2f8c34e6c8c971ea37137eebb71; CI passed.
- Added project handoff, ADR index and decision records, changelog, session recovery process.
- Chose uv, a committed lock and generated pip-compatible requirements export policy; Ruff lint/format.
- Updated requirements, architecture, development, roadmap and testing documentation and expanded documentation CI checks.
- No runtime functionality, dependency resolution, live model results or deployment claimed.

## Phase 00 — specification (merged 2026-12-05)
- [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1), squash merge 067d87f498ae663df46c496fdb938fe68774ca63.
- Defined course and local application requirements, architecture, agent roles, API, data model, tests, roadmap, Git conventions and low-Codex strategy.
- Added documentation checker, PR template, repository AGENTS.md and ignore rules.
- [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427).
