# ADR-004: REST commands and SSE progress

Status: proposed; accepted upon Phase 01 freeze PR merge. Date: 2026-12-05.

## Context and decision
REST for starting and reading runs; SSE for ordered persisted events, replay on reconnect. Run lifecycle independent of browser connection.

## Alternatives considered
Polling (repeated requests); WebSocket (bidirectional channel not needed); MQTT/Redis broker (extra services).

## Consequences and validation
Simple same-origin API via Vite; replay needs monotonic IDs and durable-before-publish discipline.

```mermaid
sequenceDiagram
  participant UI as Browser
  participant B as Backend
  UI->>B: POST run
  B-->>UI: Run ID
  UI->>B: Subscribe SSE
  B-->>UI: Image and feedback events
```

See [ADR index](README.md) and [architecture](../ARCHITECTURE.md).
