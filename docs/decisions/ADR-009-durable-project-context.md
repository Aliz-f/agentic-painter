# ADR-009: Repository as durable project context

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
Keep project state, roadmap, changelog, ADRs, spec and root AGENTS.md in version control. New sessions reconcile against GitHub main, open PRs and CI. Load context progressively. All authored project docs include Mermaid diagrams.

## Alternatives considered
Rely on chat history (context loss); repeated whole-repo scans (Codex usage); unversioned external notes (drift).

## Consequences and validation
Portable handoff and less repeated context. State must be maintained; repository never guarantees access in a new chat, especially while private.

```mermaid
flowchart LR
  P[Phase PR] --> S[State and changelog]
  P --> A[ADRs and specs]
  S --> N[New session]
  A --> N
  G[GitHub PR and CI] --> N
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
