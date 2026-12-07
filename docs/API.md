# Local API and streaming contract

Base /api/v1 except /api/health. JSON UTF-8. Run IDs are 32 lowercase hexadecimal UUID characters; round numbers 1..30. Local-only, no authentication, one Uvicorn worker; the browser uses a same-origin Vite proxy. Do not publish this API to the public internet. Interactive OpenAPI at /docs and /openapi.json. See [README](../README.md) for launch instructions.

| Method | Path | Successful result |
|---|---|---|
| GET | /api/health | 200 status and model_configured; storage readiness, no LLM call |
| POST | /api/v1/runs | 202 queued reservation with run_id, status, max_rounds |
| POST | /api/v1/runs/{id}/cancel | 202 cancellation request acknowledgment for the matching active API-owned task |
| GET | /api/v1/runs | 200 {items, limit, offset}, newest first |
| GET | /api/v1/runs/{id} | 200 run row including summary and stop reason |
| GET | /api/v1/runs/{id}/rounds | 200 ordered array of persisted rounds |
| GET | /api/v1/runs/{id}/rounds/{n} | 200 metadata and feedback |
| GET | /api/v1/runs/{id}/rounds/{n}/image | 200 image/png, verified exact bytes |
| GET | /api/v1/runs/{id}/events | 200 text/event-stream; 204 if terminal and drained |
| GET | /api/v1/runs/{id}/conversation | 200 ordered visible raw journal entries |
| GET | /api/v1/runs/{id}/metrics | 200 observed execution counters and per-round metrics |
| GET | /api/v1/runs/{id}/export | 200 application/zip for terminal runs with intact referenced artifacts |

## Start, read and error semantics

POST JSON body is exactly `{"subject":"A red circle on a blue background"}`. Subject is nonblank text, max 2000 characters, valid UTF-8. Additional fields (including style, max_rounds and budget controls) are rejected. Validated execution settings captured at backend startup and the immutable 30-round cap apply; no manual agent-turn or normal-stop endpoint. Example 202 response: `{"run_id":"0123456789abcdef0123456789abcdef","status":"queued","max_rounds":30}`. This is the allocation acknowledgment, not a guarantee that a subsequent GET is still queued. Background task owns the reservation until completion/interruption/failure; browser disconnect does not cancel it. Shutdown cancels the owned task and persists interruption; startup reconciles abandoned queued/running runs under the shared lock. If CLI already owns the store, startup permits reads and POST conflicts instead of interrupting it. No provider connectivity probe on health. Missing configuration leaves reads available and POST returns 503 until server restart with settings.

History uses limit 1..100 (default 50) and offset >=0 (default 0); run row includes id, subject, style, status, timestamps, stop_reason, error. Detail adds summary. Round row includes run_id, round_number, status, relative image_path/review_path and SHA-256, painter_summary, painter_metrics, critic_feedback, critic_score, duration_ms, image_url (null if not yet saved or flagged error). A previously published image URL may fail integrity validation later. Unknown well-formed run/round/image returns 404; malformed ID, round or query/body returns 422; non-JSON start body is rejected (422 or 415 depending on parsing); active start or export not ready returns 409; missing model configuration 503; internal failure/corrupt referenced image/export returns sanitized 500. No raw provider error or validation input is returned. API errors use {detail: string}; rejected Host uses the middleware's generic HTTP 400 response.

### Explicit user interruption

A bodyless `POST /api/v1/runs/{id}/cancel` requests cancellation of only the matching active task owned by this API process. The 202 response is `{"run_id":"0123456789abcdef0123456789abcdef","cancellation_requested":true}`; it is not confirmation of a terminal state. Unknown valid IDs return 404, malformed IDs 422, terminal/non-owned/already-cancelling runs 409. Same local-origin and Host guards apply. Do not retry automatically. Read run detail and drain SSE to confirm `interrupted` with `stop_reason=cancelled_by_user`. Existing journal cancellation cleanup preserves committed artifacts and marks unfinished rounds incomplete. CLI-owned runs cannot be interrupted through this endpoint. Browser disconnect remains independent; no successful manual stop, resume or promise that provider-side billing ceases instantly.

## Event contract

SSE JSON fields: id, run_id, round_number (nullable), type, timestamp (UTC ISO 8601), agent (Painter/Critic identifiers only; null for user or global events), payload. SSE frame uses id, event, data. Events include run.started, round.started, painter.started, tool.called, tool.completed, canvas.updated, painter.completed, critic.started, critic.feedback, critic.completed, round.completed, run.completed, run.failed, run.interrupted plus model.requested, agent.message, painter.handoff and model.usage. Raw journal entries remain unchanged; canvas.updated payload adds a relative image_url to the public event only. Snapshot URLs refer to immutable registered images, not partial previews. No raw image bytes or configured API key in event payloads.

Reconnect using Last-Event-ID; query after is an alternative, with header taking precedence. Cursor is a nonnegative decimal integer at most the current durable high-water mark and SQLite signed 64-bit max; invalid/future values return 422 before stream headers. Start at zero if omitted. The server reads status and high-water together from one SQLite snapshot, drains ordered pages of up to 200 above the cursor through that high-water, and polls the same durable journal every 250ms when live. This is a server-side implementation of replay/live ordering with no transient subscriber queue, broker, separate publication race, or client polling. Events committed during replay appear in the next window. IDs are contiguous and stable; clients should deduplicate by ID. Heartbeat comments every ten idle seconds do not change the cursor. A disconnect ends the stream only, not the run. Storage failure after headers closes the stream without fabricating a terminal event.

