# Phase 10 backend validation

Status: automated integration implementation in [PR #13](https://github.com/Aliz-f/agentic-painter/pull/13); owner live acceptance passed; final documentation-head CI and owner merge authorization pending. [PR #12](https://github.com/Aliz-f/agentic-painter/pull/12) was squash-merged at `d00e7bf10c747364f8846d55f0b43101a1a5a9b0` after [493-test review CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47660855988); [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47661046428) passed all jobs.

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

## Acceptance record — 2026-12-06

- Record exact branch/commit and CI link.
- Record run ID, terminal state, round count, prepared request count, elapsed time and both verifier results.
- Inspect original PNGs and corresponding review JSONs. Record specific initial strengths, requested repair, what changed later, preserved strengths, and remaining weaknesses. One-round STOP can demonstrate execution but cannot alone demonstrate feedback-driven refinement.
- Retain exact original PNGs and full evidence ZIP; do not replace them with chat-converted previews.
- If an interrupted/failed run occurs, record its actual reason and do not claim completed acceptance.
- Owner review and merge require the appropriate observed validation evidence, not merely a prepared test plan. Final delivery still needs fresh final-source evidence, even if Phase 10 live acceptance succeeds.

[504-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47662996924) passed all three jobs at `d02f90b3c78a89d304baaa019a4ca37bbe4997c3`: 504 tests and 89 warnings per uv version, 75 formatted Python files, locked dependencies/export and offline historical evidence verification. Owner supplied successful strict HTTP and assignment verifier outputs and the original evidence ZIP for run `fa5b99811f0f4b00b6432d21a11333d9`: completed, `critic_approved`, one round, five prepared model requests, 29 events, 155.636 s, three successful outer drawing calls (two batches), nine committed primitives, no tool errors or rejected reviews, Critic STOP/10. Both local validators reported current-source and assignment-configuration matches. Independent inspection of the supplied ZIP confirmed exact RGB 200×200 PNG hash, ordered journal, conversation projection, persisted review and visible requested features. One-round execution does not demonstrate iterative repair; historical two-round robot evidence remains separately identified. No additional inference was requested. Credential rotation is not confirmed. Focused review of the four Phase 10 Python files identified no blocking defect. Documentation-only closure update; verify its final-head CI, obtain owner merge authorization, squash merge and check main CI before Phase 11. Final-source live acceptance and visual review remain Phase 14 requirements.

### Supplied evidence details

- Branch under review: `test/phase-10-backend`; CI-tested implementation head: `d02f90b3c78a89d304baaa019a4ca37bbe4997c3`. The owner did not supply a separate local Git HEAD; the strict validators matched the local source and recorded assignment configuration. The GitHub runtime fingerprint was not independently recomputed.
- Source SHA-256: `ce7c6de16985d8e8206e32b7ff454600541b0753c1315dd507a3280c5d6b5983`.
- Final PNG SHA-256: `b274a0330315415c7c2340df6c2f49c24d919f0c84b61a0025a14d3edfed9dee`.
- Original owner-supplied export ZIP SHA-256: `5282e8b46108dcab3b7e48fe1b9f90d86bb99e692df7edf1b089f5e24f363663`. Five allowlisted files; ZIP CRC checks passed. The archive is retained by the owner, not added to Git by this documentation change.
- Python 3.11.5, google-adk 2.14.1, litellm 1.109.1, Pillow 13.0.0; recorded course endpoint and model match the specification.
- Painter: four requests, 142.328 s; Critic: one request, 12.995 s. The last Painter request, saved PNG, Critic request and submitted review reference the same image hash. The terminal journal event records completed/critic_approved.
- Visual inspection: round blue head, yellow eyes, red curved smile, thin dark antenna with gray tip, four gray bolt-like marks and translucent shadow on light-gray background. All requested elements recognizable, clean contrast and balanced simple composition. Critic score is subjective; no CONTINUE was needed and no later-round visual improvement can be inferred.
- Local HTTP/SSE checks and source/configuration matching are supported by the owner-supplied validator reports, not a second independently executed live HTTP session. No paid inference or local test rerun by the assistant.

