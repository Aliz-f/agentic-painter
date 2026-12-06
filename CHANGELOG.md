# Changelog

Phase-based history. Entries on a pending branch describe proposed changes, not merged releases. GitHub merge state is authoritative.

```mermaid
flowchart LR
  A[Phase 00 baseline merged] --> B[Phase 01 merged]
  B --> C[Phase 02 merged]
  C --> D[Phase 03 merged]
  D --> E[Phase 04 merged]
  E --> F[Phase 05 Painter merged]
  F --> G[Phase 06 Critic merged]
  G --> H[Phase 07 workflow closure]
  H --> I[Pre-Phase 08 assignment readiness]
```

## Pre-Phase 08 assignment readiness

- Reconcile Phase 07 with merged PR #8 and post-merge main CI (378 tests, 56 expected warnings per uv version); correct stale state, roadmap, testing and ADR status text.
- Populate `.env.example` with the non-secret required model and API endpoint while retaining a blank key; improve invalid CLI request diagnostics.
- Add an explicit current-source evidence gate before Phase 08, clarify README design rationale and official run settings, and document the application run-service, filesystem/SQLite consistency and SSE replay/live boundaries required by later phases.
- Live acceptance found that optional two-image Critic context could make the provider judge the previous image. Production workflow now supplies one exact current PNG plus textual prior feedback; prompt and regression tests reinforce preservation checks.
- Curate final current-source robot portrait evidence: two rounds, nine requests, localized antenna/smile improvement, genuine CONTINUE then STOP, full PNG/review/conversation/event bundle, and passing current-source verifier. Historical landscape failures remain documented. Credential replacement remains an external owner/issuer action.
- Repair the exact observed `"width":2,x1":...` batch typo only for allowlisted drawing fields, then retain strict JSON/schema/atomic canvas validation. Native offline replay proves the successful batch no longer needs a paid recovery request; malformed unknown, incomplete and duplicate-key payloads remain rejected. No Lehmus call was made, so curated live evidence remains tied honestly to source revision `8868b37`.
- Analyze completed ten-round garden run fcf2eeb6ce85422598959f5f41fdda1c (63 requests): retain atomic rejection of y=300/400 polylines and x/y=280..720 rectangle coordinates, but report exact fields/vertices and safe boundary intersections and include structured 200x200 context. Narrowly unwrap the observed redundantly quoted valid hex color. Add an explicit STOP review example with mandatory empty arrays while preserving strict no-inferred-approval validation. Record the overgenerous STOP/9 visual limitation. Offline native replay only; no additional Lehmus credit used.
- Replay mountain run 53d7d41bd9c941df86387338449e5570's exact five-operation payload and restore only missing outer operation-closing braces before strict reparse/validation. Remove the one-request batch hiding policy after it caused the next valid corrected batch to fail as unavailable; retain permanent removal after two consecutive failures. The old-code process was not altered and later completed after two rounds and 14 requests with STOP/10; its bundle passes internal verification but predates the fix. Offline native replay only; no additional Lehmus credit used.
- Replay completed garden run 9144a1e90ef34321bded056625ceb4cb's exact reversed-arc box. Sort and log reversed corner pairs only for box-region tools at the ADK adapter, retain strict direct canvas validation and atomic batches, and add exact native-run/direct-engine regressions. Reconcile the completed mountain and garden terminal evidence. Offline validation only; no additional Lehmus credit used.

## Phase 07 — Native workflow and CLI (closure PR #8, 2026-12-06)

- One native ADK LoopAgent with ordered Painter and Critic, 30-round cap and validated Critic-only early STOP; exact saved PNG review binding and bounded previous-image comparison. Reusable application port and local CLI, immutable numbered PNG/review artifacts, visible conversation and ordered event journal.
- Per-agent request/time/tool/primitive budgets, runtime-authored bounded Painter handoff, watchdog/cancellation handling, repetition/stagnation detection, initial background layering, atomic preview and 35% refinement pixel-change guard, explicit net pixel diagnostics.
- Strict batch normalization and direct-only recovery, two-failure fallback, precise coordinate errors, typed Critic review fields with legacy compatibility, isolated retry context, previous-image reference and repair guidance. Full logs retained; no fabricated review or arbitrary score threshold.
- Runtime provenance, fresh progress checkpoints, accurate tool/dispatch accounting, completion integrity check and offline original-bundle verifier. Closure review independently validates the stored review schema.
- [376-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47581637856) passed both uv versions (376 tests, 54 warnings each), then [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47582992353) passed 378 tests and 56 expected warnings on both versions. Initial formatting and regression failures corrected throughout development. Owner authorized closure based on existing live evidence and verified CI. Real medium/hard multi-round STOP was demonstrated; weak composition and overgenerous Critic scores remain limitations. Detailed chronology in [WORKFLOW.md](docs/WORKFLOW.md). No new dependencies, model or architecture changes; no hosted inference or Codex.

