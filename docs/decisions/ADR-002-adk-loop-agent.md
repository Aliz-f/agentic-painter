# ADR-002: ADK Generator–Critic loop

Status: accepted. Date: 2026-12-05.

## Context and decision
Use two LlmAgents with same configured multimodal model; LoopAgent orders Painter then Critic, max_iterations=30. Only Critic requests early stop. Both receive actual PNG parts; snapshot before Critic review.

## Alternatives considered
Manual runner loops (bypass native orchestration); single agent (no independent review); more agents (unnecessary); Workflow alternative (LoopAgent supported by the pinned version).

## Consequences and validation
Native orchestration with actual vision; callback and termination behavior require live validation. LoopAgent deprecation accepted for pinned version.

```mermaid
flowchart LR
  P[Painter] --> X[Round PNG]
  X --> C[Critic]
  C -->|Continue with feedback| P
  C -->|Stop or cap| F[Finish]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
