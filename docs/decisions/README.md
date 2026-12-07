# Architecture decision records

**Why the project is designed this way.** Each ADR records a choice, its alternatives and consequences.

## Contents

[1. Accepted decisions](#1-accepted-decisions) · [2. How decisions change](#2-how-decisions-change)

---

<a name="accepted-decisions"></a>

## 1. Accepted decisions

| ADR | Decision |
|---|---|
| 001 | [Modular monolith and lightweight Clean Architecture](ADR-001-modular-monolith.md) |
| 002 | [ADK Generator–Critic loop](ADR-002-adk-loop-agent.md) |
| 003 | [SQLite metadata and local file storage](ADR-003-sqlite-persistence.md) |
| 004 | [REST commands and SSE progress](ADR-004-rest-and-sse.md) |
| 005 | [Local Docker Compose deployment](ADR-005-local-docker-deployment.md) |
| 006 | [No Nginx for local frontend](ADR-006-no-nginx.md) |
| 007 | [Trunk-based development and CI/CD](ADR-007-trunk-based-development.md) |
| 008 | [uv dependency management and Ruff quality gates](ADR-008-python-tooling.md) |
| 009 | [Maintain technical documentation with source](ADR-009-durable-project-context.md) |
| 010 | [First-start historical example snapshot](ADR-010-example-seed.md) |

---

<a name="how-decisions-change"></a>

## 2. How decisions change

```mermaid
flowchart LR
  Q[Architecture question] --> A[ADR: decision and rationale]
  A --> R[PR and review]
  R --> B[Accepted baseline]
  B --> S[New ADR if superseded]
```

Review significant design changes in a PR. If a new decision replaces an older one, record the replacement explicitly and keep the original rationale.
