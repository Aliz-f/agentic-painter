# Testing and quality checks

Automated tests isolate environment variables and use temporary local stores. They exercise native ADK with offline provider fixtures, plus a real local HTTP adapter test. No test calls Lehmus or uses an actual provider credential.

## Run locally

From the repository root:

```bash
python3 scripts/check_docs.py
python3 scripts/test_startup.py
```

From `backend/`:

```bash
uv lock --check
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

From `frontend/`:

```bash
npm ci --ignore-scripts
npm run typecheck
npm test
npm run build
node tests/check-production.mjs
npm audit --omit=dev --audit-level=high
```

The [frontend workflow](../.github/workflows/frontend-import.yml) also runs isolated headless browser acceptance against a real local backend using offline model responses. The [Compose workflow](../.github/workflows/compose.yml) builds both services and runs a temporary-store smoke test. See [scripts](../scripts/README.md) for commands and port isolation.

## Coverage

| Area | Assertions |
|---|---|
| Dependencies | Locked sync, runtime requirements export, exact ADK/LiteLLM pins |
| Canvas | 200×200 RGB pixels, shape/effect behavior, atomic batch validation and rollback |
| Vision and agents | Actual PNG MIME/bytes, fresh Painter/frozen Critic inputs, tool declarations and strict feedback |
| Native workflow | Painter then Critic, feedback across rounds, early STOP, exact 30-round cap, no synthetic approval |
| Reliability | Four-attempt policy, independent timers, success on every attempt, retryable/nonretryable classifications, Retry-After, cancellation, deadline and call caps |
| Configuration | Example, Compose and domain defaults, precedence, valid ranges and cross-field deadline validation |
| Persistence | One owner, original hashes, terminal/restart recovery, quarantine, corruption and safe exports |
| HTTP/SSE | Real TCP process tests, cursor/replay, cancellation, no-key read mode, artifact checks |
| Frontend | Runtime DTO validation, ordering/reconnect, scores including null, original artifacts, browser workflow and production isolation |
| Documentation | Required guides, local links, conflict markers and accidental credentials |

```mermaid
flowchart LR
  U[Offline unit and native workflow tests] --> H[Local HTTP and persistence]
  H --> B[Browser and Compose]
  B --> C[Reproducible software behavior]
  P[Real provider and original artwork] --> V[Separate visual and artifact evaluation]
```

The last application baseline passed 573 backend tests on each supported uv version (0.10.0 and 0.13.13), plus frontend/browser and Compose checks; see [backend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47726344681), [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47726344596) and [Compose CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47726344643). Current GitHub checks are authoritative for subsequent revisions. Expected third-party warnings, including LoopAgent deprecation, are not globally suppressed.

Offline fixtures verify software contracts, not actual remote capability or painting quality. See [evaluation](EVALUATION.md) for the real example and repeatable live experiment procedure.
