# Backend and artifact verification

Verification is separate from generation. The original bundle and HTTP validators are read-only and do not call the remote model.

## Verify original files

From `backend/`:

```bash
uv run --locked python -m app.verify_run ../examples/robot-portrait
uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source
```

The ordinary verifier checks a completed run's original numbered PNG dimensions/mode/bytes and SHA-256, reviews, task agreement, image continuity, native turn ordering, event sequence and visible conversation, terminal decision and summary. Instrumented runs also verify transport attempt identity, count, deadline, retry sequence, timing and counters. Current-source verification requires the recorded source fingerprint and current transport evidence.

Use the existing `--require-assignment` flag for strict reference configuration validation. It checks the recorded model `openai/jwwqblcgkizlhxjjbkcp`, exact Lehmus endpoint, lock hash, Python >=3.11 and pinned ADK/LiteLLM/locked Pillow versions. Alternate models and earlier runs missing this metadata do not pass that strict reference configuration gate. Ordinary internal verification remains useful. No check proves upstream identity or subjective artistic quality.

## Validate an API-managed run

Start the local backend and generate a completed run. From `backend/`:

```bash
uv run --locked python -m app.validate_backend --run-id RUN_ID
```

The HTTP verifier requests only loopback endpoints, obtains the terminal export into a temporary directory, verifies the archive and compares run status, original round/review/image bytes, ordered SSE/reconnect history, visible conversation, metrics and recorded configuration. The CLI's strict mode requires matching current source and the reference configuration. It does not accept an alternate model as that reference. `--port` defaults to 8000. Native API must be running; a file-only example is not automatically registered in SQLite.

Docker equivalents:

```bash
docker compose exec backend python -m app.verify_run /app/data/runs/RUN_ID --require-current-source --require-assignment
docker compose exec backend python -m app.validate_backend --run-id RUN_ID
```

```mermaid
flowchart LR
  R[Completed run] --> V[Original-file verifier]
  R --> H[REST/SSE and terminal ZIP]
  H --> B[HTTP verifier]
  V --> Q[Internal consistency]
  B --> Q
  R --> A[Visual inspection of each original PNG]
```

Preserve the original directory before sharing or curating it. Inspect the actual images against the prompt and each Critic suggestion; compare earlier and later rounds. A single-round STOP may show valid execution, but does not demonstrate iterative repair. Never modify earlier records to fake a source/configuration match. Failed/interrupted runs remain useful diagnostics, not successful examples.

See [data model](DATA_MODEL.md), [testing](TESTING.md), and [evaluation](EVALUATION.md).
