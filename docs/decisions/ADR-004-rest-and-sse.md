# ADR-004: REST commands and SSE progress

Status: accepted by Phase 01 freeze PR #2. Date: 2026-12-05.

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

Phase 09 implementation clarification: use SQLite itself as the sole durable event source. Atomically read run status and high-water mark, drain bounded pages above the cursor through that mark, then poll for a new window server-side. This eliminates the replay/live race that would otherwise require a transient subscriber registration and buffer. Browser uses SSE (not client polling); heartbeats, terminal drain, 204 for drained terminal cursors and later integrity-error replay are documented in [API](../API.md). Retain independent application task ownership and local single-worker deployment. This refines the existing accepted decision without introducing a broker or another service.

Closure review: local-only exposure is reinforced with trusted Host and loopback browser-origin/fetch-metadata guards and no-store responses. The same-origin Vite proxy remains the supported browser integration; no authentication service or CORS permissions are introduced. Metrics/export use one committed SQLite read snapshot. These implementation details preserve the frozen architecture and do not authorize public exposure. See [API](../API.md).
