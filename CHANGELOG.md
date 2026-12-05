# Changelog

Phase-based history. Entries on a pending branch describe proposed changes, not merged releases. GitHub merge state is authoritative.

```mermaid
flowchart LR
  A[Phase 00 baseline merged] --> B[Phase 01 freeze candidate]
  B --> C[Phase 02 foundation next]
```

## Phase 01 — architecture freeze candidate (pending PR approval/merge)
- Added project handoff, ADR index and decision records, changelog, session recovery process.
- Chose uv, committed lock and generated pip-compatible requirements export; Ruff lint/format.
- Updated requirements, architecture, development, roadmap and testing documentation and expanded documentation CI checks.
- No runtime functionality, dependency resolution, live model results or deployment claimed.

## Phase 00 — specification (merged 2026-12-05)
- [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1), squash merge 067d87f498ae663df46c496fdb938fe68774ca63.
- Defined course and local application requirements, architecture, agent roles, API, data model, tests, roadmap, Git conventions and low-Codex strategy.
- Added documentation checker, PR template, repository AGENTS.md and ignore rules.
- [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427).