For a terminal run, drain the captured high-water before closing, even if an earlier run.completed/failed/interrupted event appears during replay. If later reconciliation detects corruption, a new run.failed event with artifact_integrity supersedes prior completion. Reconnect or retrieve detail to observe later changes. A terminal cursor already at the high-water returns 204 (stops EventSource automatic reconnect); clients can explicitly reconnect after later reconciliation. Response uses Cache-Control: no-store and disables proxy buffering. Do not keep terminal streams open forever.

```mermaid
sequenceDiagram
  participant UI as Local client
  participant API as FastAPI
  participant E as Run task owner
  participant DB as SQLite and PNG store
  UI->>API: POST /runs
  API->>E: Start task and await reservation only
  E->>DB: Persist queued run and retain lock
  API-->>UI: 202 + run ID
  UI->>API: GET /runs/id/events
  API->>DB: Read status + high-water, drain after cursor
  E->>DB: Commit PNG and event references
  API-->>UI: SSE frame with saved image URL
  UI->>API: GET round image
  API-->>UI: Verified PNG bytes
  UI->>API: Reconnect with Last-Event-ID
  API->>DB: Drain newer durable windows
  API-->>UI: Replay then live events
  E->>DB: Commit terminal status and event
  API-->>UI: Drain terminal window and close
```

## Conversation, metrics and export

Conversation returns the canonical visible conversation projection as an array of raw events (message, tool_call, tool_result, review, painter_handoff, run_end). Each retains sequence and available author, text, arguments, result or review. Metrics return run_id, status, elapsed_seconds from latest checkpoint (null if unavailable), rounds_reviewed, rounds_completed_events, prepared model request counts (total/Painter/Critic), observed tool calls/results/errors, reported_successful_primitives from finished Painter turns (null before available), per-round status/duration/score/Painter metrics and artifact_integrity. Run, round and event records are read within one committed SQLite read snapshot. Live counters are observed to date, not guaranteed final or billing data. Raw ADK usage reports are exposed individually; aggregate input/output/total tokens remain null because cumulative or repeated provider reports are not proven additive. Scores remain subjective, not acceptance thresholds.

Terminal ZIP allowlist: exact hash-checked committed round_NNN.png and review_NNN.json plus canonical summary.json, events.jsonl and conversation.log generated from one committed SQLite read snapshot. Active export returns 409. If referenced artifacts fail integrity, return sanitized 500 rather than publish an incomplete archive as valid; if terminal metadata changes during export, return 409 and retry. No database, environment file, unregistered PNG, partial image, quarantine or arbitrary recursive files are included. Artifact names are relative; user/provider-authored visible text is preserved with the configured-secret redaction, not subjected to arbitrary path rewriting. A failed/interrupted run can export available registered evidence but is not thereby successful. Completed bundles remain compatible with app.verify_run. The archive is generated locally in memory from the bounded run; no ZIP files are persisted. No HTTP endpoint modifies historical artifacts or permits manual Critic approval.

## Local browser safety

The API is unauthenticated by design for the local-only deployment. Trusted Host values are localhost, 127.0.0.1 and the future internal Compose service name backend. Other Host values return 400 (DNS-rebinding defense). Requests carrying an Origin must use a loopback HTTP(S) origin with no userinfo, path, query or fragment; opaque/null and unrelated origins return 403. Requests marked Sec-Fetch-Site: cross-site also return 403. The same-origin Vite proxy at localhost/127.0.0.1 is supported, including its internal backend Host rewrite. No CORS permissions are enabled. CLI/curl and internal health checks may omit browser headers. These checks are defense in depth, not authentication or a substitute for loopback binding and the internal-only backend network. Responses use Cache-Control: no-store. The pure ASGI guard does not buffer SSE or own painting tasks.

## Execution diagnostics

Existing start request, run statuses, SSE cursor/replay, and file export contracts are retained. The API uses the validated startup execution configuration; invalid configuration disables starts with HTTP 503 and a safe setting-name diagnostic, but health/history reads remain available. No request-body budget override is added.

The journal adds `model_attempt` and `model_result` (SSE `model.attempt` and `model.result`). They identify the agent, round, logical request number, attempt, remaining budget/attempt timeout, elapsed duration and outcome. Failures add a safe failure kind, optional HTTP status, retry decision/delay and actionable hint. A cancelled attempt may have no result event; terminal run status remains authoritative. Model request timing includes backoff. Metrics expose separate `provider_attempts`, `provider_retries`, and `provider_errors` from observed records, nullable for historical requests without instrumentation. A terminal diagnostic can include stage, round, logical request number and safe hint. None of these counters represents confirmed upstream billing. No raw exception or provider body is returned.

Configuration errors may identify an allowlisted missing variable (LEHMUS_API_KEY, MODEL_ID or API_BASE) or invalid execution setting, without returning its value. Valid reviewed rounds can carry a null `critic_score` and null feedback `score`; review identity and decision remain valid. Newly instrumented completed exports are checked against the summary's transport counters. `model.result` distinguishes retry limit, attempt budget, deadline budget, nonretryable and scheduled retry; the frontend maps only known safe categories.

The default request advertises `max_attempts: 4` (one initial attempt and three retries); historical values remain supported. Default attempt timeout 120s, logical request 510s; per-turn and run remaining budgets may clip an attempt. Inconsistent startup execution settings are rejected with the affected setting name, before any provider request.

### Quick local client examples

With the API running on 127.0.0.1:8000 (or the Compose proxy on 127.0.0.1:5173):

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/v1/runs
curl -N http://127.0.0.1:8000/api/v1/runs/RUN_ID/events
curl -fsS http://127.0.0.1:8000/api/v1/runs/RUN_ID/rounds
curl -fsS http://127.0.0.1:8000/api/v1/runs/RUN_ID/export -o run.zip
```

Use a real run ID. The export request requires a terminal run. No read endpoint starts inference.
