# Verification strategy and acceptance gates

Tests are specified before implementation. Phase 02 offline CI passed; Phase 03 implements T01 in the original and expanded canvas test suites (all 14 primitives, rendering options, deterministic patterns, batch rollback and original regression behavior); Phase 04 implements the isolated T02 image supplier, exact payload, replacement and actual ADK/LiteLlm adapter tests; 128 tests passed on both CI uv versions; owner supplied local pytest results and reported successful text/vision probes (see [validation record](VISION.md#validation-record)). Phase 05 adds actual pinned ADK/LiteLlm single-agent tool registration/execution, batch schema and rollback (scalar JSON transport superseded the original nested declaration), fresh canvas after tools, demo limits, visible-output and bundle tests. Live primitive tool selection and automatic batch fallback were observed in owner checkpoints. New tests replay flattened batch and exact coordinate-200 failures before native ADK validation, verify correction metrics, strict rejection and engine invariants. Completed real Painter execution is verified from the owner's final log and summary. Exact rejected batch arrays replay offline; the new scalar JSON transport has dedicated schema/replay/strict decoder tests. Live scalar batch execution is verified from the owner's simple and complex results. Final quality regressions cover opacity guidance, transient progress, unchanged calls, snapshot hashes, native two-call order, and reported token counts. The first quality benchmark completed easy and medium; hard was a running checkpoint. New regression fixtures replay the two failed medium batches with polygon vertices 215/205, verify bounded geometric clipping and strict rollback, plus time-aware guidance, repeated-operation audit and matched-pair compaction in actual ADK requests. 221 tests passed. The next garden checkpoint exposed a negative polyline endpoint; added exact eleven-operation batch and direct-call replay, boundary intersection tests, strict engine rejection and rollback tests. The latest hard terminal result and live endpoint recovery remain unverified follow-up evidence, not a Phase 05 merge gate after owner authorization. The closure review adds journal reuse and malformed-data serialization regression cases; see current head CI. Phase 05 merged with 238 passing tests and green main CI. Phase 06 adds schema validation, exact frozen Critic PNG transport, valid CONTINUE and STOP events, malformed feedback recovery, refusal of plain-text approval and a Critic-only native loop harness for state/round reset and escalation. Owner-reported live Critic validation passed four reviews of three distinct images. Final tuning adds priority-order preservation, list bounds, duplicate rejection, independent score/decision tests, prior-feedback transport, and model-limit diagnostic coverage. 284-test CI passed. Owner-reported tuned live retest passed all four diagnostics, including simulated prior-feedback resolution; eight assessments of three distinct images in total. Final consistency review adds Unicode persisted-review validation and duplicate JSON-key diagnostic regression tests. Evidence-only CI passed and owner authorized closure subject to final CI. Two-agent saved-round integration and real refinement remain outstanding. Consult [project state](PROJECT_STATE.md) for verified results. Deterministic CI uses a fake ADK-compatible model/adapter and fixtures, no Lehmus credentials, no paid inference, no Codex. Real provider behavior needs explicit local validation via university network/VPN.

```mermaid
flowchart TD
  U[Unit: canvas validation and state] --> I[Integration: ADK workflow and storage]
  I --> A[API/SSE contract tests]
  A --> F[Frontend component tests]
  F --> D[Compose build and smoke checks]
  D --> R[Manual real Lehmus run]
  R --> E[Inspect PNGs and transcript]
  E --> S[Submission gate]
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
| T12 | FR-01,04,05,10,11 | Real Lehmus via ADK vision/tool probe, complete run, manual visual assessment, README observations |

## CI gates
Phase 00: documentation structure check, relative doc links and Mermaid presence, conflict markers, secret patterns (baseline only; not full secret scanner). Phase 02 onward: from backend/, `uv lock --check`, `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked pytest`; compare a fresh runtime requirements export against the committed file and assert exact course pins. Later: frontend npm ci/lint/typecheck/test/build, Compose config/build; use changed-area checks where practical. Do not start live model in hosted CI. Lock dependencies and report failures, do not disable assertions to pass.

## Real-model acceptance
Verify pinned installed versions, text and image/tool support in ADK, both agents' image input, successful Critic termination or cap, PNG dimensions, ordered transcript, visible improvement. Compare actual first/middle/final images and document specific successes/failures and limitations. Run without manual edits to artwork or hardcoded round actions. Record actual run ID and sanitized evidence. Verify VPN connectivity from Docker separately. A mock run is not submission artwork.

## Phase 07 branch verification
New [workflow](WORKFLOW.md) tests exercise actual native ADK ordering, immediate STOP, two-round refinement, exact PNG identity, 30-round cap, review validation, failure/timeout/limit evidence, isolation and redaction using mocked LiteLLM completions. [code CI run 47569339686](https://github.com/Aliz-f/agentic-painter/actions/runs/47569339686) passed documentation, locked setup/export verification, Ruff lint/format and all 300 tests on both uv versions after a targeted formatting fix. Eleven expected LoopAgent deprecation warnings per test job; no pin changes. Owner initial live validation reported easy and hard approval, medium timeout and unfinished second-turn regression. See [live evidence](WORKFLOW.md#initial-live-evidence-2026-12-05). New tests verify native runtime handoff, distinct first/refinement and Critic limits, restart/occlusion rejection, repeated-state and invalid-tool termination, timeout and cancellation evidence, and separate native cap test with distinct image changes. See PR #8 checks for hardened-head CI. No hosted inference or claims of hardened live success.