## Phase 06 — Critic agent (merged in PR #7, 2026-12-05)

- Add independent native ADK Critic using the same model, immutable round PNG and structured task context; only submit_review tool, no drawing or transfers. Validate feedback fields, current round, decision and optional score; persist review and exact image hash before native exit_loop on STOP. CONTINUE ends only the current Critic turn. Invalid or missing review cannot silently approve. Standalone bounded diagnostic with exact input image, review and visible trace, shared secret-redaction helper, native ADK replay and escalation tests. No dependency or architecture change; owner reported four successful live reviews: completed circle and identical revision STOP/10, garden CONTINUE/3, white canvas CONTINUE/0. Tune prioritization, feasible spatial repairs, preservation and prior-feedback resolution; add optional score bands, cap issues/suggestions at five, reject duplicate entries, classify model-call limit interruptions, and correct initial Ruff formatting failures. 284-test CI passed on both uv versions. Four tuned live follow-up reviews passed: completed circle STOP/10, blank CONTINUE/0, garden CONTINUE/3 and simulated resolved-feedback round 2 STOP/10. Evidence documented; evidence-only CI passed. Owner authorized closure. Final consistency review fixes Unicode review revalidation, specific duplicate-key errors and documentation handoff. Final pre-merge and main CI passed with 286 tests. Phase 07 implements the two-agent workflow.

## Phase 05 — Painter agent (merged 2026-12-05)
- Add reusable ADK Painter factory, instruction file, run-local drawing tools and fresh image callback; subject/style/feedback input.
- Expose fourteen primitives and scalar JSON batch through FunctionTool; optional no-batch compatibility switch. Native ADK Runner demo with explicit execution budgets, safe trace, exact PNG and unique output bundle; reject false success.
- Add pin-specific offline tool execution/schema and CLI/output tests. [Code CI passed 154 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47551912728) on both uv versions. Corrected initial Ruff formatting and native ADK limit-error event handling; added actual runner tool-budget/timeout tests. Owner reported complex live attempt hit an unspecified limit with no logs. Add incremental local trace and partial canvas checkpoints, progress output, precise interruption reasons and budget guidance. Keep incomplete runs non-successful. Owner's next live checkpoint confirmed 4 successful primitives of 19 calls; 14 batch errors from numeric-string arguments and one direct out-of-bounds gradient. Added signature-based batch normalization, strict bounds, automatic fallback after two consecutive batch errors, stronger prompt and terminal error detail. [179 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47555485760). Next live checkpoint confirmed 29 successes of 35 calls and automatic batch fallback. Added structural normalization before native ADK validation, narrow 200-to-199 coordinate recovery for both primitive and batch calls, correction audit, separate batch metrics, full canonical prompt example and more efficient shape guidance. [187 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47556627227). Owner supplied completed live painting evidence: 37/39 successful calls, 9 prepared requests, 264.77 s; two failed batches despite valid serialized payloads. Exact replay tests passed offline. Replace the nested declaration with scalar bounded JSON transport and retain legacy compatibility and fallback. [205 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47557980095); owner supplied successful simple and complex scalar batches (14/14 complex batches, 16/16 outer tools and 95 committed primitive operations across three complex examples; two were running checkpoints). Added composition/lighting/self-review guidance, transient budget context, serialized drawing adapter, tool/response timing, reported token totals, context-size measurement, unchanged-tool count, prompt hash, optional checkpoint snapshots and consolidated journal persistence. Strictly reject invalid UTF-8 batch text. [209-test CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47560013778). Owner benchmark: easy completed 1/1, medium completed 10/12 tools (two overflowing polygons), hard running checkpoint 11/11 batches, 105 primitives. Add bounded geometric convex polygon clipping at ADK boundary, exact failed-batch replay fixtures, upper-arc guidance, focused refinement, repeated primitive audit, latency-aware finish recommendation and conservative request-only compaction. [221-test CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47561721667). Owner's next hard checkpoint had one rejected batch containing a polyline endpoint at x=-10. Add bounded geometric terminal polyline clipping, exact batch replay and strict rollback regressions. [235-test pre-closure CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47563260332). Owner authorized closure without another live benchmark. Final review aligns docs with the scalar transport and existing live evidence; fixes journal reuse, malformed-data JSON logging and completion reason consistency. Latest endpoint fix is verified offline, not yet live; latest hard checkpoint terminal result remains unknown. No new dependency or Codex.
- [Painter documentation](docs/PAINTER.md).

