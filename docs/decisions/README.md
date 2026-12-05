# Architecture decision records

Status: all initial ADRs become accepted when the Phase 01 freeze PR merges. Until then they are proposed. Later changes supersede records through a new ADR and reviewed PR; retain previous rationale.

```mermaid
flowchart LR
  Q[Architecture question] --> A[ADR: decision and rationale]
  A --> R[PR and review]
  R --> B[Accepted baseline]
  B --> S[New ADR if superseded]
```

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
| 009 | [Repository as durable project context](ADR-009-durable-project-context.md) |
