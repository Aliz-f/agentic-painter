# ADR-001: Modular monolith and lightweight Clean Architecture

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
Keep a single backend process with presentation, application, domain and infrastructure boundaries. CLI and web share one engine. Domain/application depend on ports, not ADK/FastAPI/storage implementations.

## Alternatives considered
Unstructured monolith (coupling); microservices (extra deployments and distributed state); full enterprise Clean Architecture (unnecessary abstraction).

## Consequences and validation
Simple local operation and testing; boundaries must remain explicit and small.

```mermaid
flowchart LR
  UI[CLI and API] --> A[Application]
  A --> D[Domain]
  I[ADK and storage adapters] --> A
  I --> D
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
