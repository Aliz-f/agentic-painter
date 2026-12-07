# ADR-009: Maintain technical documentation with source

Status: accepted. Date: 2026-12-05.

## Context and decision

Keep user guides, component READMEs, architecture, API contracts, testing instructions, changelog and ADRs with the source. Treat current code and verified CI as the source of truth; update documentation when behavior changes.

## Alternatives considered

Unversioned external notes (drift), relying on conversation history (context loss), and duplicating implementation details without checks (inconsistency).

## Consequences

The repository is independently understandable and reproducible. Contributors can load only relevant guides and check documented commands. Original run evidence remains immutable; document actual observations rather than changing past results.

```mermaid
flowchart LR
  C[Code and tests] --> D[Versioned technical guides]
  D --> R[Reproducible operation]
  C --> V[CI checks]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
