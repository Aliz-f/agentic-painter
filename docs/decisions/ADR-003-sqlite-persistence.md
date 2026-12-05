# ADR-003: SQLite metadata and local file storage

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
SQLite stores runs, rounds and ordered events; immutable PNG files and logs in local bind mount. ADK session is active context only. One active run, separate canvas/session per run.

## Alternatives considered
PostgreSQL container (extra service); storing all binary files in DB (unnecessary); in-memory only (loses history).

## Consequences and validation
Durable local history; reconcile incomplete writes, mark interrupted runs and do not promise resume.

```mermaid
flowchart LR
  R[Run service] --> D[(SQLite metadata)]
  R --> F[Local PNG and logs]
  D --> E[Export]
  F --> E
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