## Phase 04 — multimodal integration (merged 2026-12-05)
- [PR #5](https://github.com/Aliz-f/agentic-painter/pull/5), squash merge d355e643014f21e43c459a638e9e1aa813937031; [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47550569876).
- Add validated exact-byte PNG parts and SHA-256, run-local before-model callback with fresh/frozen image suppliers, replacement of only owned image context.
- Add actual pinned LiteLlm converter and ADK Runner/client-boundary offline regression tests; opt-in randomized color vision probe. No new dependencies or live CI calls. [CI passed 128 tests on both uv versions](https://github.com/Aliz-f/agentic-painter/actions/runs/47549048418); owner shared local pytest summary (128 passed, 3 warnings in 4.27 s) and reported successful text and randomized vision probes. Exact live output and hashes not provided; see [validation record](docs/VISION.md#validation-record).
- [Vision documentation](docs/VISION.md).

## Phase 03 — canvas engine (merged 2026-12-05)
- [PR #4](https://github.com/Aliz-f/agentic-painter/pull/4), squash merge 3e9ea23a648d0de07ed2a7cad1190ea92e46fcbe; [final CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547788683).
- Add a run-local 200x200 RGB Pillow canvas with immutable PNG snapshots, revision tracking, six original generic drawing primitives and atomic validation.
- Add typed, JSON-friendly drawing tool adapter and offline tests for pixel output, invalid inputs, isolation and tool contracts.
- Declare Pillow as a direct runtime dependency; [regenerated lock/export](https://github.com/Aliz-f/agentic-painter/actions/runs/47545736080) pins Pillow 13.0.0 and preserves both course pins; temporary branch-scoped workflow removed. Verify regular CI before merge.
- Owner-approved extension: eight advanced drawing primitives, atomic 1..20-operation batch, opacity, 4x optional anti-aliasing, outline/rotation, brush hardness and deterministic seeded patterns. Separate validation, geometry, effects and rendering modules. No new dependency; original defaults preserved; expanded regression tests added. Original [59 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545858999); [Expanded CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547668985); replace deprecated test pixel iterator with channel bytes, verify final CI before merge.
- [Canvas documentation](docs/CANVAS.md).

## Phase 02 — foundation (merged 2026-12-05)
- [PR #3](https://github.com/Aliz-f/agentic-painter/pull/3), squash merge 6a2836378bb41b3822296125336a2c7db0b3077b; [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545280854); text probe success subsequently reported during Phase 04.
- Add backend project configuration (uv >=0.10.0,<1.0, Python 3.11, required course pins), Ruff/pytest, safe configuration, ADK model factory, text probe and offline tests.
- Add backend CI and reproducible dependency export workflow; initial lock and export generated by GitHub Actions; [offline CI passed on both uv versions](https://github.com/Aliz-f/agentic-painter/actions/runs/47545129718); live provider validation remains outstanding.
- Owner review: externalize MODEL_ID and API_BASE alongside LEHMUS_API_KEY; validate missing/blank fields, environment precedence, factory forwarding and alternative values; support uv 0.13.13 without downgrading. All .env.example entries are blank placeholders; configure course values locally. Ignore .idea/ IDE metadata.
- [Foundation instructions](docs/FOUNDATION.md).

## Phase 01 — architecture freeze (merged 2026-12-05)
- [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2), squash merge daf6ac020e55e2f8c34e6c8c971ea37137eebb71; CI passed.
- Added project handoff, ADR index and decision records, changelog, session recovery process.
- Chose uv, a committed lock and generated pip-compatible requirements export policy; Ruff lint/format.
- Updated requirements, architecture, development, roadmap and testing documentation and expanded documentation CI checks.
- No runtime functionality, dependency resolution, live model results or deployment claimed.

## Phase 00 — specification (merged 2026-12-05)
- [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1), squash merge 067d87f498ae663df46c496fdb938fe68774ca63.
- Defined course and local application requirements, architecture, agent roles, API, data model, tests, roadmap, Git conventions and low-Codex strategy.
- Added documentation checker, PR template, repository AGENTS.md and ignore rules.
- [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427).
