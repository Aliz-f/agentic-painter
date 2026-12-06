# Phase 10 backend validation

Status: automated integration implementation in [PR #13](https://github.com/Aliz-f/agentic-painter/pull/13); live owner acceptance pending. [PR #12](https://github.com/Aliz-f/agentic-painter/pull/12) was squash-merged at `d00e7bf10c747364f8846d55f0b43101a1a5a9b0` after [493-test review CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47660855988); [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47661046428) passed all jobs.

## Automated gates

Run the normal locked environment and full suite from backend/:

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

For focused integration checks:

```bash
uv run --locked pytest tests/test_backend_tcp.py tests/test_backend_acceptance.py
```

| Gate | Requirements | Validation |
|---|---|---|
| Actual TCP transport | FR-12/13, NFR-06 | Uvicorn child process, HTTP POST/GET, SSE replay and disconnect |
| Process ownership | NFR-02 | Second server sharing same store rejects competing start |
| Crash recovery | NFR-04/05 | Kill server during refinement, restart, retain reviewed PNG and explicit interruption |
| Shutdown | NFR-05 | SIGTERM, durable cancelled status, no fabricated STOP |
| Provider failure | NFR-05/07 | Mocked timeout/error via actual native ADK, no successful terminal event |
| Export | FR-15, NFR-01 | Verified exact archive allowlist, reject invalid/duplicate names |
| Evidence readback | FR-02/04/05/08/09 | Independent existing verifier, compare API/ZIP/PNG/review/SSE/conversation/metrics |
| Real model | FR-01/03/04/05/07/10/11 | Owner local course-model execution plus manual visual review |

```mermaid
flowchart TD
  A[Offline TCP and regression tests] --> B[Owner real API run]
  B --> C{Completed?}
  C -- No --> D[Record interruption or failure; investigate]
  C -- Yes --> E[Read-only strict HTTP evidence validation]
  E --> F[Inspect original PNGs and feedback]
  F --> G[Owner review and Phase 10 merge gate]
  G --> H[Phase 11 Figma]
  H --> I[Final delivery repeats strict acceptance on final source]
```

The TCP harness starts Uvicorn in a separate process with a loopback socket bound to an OS-assigned free port, real SQLite and file artifacts under pytest temporary directories. The native ADK completion boundary returns test fixtures; no model requests, campus connectivity or credentials are required. The tests do not represent real generated artwork. Cleanup terminates or kills only the fixture process. Existing historical evidence is not modified.

## Owner live validation procedure

Use the current Phase 10 checkout and locked environment. Stop any previous API process before switching source; do not modify an active run. Replace the exposed credential before further inference, ensure the root ignored .env has the required course model and endpoint and connect to university network/VPN. Do not copy secrets into reports.

Terminal 1 (backend/):

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Terminal 2:

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -X POST http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"subject":"A friendly blue robot portrait with yellow eyes, a red smile, a thin antenna, bolts and a soft shadow. Preserve the existing successful elements while refining missing details."}'
# Replace RUN_ID with the returned run_id.
curl -N http://127.0.0.1:8000/api/v1/runs/RUN_ID/events
```

The suggested subject is intentionally moderate; it is not guaranteed to elicit multiple rounds or meet artistic expectations. Do not force a CONTINUE decision or fabricate a review. Stop the SSE client and reconnect with the last observed ID if desired; the run continues independently. Verify GET detail reports completed and then run:

```bash
uv run --locked python -m app.validate_backend --run-id RUN_ID
uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source --require-assignment
```

The new CLI reads only an existing completed run at 127.0.0.1 (optional --port), never POSTs or uses the model key. It checks API/ZIP summary equality, exact registered PNGs and review hashes, ordered visible conversation, SSE frame/envelope equality with the canonical journal after its documented public mapping (agent is null for user/global events), midpoint cursor replay, terminal 204, metrics and unchanged run state. It downloads only allowlisted evidence into a temporary directory, limits each response and expanded archive to 64 MiB, uses a 20-second socket timeout and rejects malformed/oversize archives. It prints a small report with verified, run_id, rounds, events, model_requests, stop_reason, final_image_sha256, source_matches_current and assignment_configuration_matches. These fields must be true where applicable; nonzero exit means acceptance failed. The default CLI has no option to waive the assignment or current-source check. Previous-phase runs are not current-source evidence; the helper does not rewrite provenance or history.

The existing strict verifier is still the authoritative completed bundle check. Mechanical consistency and recorded configuration are not cryptographic proof of external provider authenticity. The CLI does not prove that the visual improvements are good or sufficient. It checks an already completed run; the live TCP tests separately exercise in-progress stream delivery.

## Acceptance record (to complete from actual results)

- Record exact branch/commit and CI link.
- Record run ID, terminal state, round count, prepared request count, elapsed time and both verifier results.
- Inspect original PNGs and corresponding review JSONs. Record specific initial strengths, requested repair, what changed later, preserved strengths, and remaining weaknesses. One-round STOP can demonstrate execution but cannot alone demonstrate feedback-driven refinement.
- Retain exact original PNGs and full evidence ZIP; do not replace them with chat-converted previews.
- If an interrupted/failed run occurs, record its actual reason and do not claim completed acceptance.
- Owner review and merge require the appropriate observed validation evidence, not merely a prepared test plan. Final delivery still needs fresh final-source evidence, even if Phase 10 live acceptance succeeds.

No new live evidence is claimed here. Historical two-round robot evidence remains available as a separately identified earlier-source experiment.
