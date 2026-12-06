# ADR-005: Local Docker Compose deployment

Status: accepted by Phase 01 freeze PR #2. Date: 2026-12-05.

## Context and decision
Two containers: frontend React/Vite and backend FastAPI/Uvicorn. Publish frontend only to 127.0.0.1:5173, internal backend 8000, bind mount data. CI delivers reproducible builds, no cloud deployment.

## Alternatives considered
Kubernetes, hosted services or additional database/broker container (not required); host networking by default (unnecessary).

## Consequences and validation
One Compose command; local-only UI but remote inference still requires campus/VPN. Verify container DNS and VPN routing.

```mermaid
flowchart TD
  B[Local browser] --> F[Vite container]
  F --> A[Backend container]
  A --> S[Local bind mount]
  A --> L[Lehmus via VPN]
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).

Phase 13 implementation: bind ./data to /app/data, match Linux host UID/GID, use locked uv/npm builds and non-root runtime, no backend host port, frontend 127.0.0.1:5173. See [deployment guide](../DEPLOYMENT.md).
