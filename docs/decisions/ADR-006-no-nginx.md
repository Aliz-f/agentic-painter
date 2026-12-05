# ADR-006: No Nginx for local frontend

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
Use Vite development server and its same-origin API/SSE proxy to backend; no production reverse proxy, TLS termination or public hosting.

## Alternatives considered
Nginx/static production server (unneeded for local use); exposing backend to host by default (extra exposure).

## Consequences and validation
Fewer components. Configure Vite host inside container and bind host port to localhost. Validate SSE streaming without buffering.

```mermaid
flowchart LR
  B[localhost browser] --> V[Vite proxy]
  V -->|/api| A[Uvicorn internal]
  V --> R[React UI]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
