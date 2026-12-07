# Persistence infrastructure

**Keeps painting history and original artifacts on disk.** SQLite is the authoritative store for metadata and events. PNGs, reviews and evidence projections are separate files. The CLI and API share the same layout and run lock.

## Contents

[1. How storage works](#1-how-storage-works) · [2. Source files](#2-source-files) · [3. Recovery and safe storage](#3-recovery-and-safe-storage)

---

<a name="how-storage-works"></a>

## 1. How storage works

```mermaid
flowchart LR
  W[Workflow journal] --> F[Atomic original artifact files]
  F --> D[(SQLite metadata and events)]
  D --> J[JSONL, conversation and summary projections]
  D --> S[REST/SSE reads]
  F --> Z[Verified PNG and ZIP]
```

Completed runs have consecutive numbered PNGs and reviews, with matching committed events. Interrupted runs keep saved evidence.

---

<a name="source-files"></a>

## 2. Source files

| File | Responsibility |
|---|---|
| `sqlite.py` | Schema, run and round state, advisory lock, ordered events, read snapshots and reconciliation |
| `files.py` | Durable atomic file publication and safe original-file handling |
| `seed.py` | Validates and stages a read-only historical example snapshot for an uninitialized Docker store |
| `export.py` | Terminal evidence archive with an explicit allowlist and integrity checks |

---

<a name="recovery-and-safe-storage"></a>

## 3. Recovery and safe storage

On restart, the store reconciles abandoned runs without resuming lost agent state. Orphan files are quarantined. Missing or corrupt referenced artifacts are flagged, not replaced.

Default locations: `data/painter.sqlite3` and `data/runs/<uuid>/`.

> [!IMPORTANT]
> Use a local POSIX filesystem, keep the advisory lock file intact and stop processes before backing up the complete store. Never publish private data or credentials.

See [data model](../../../../docs/DATA_MODEL.md) and [validation](../../../../docs/BACKEND_VALIDATION.md).

For a fresh Docker store only, the seed initializer publishes a validated snapshot under the same run lock. It skips existing databases and unrelated history. See [seed-data decision](../../../../docs/decisions/ADR-010-example-seed.md).
