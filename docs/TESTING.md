# Verification strategy and acceptance gates

Phases 02–07 provide deterministic tests for the pinned dependencies, canvas, image transport, both LlmAgents, native loop order, feedback transfer, Critic-only STOP, 30-round cap, evidence integrity, failure handling and CLI validation. Historical live runs demonstrate real provider tool/vision use and multi-round collaboration. The curated acceptance run matched readiness source revision `8868b37`; a subsequent batch compatibility delta is verified offline to conserve provider credit. Deterministic CI replaces only the external completion with fixtures; it never receives Lehmus credentials or performs inference. Consult [project state](PROJECT_STATE.md) and [workflow evidence](WORKFLOW.md) for exact live limitations.

```mermaid
flowchart TD
  U[Unit: canvas validation and state] --> I[Integration: native ADK workflow]
  I --> H[Verify historical live bundle in CI]
  H --> P[Engineering readiness and Phase 08]
  P --> R[Final-source real Lehmus acceptance run]
  R --> V[Verify source and recorded assignment configuration]
  V --> E[Inspect first middle final PNGs]
  E --> S[Final submission bundle]
```

| Test | Requirement | Expected |
|---|---|---|
| T01 | FR-02,03 | Canvas starts 200x200; each valid tool changes expected pixels; invalid args leave bytes unchanged |
| T02 | FR-04 | Painter starts with image/png Part; later sees updated PNG; Critic image hash equals saved round PNG |
| T03 | FR-05,06 | Fake model triggers tool calls, actionable critique and next Painter receives latest feedback; exact ordered turns |
| T04 | FR-07 | Critic-only stop on selected round; no subsequent Painter |
| T05 | FR-07 | Continue-only Critic runs exactly 30 rounds; final reason cap |
| T06 | FR-08,09 | One immutable PNG per Painter turn, full visible message/tool log, chronological IDs |
| T07 | NFR-02,04,05 | Two runs isolated; concurrent start 409; restart and simulated failure persist correct state |
| T08 | FR-12,13 | API schemas, validation, SSE replay/no gaps, disconnect independence |
| T09 | FR-14,16 | UI displays current image and historical rounds, feedback, tool states, keyboard access |
| T10 | FR-15,NFR-01 | ZIP complete, no secrets or unsafe paths |
| T11 | FR-17,NFR-03 | Compose starts both services, host binding only localhost, durable data |
| T12 | FR-01,04,05,10,11 | Real Lehmus via ADK vision/tool run, complete evidence, manual visual assessment, README observations |

## CI gates

Run `python3 scripts/check_docs.py` from the repository root. From `backend/`, run `uv lock --check`, `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest`. Compare a fresh runtime requirements export against the committed file and assert the exact course pins. Verify the checked-in historical robot bundle with `uv run --locked python -m app.verify_run ../examples/robot-portrait` in CI; never require a current source match for that historical bundle. Later phases add frontend and Compose gates. Hosted CI must never call Lehmus.

[Post-merge Phase 07 main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47582992353) passed documentation, lock/export verification, Ruff and 378 tests with 56 expected LoopAgent deprecation warnings on each supported uv version. Offline tests verify native ordering, immediate STOP, two-round refinement, exact PNG identity, 30-round cap, review validation, failure/timeout/limit evidence, isolation, redaction, runtime provenance, persisted review schema and bundle tamper detection.

Initial pre-Phase 08 verification passed 394 tests with 58 expected warnings and 58 formatted Python files. The added coverage checks actionable invalid-request output, opt-in current-source rejection for historical bundles, single-current-image Critic requests in multi-round workflow execution, allowlisted missing-key-quote and missing-operation-brace repair without extra retries, exact redundant valid-color unwrapping, 1000-scale coordinate rejection/recovery, actionable far/interior polyline diagnostics, corrected-batch availability after one failure and permanent removal after two. Exact native replay also verifies logged reversed-box normalization at the adapter while a direct strict-engine call rejects it. Unknown, incomplete, duplicate-key and out-of-range payloads remain rejected without canvas mutation.

## Engineering readiness versus final real-model acceptance

The Phase 08 engineering gate uses the existing historical robot run, independent internal verification and passing regression tests, plus owner-approved merge. It does not require another paid inference call. This does not complete final P0 delivery validation. The final run must use a replacement credential and match the delivery source and recorded assignment configuration.

Use the current source and required model from a university-network/VPN environment. Preserve the generated original files. Verify the bundle with `python -m app.verify_run RUN_DIRECTORY --require-current-source --require-assignment` and inspect every numbered PNG. Confirm actual feedback application, genuine STOP or 30-round completion, image dimensions, hashes, ordering and complete visible transcript. Compare first/middle/final images and document specific successes, regressions and limitations. A mock run, internally consistent historical run, score alone, or chat-transcoded preview is not final submission artwork.

The assignment flag checks recorded course model and exact endpoint, lock hash, minimum Python and exact ADK/LiteLLM and locked Pillow versions. It does not attest provider authenticity, all transitive package versions or artistic quality. Historical bundles without endpoint/lock metadata pass internal verification only. Review follow-up adds runtime error sanitization tests, staged repair/negative cases, historical bundle CI and recorded configuration mismatch tests. See PR #9 current-head CI for results.

