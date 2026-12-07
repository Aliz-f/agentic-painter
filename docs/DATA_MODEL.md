# Data model and persistence

SQLite metadata plus PNG/log files in a local bind mount. ADK session state remains active-run context only. Run ID is an application-generated 32-character lowercase UUID hex string. Validate the ID and artifact names before reading local files. SQLite uses schema version 1 (PRAGMA user_version), WAL, foreign keys, FULL synchronous commits and short transactions. No connection is held across model awaits.

```mermaid
erDiagram
  PAINTING_RUN ||--o{ PAINTING_ROUND : contains
  PAINTING_RUN ||--o{ EXECUTION_EVENT : records
  PAINTING_RUN {
    string id PK
    string subject
    string style
    string status
    datetime created_at
    datetime started_at
    datetime finished_at
    string stop_reason
    string error
    string summary_json
  }
  PAINTING_ROUND {
    string run_id PK, FK
    int round_number PK
    string image_path
    string image_sha256
    string painter_summary
    string painter_metrics_json
    string review_path
    string review_sha256
    string critic_feedback_json
    float critic_score
    int duration_ms
    string status
  }
  EXECUTION_EVENT {
    string run_id PK, FK
    int sequence PK
    int round_number
    string event_type
    string agent
    datetime timestamp
    string payload_json
  }
```

## State lifecycle
```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> completed: Critic stop or round cap
  running --> failed: execution error
  running --> interrupted: cancellation or limit
  queued --> failed: startup error
  queued --> interrupted: restart or abandoned reservation
  running --> interrupted: restart
  completed --> failed: artifact integrity failure detected later
  interrupted --> failed: artifact integrity failure detected later
  failed --> [*]
```

RunService allocates queued metadata before starting the engine. A process-level advisory POSIX flock is held across allocation, execution and terminal publication; a partial unique SQLite index prevents two queued/running rows. The lock is scoped to the canonical local database path, not the whole machine; its file must never be unlinked while a process may hold it. Linux/POSIX local filesystems are the supported deployment; network filesystems and Windows-native locking are out of scope. Use separate stores for intentionally isolated runs. Do not reuse the same database with a different relative output layout. The application owns the reservation until completion, independently of any client connection. Queued or running runs found after acquiring the exclusive lock are interrupted with process_restart; no model/session resume.

Completed stop_reason is critic_approved with a STOP review or max_rounds with 30 CONTINUE rounds (STOP at the cap takes priority). A round starts pending, becomes snapshot_saved after Painter and reviewed after Critic; terminal incomplete rounds retain committed artifact references, and corrupt/missing referenced artifacts are flagged error. Enforce unique (run_id, round_number), round number 1..30, event sequence uniqueness, foreign keys, one active run and contiguous event registration. Each reviewed round may emit round.completed once; a subsequent round requires the preceding completion event and CONTINUE decision. A successful terminal transaction requires exactly one completion event per reviewed round, a matching terminal round number, and no earlier STOP. An interrupted round may have a committed review without its completion event; recovery preserves that historical review without inventing the missing event. Timestamps are UTC; duration_ms is measured combined agent-turn duration, not billing time. A run summary is the latest checkpoint, with recovered reviewed-round entries reconstructed from durable metadata if interruption falls between event and checkpoint.

## File layout

    data/
      painter.sqlite3
      painter.sqlite3-wal  (when present)
      painter.sqlite3-shm  (when present)
      painter.run.lock
      runs/<uuid>/
        round_001.png
        review_001.json
        partial.png       (interrupted/in-progress only)
        conversation.log
        events.jsonl
        summary.json
        quarantine/      (only if needed)

Default CLI uses data/runs and its sibling database. A custom root named runs likewise uses its parent; other custom roots store the database inside the root. A database records its relative output layout so moving the entire store is supported without accidental layout aliasing. Raw data is ignored by Git. Existing historical file-only directories are not imported, rewritten or quarantined; they remain independently verifiable. Only database-managed runs are exposed by the repository.

## Durability and recovery

```mermaid
sequenceDiagram
  participant E as Native workflow
  participant F as Local files
  participant D as SQLite
  E->>F: Write temp PNG/review, fsync, rename, fsync directory
  E->>D: Commit artifact metadata and event together
  D-->>E: Durable event ID
  E->>F: Append evidence projection
  E->>D: Commit terminal event and final state together
  E->>F: Regenerate projections
```

