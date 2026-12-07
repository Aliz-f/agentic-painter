# ADR-007: Trunk-based development and CI/CD

Status: accepted. Date: 2026-12-05.

## Context and decision
Short-lived branches from latest main; conventional commits; reviewed PRs, CI and squash merge. Hosted CI offline with mocks; continuous delivery is local builds/export. Technical documentation and changelog are updated as appropriate.

## Alternatives considered
Direct pushes (weak review); permanent develop branch (overhead); automated production deployment (out of scope); unfocused refactors (review overhead).

## Consequences and validation
Reviewable incremental work and context recovery. Branch protection not configured; manually enforce checks until available.

```mermaid
flowchart LR
  M[main] --> B[Topic branch]
  B --> P[Pull request]
  P --> C[CI and review]
  C --> M
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