Timeout follow-up regression coverage: current Painter turn exchanges retained while old summaries and tool history excluded, full transcript and exact images preserved, handoff when a full configured request cannot fit the remaining hard turn deadline, and atomic rejection of an exact observed invalid Bezier vertex. No provider calls; actual latency and visual quality remain live validation tasks.

Closure review: [416-test readiness CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47634041805) passed 416 tests, 66 warnings and Ruff formatting of 58 files on both uv versions, plus the historical robot verifier. One initial test incorrectly expected native stage metadata from a direct call; its native replay was corrected. Final review adds three regressions for subject/style agreement with the original user event and refinement-start continuity with the preceding saved PNG. The owner reported satisfactory behavior and authorized merge after review and green CI; no new final original bundle was supplied. GitHub final-head CI is authoritative. Final-current-source live evidence and manual visual inspection remain delivery tasks.

Post-readiness recovery follow-up: native replay of four sibling invalid batches followed by a corrected batch (breaker stays available), eight sibling invalid direct calls followed by forced handoff and recovery on the next round, and unit coverage of per-response deferral and unresolved diagnostic lifecycle. Retain strict coordinate bounds, actual PNG continuity and evidence verification. Actual provider behavior requires local retest.

Additional PR #10 regression coverage: explicit normalized position conversion including endpoints, nested points and unchanged sizes/angles; invalid normalized inputs and unknown spaces reject atomically; typed coordinate errors do not advance the transport breaker; native replay of separate repeated out-of-range batches followed by direct-coordinate rejection and a valid explicit normalized batch in the next round, preserving full trace and verified PNGs. No provider calls.

Normalized-coordinate follow-up: first full CI and owner local pytest both reported 428 passed, 2 failed, 72 warnings. The two failures were old contract assertions (standalone fallback used a coordinate-range error; prompt test demanded the former blanket prohibition of normalized planning). Preserve the real fallback integration test using missing required arguments, assert the explicit normalized/pixel prompt contract, and independently exercise two rejected untagged coordinate calls followed by a successful explicit normalized batch in the standalone native runner, verifying unchanged rejected images, exact mapped pixel and retained batch availability. [431-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47642298440) passed all jobs, 431 tests and 72 warnings on each uv version.

PR #10 closure: Owner-provided running checkpoint 22da558be13345c689cea8dcbe545ea7: 28 prepared requests, six valid CONTINUE reviews, 17 successful and four rejected outer drawing calls (three coordinate-range errors and one malformed JSON). Round 5 recovered on its next request; round 7 handed off for stagnant canvas after three rejected calls. Batch remained available. The excerpt ends at the round 7 Critic request, so terminal status, actual use of the normalized envelope, exact PNG integrity and visual improvement are unverified. [PR #10](https://github.com/Aliz-f/agentic-painter/pull/10) is owner-authorized for squash merge after final consistency review and green CI. [431-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47642298440) passed both uv versions with 431 tests and 72 warnings per job, plus historical robot evidence verification. The final closure change is documentation-only; GitHub final-head CI and merge status are authoritative. Engineering readiness is satisfied by the existing verified historical robot evidence, regression coverage and observed live recovery; final-current-source live completion, strict assignment verification and manual image inspection remain delivery requirements. No new provider calls or Phase 08 implementation.

## Phase 08 persistence tests (branch)

Trace NFR-01/02/04/05/06 and FR-08/09. Existing native workflow tests now exercise durable storage, with run-directory discovery excluding database files. Additional tests cover exact persisted PNG/review identity and summary, ordered event pagination, queued and competing reservations, subprocess lock conflict and abrupt process death, restart interruption, orphan/temp quarantine, missing/corrupted referenced artifacts, projection rebuild, legacy directory preservation, rollback of snapshot metadata/event on invalid hash, immutable writes, foreign keys/active uniqueness, path validation, layout isolation and DB secret redaction. Tests mock only model completions and use real local SQLite/files/locks. Historical evidence CI remains unchanged. Initial [443-test CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47646418114) passed on both uv versions (443 tests, 77 warnings, 63 formatted Python files). Four formatting differences were corrected before this run. Additional regressions simulate post-terminal-commit projection failure, restart after a committed review but before summary checkpoint, and a competing start while the native model awaits. Final-head CI pending; no real inference required for this phase.

Owner fresh-history query reproduced `sqlite3.OperationalError: no such table: painting_run` before the first persisted run. Follow-up adds five parameterized regression cases for absent/empty database history, detail-first initialization, read-only behavior during and after ownership, wrong layout and unsupported schema rejection. Final 446-test implementation CI passed both uv versions before this follow-up; [451-test CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47653795242) passed all jobs.

Final Phase 08 review: [451-test CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47653795242) passed both uv versions (451 tests, 79 warnings each, historical evidence verified). Owner reported successful local validation; no original new bundle or database was supplied for independent inspection. Review fixes round completion ordering/uniqueness and terminal validation, cumulative artifact-integrity summary (including v1 backfill), consistent unknown-run reads and future terminal SSE replay documentation. Seven additional regression tests; final-head CI pending. No new model requests, schema migration, dependency changes or Phase 09 implementation.
