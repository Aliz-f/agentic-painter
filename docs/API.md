# Local API and streaming contract (Phase 09 planned)

Base /api/v1 except /api/health. JSON UTF-8. All run IDs UUIDs; round numbers 1..30. Same-origin browser via Vite proxy. No authentication for localhost-only default; backend is not published.

| Method | Path | Result |
|---|---|---|
| GET | /api/health | 200 process readiness, no costly LLM call |
| POST | /api/v1/runs | 202 run id/status/max_rounds; subject string nonblank, max 2000 chars |
| GET | /api/v1/runs | 200 paginated runs, newest first |
| GET | /api/v1/runs/{id} | 200 run state and stop reason |
| GET | /api/v1/runs/{id}/rounds | 200 ordered rounds |
| GET | /api/v1/runs/{id}/rounds/{n} | 200 metadata and feedback |
| GET | /api/v1/runs/{id}/rounds/{n}/image | 200 image/png |
| GET | /api/v1/runs/{id}/events | 200 text/event-stream |
| GET | /api/v1/runs/{id}/conversation | 200 ordered visible conversation |
| GET | /api/v1/runs/{id}/metrics | 200 measured metrics (unavailable values null) |
| GET | /api/v1/runs/{id}/export | 200 application/zip for terminal runs |

Errors: 404 unknown run/round; 409 active run or export not ready; 422 invalid payload; 500 sanitized error. No agent-turn or manual normal-stop endpoint. POST accepts subject only; cap fixed at 30 for official execution.

## Event contract
Phase 08 implements the durable event envelope and cursor-based repository reads. Persist monotonically increasing per-run event IDs before broadcasting; Phase 09 adds HTTP/SSE transport and replay/live handling. Event JSON fields: id, run_id, round_number (nullable), type, timestamp (UTC ISO 8601), agent (nullable), payload. SSE uses id, event, data. Reconnect using Last-Event-ID and replay all later events without gap or duplication (client deduplicates by ID); heartbeat comments; a terminal event closes the live stream after replay has drained through the captured high-water mark. To avoid a replay/live race, register the subscriber first, read a durable high-water event ID, replay `(Last-Event-ID, high-water]`, then drain buffered events above the high-water mark before normal live delivery. Events: run.started, round.started, painter.started, tool.called, tool.completed, canvas.updated (optional preview), painter.completed, critic.started, critic.feedback, round.completed, run.completed, run.failed, run.interrupted. Snapshot URLs only exposed after durable write; final image immutable. Don't stream secrets or raw image bytes in events.

```mermaid
sequenceDiagram
  participant UI as Browser
  participant API as FastAPI
  participant E as Run service
  participant DB as Storage
  UI->>API: POST /runs
  API->>E: Start isolated task
  E->>DB: Persist queued run
  API-->>UI: 202 + run ID
  UI->>API: GET /runs/id/events
  E->>DB: Persist event and PNG
  API-->>UI: SSE event with image URL
  UI->>API: GET round image
  API-->>UI: PNG
  UI->>API: Reconnect with Last-Event-ID
  API-->>UI: Replay then live events
```

Phase 08 read contract: `SQLiteRunStore.events_after(run_id, after, limit=...)` returns the ordered canonical envelope, with `id` equal to the raw evidence sequence. The first user message maps to run.started, explicit round lifecycle events map to round.started/completed, native turn boundaries to painter/critic.started/completed, and saved snapshot metadata to canvas.updated. Optional model.requested, agent.message, painter.handoff and model.usage events remain visible. Integrity failure after a previous terminal event adds run.failed with reason artifact_integrity; future reads expose the updated failed state and retain prior history. `RunService.reserve()` persists queued before `PreparedRun.execute()`; the future background task must own that context until termination. An active-store lock conflict maps to HTTP 409 in Phase 09. Unknown IDs and invalid round numbers must be validated before file resolution. No server endpoints have been added in Phase 08.

Terminal replay clarification for Phase 09: a reconnect to a terminal run must replay all persisted events above the cursor through the current high-water mark, even if an earlier run.completed/failed/interrupted event is encountered in that replay. A later storage_error maps to run.failed and includes cumulative artifact_integrity metadata; the client must treat the latest run state as authoritative, not the first terminal event. Close after draining the terminal run's current high-water mark; later reconciliation is observed via a subsequent detail query or reconnect, not a promise to keep a terminal stream open indefinitely. `round.completed` is unique per round, and the next round requires a preceding completed CONTINUE. Unknown well-formed IDs raise KeyError across the read repositories (future HTTP 404); an existing queued run can have an empty history. See [data model](DATA_MODEL.md). No HTTP/SSE code is added here.