SQLite and files do not share an atomic commit. Crash after file rename but before metadata registration leaves an orphan: startup quarantines it without inventing a round. A missing or hash-mismatched referenced image/review marks the affected round error and run failed with artifact_integrity; append a storage_error event rather than erase the previous history. Existing terminal evidence is not silently rewritten as successful. Canonical events regenerate the JSONL/conversation projections and canonical checkpoint regenerates summary.json; pending-completion verification uses the canonical projection. Partial images are diagnostic checkpoints, not immutable reviewed artifacts. A crash after terminal DB commit but before projection publication is recoverable on startup; completed status removes a stale partial image. Reconciliation is idempotent and only runs under the same exclusive lock. Unrecoverable filesystem/DB failures surface as errors; the implementation does not guarantee recovery from disk loss or external tampering.

## Repository and event contract

The application owns the reservation; the engine receives an injected journal. Read-side methods list runs (bounded page), retrieve run details, list ordered rounds, verify exact image bytes on read, and retrieve canonical events after a per-run sequence cursor. Event envelope is id, run_id, round_number (null for global), type, timestamp, agent, payload. Raw event kind and sequence remain compatible with the evidence verifier; public event types are mapped in the SQLite adapter. The initial visible user task maps to run.started; explicit round_started and round_completed events bracket existing native turn events. tool.called/completed, canvas.updated (saved snapshots only), critic.feedback and run.completed/failed/interrupted are persisted before they can be returned. The API exposes these committed events through SSE. Full visible conversation and tool args/results are retained with configured-secret redaction; no raw image bytes, authentication headers or hidden reasoning are intentionally recorded. ZIP export uses an explicit allowlist and excludes DB and environment files.

Fresh-store reads bootstrap the SQLite schema/layout under the exclusive lock, including recovery of an empty SQLite file. Normal initialized-store reads do not acquire the run ownership lock or reconcile queued/running runs; they validate the stored layout and schema version and can read while inference runs. Explicit reconciliation remains a separate exclusive operation. No model call is needed to list an empty history.

Historical `rounds_completed` counts durable reviewed rounds, not the number of currently intact artifacts. On reconciliation failure, `summary.artifact_integrity` contains `status: failed`, cumulative `affected_rounds`, and `valid_reviewed_rounds` (reviewed rows not flagged error by reconciliation). Historical round descriptions and review counts remain unchanged. The field is absent until an integrity failure is detected; absence is not a fresh disk verification. Affected rounds remain flagged error even if files are later restored; no automatic re-approval. Each newly detected affected round is reported through a storage_error event containing the current cumulative integrity metadata. Already flagged v1 records lacking this summary field are backfilled without duplicating history. Unknown well-formed run IDs raise KeyError consistently for detail, round, raw event and cursor queries; invalid IDs raise ValueError. Existing empty event histories return an empty list. No schema migration or new dependencies are needed.

`event_window(run_id)` reads status and highest sequence in one SQLite statement; SSE drains only that window and then reads again, so later commits cannot be lost between replay and live delivery. API metrics and exports read run metadata, round rows and canonical event history in one committed read transaction. Exports check exact referenced artifact hashes, and reject a changed terminal summary rather than returning mixed metadata. Read-side API access does not implicitly reconcile. See [API](API.md).

## Transport evidence

New runs record `transport_evidence_version: 1` in the summary, independent of the historical evidence version. `model_request` identifies a logical request; `model_attempt` and `model_result` carry the same author, round and request number, sequential attempt identities, measured duration and retry outcome. New completed bundles require a successful transport result for each request before its native tool events, enforce advertised attempt count, logical/attempt deadlines, finite duration, retry delay and sequence, and compare provider attempt/retry/error totals with the summary. API validation compares the same counters. The current backend source requires the transport marker; a present but invalid marker is rejected. Older source bundles without the transport marker remain verifiable under their historical contract. Restart recovery rebuilds measured counters and the latest failure context from canonical events; a missing result after cancellation or process loss is not a fabricated failure or success.

## First-start example history

Docker mounts a read-only bundle containing a consistent SQLite snapshot, original run directories and a SHA-256 manifest. The same canonical store and API serve imported history and later runs; no schema, fake response or frontend fixture is introduced. The initializer checks file inventory, hashes, PNG mode and dimensions, foreign keys, event and conversation projections, and review/image associations. It stages the snapshot and artifacts on the target filesystem, uses the existing run lock, publishes runs before the database, and records a recovery marker. Existing databases and unrelated run files are never overwritten. An interrupted initialization may be retried only against the matching manifest; invalid seed data fails fresh-store startup. This provides process-interruption recovery, not a guarantee against arbitrary filesystem or hardware failures.

The snapshot is independent of the ignored personal `data/` directory. Do not copy a live SQLite database without its WAL; use the SQLite backup API. See [examples](../examples/README.md#4-preloaded-history) and [ADR-010](decisions/ADR-010-example-seed.md).
