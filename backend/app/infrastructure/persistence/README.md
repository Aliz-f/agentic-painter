# Persistence infrastructure

SQLite is the canonical local metadata and event store. PNGs, reviews and evidence projections are stored as files. The CLI and API use the same store layout and exclusive run owner.

| File | Responsibility |
|---|---|
| `sqlite.py` | Schema, run and round state, advisory lock, ordered events, read snapshots and reconciliation |
| `files.py` | Durable atomic file publication and safe original-file handling |
| `export.py` | Terminal evidence archive with an explicit allowlist and integrity checks |

```mermaid
flowchart LR
  W[Workflow journal] --> F[Atomic original artifact files]
  F --> D[(SQLite metadata and events)]
  D --> J[JSONL, conversation and summary projections]
  D --> S[REST/SSE reads]
  F --> Z[Verified PNG and ZIP]
```

A completed run has contiguous numbered snapshots/reviews and consistent canonical events. Interrupted runs retain committed evidence. A restart reconciles abandoned ownership without resuming model state. Orphan files are quarantined; missing/corrupt referenced artifacts are flagged. Original records are not silently replaced or presented as successful.

The default location is `data/painter.sqlite3` and `data/runs/<uuid>/`. Use a local POSIX filesystem, keep the advisory lock file intact, stop processes before backing up the complete store, and never publish private data or credentials. See [data model](../../../../docs/DATA_MODEL.md) and [validation](../../../../docs/BACKEND_VALIDATION.md).
