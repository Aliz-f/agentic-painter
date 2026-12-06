# Implementation roadmap

Phases 00–11 are merged. Phase 07 [PR #8](https://github.com/Aliz-f/agentic-painter/pull/8) delivered the native loop and CLI; [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47582992353) passed 378 tests on both uv versions. The engineering-readiness gate has a two-round, visibly improving and internally verified historical bundle under `examples/robot-portrait`, source-matched at readiness revision `8868b37`. Later key-quote, operation-brace, coordinate-scale and reversed-box compatibility fixes are verified offline to avoid consuming more provider credit; garden and mountain evidence and limitations are documented. Readiness [PR #9](https://github.com/Aliz-f/agentic-painter/pull/9) was squash-merged at 4af5dc024bebf9f46689189ee23addef4d9cf847 after 419-test CI. [PR #10](https://github.com/Aliz-f/agentic-painter/pull/10) adds recovery across sibling calls and rounds, explicit normalized-coordinate batches and separate counted batch failures; [431-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47642298440) passed. [PR #10](https://github.com/Aliz-f/agentic-painter/pull/10) merged at `1a0d729f6da472d2091a9bb6bab6a61822f09d4a` after [431-test CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47645004268) (72 warnings on each uv version). Main-specific workflow runs were not returned by the connector at Phase 08 start; the tested pre-merge head is the verified baseline. [PR #11](https://github.com/Aliz-f/agentic-painter/pull/11) was squash-merged at `111f833ac20e9a4571a6d17f95853bc2535de52f` after [458-test final CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47656937467); [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47657127807) passed all jobs. [PR #12](https://github.com/Aliz-f/agentic-painter/pull/12) was squash-merged at `d00e7bf10c747364f8846d55f0b43101a1a5a9b0` after [493-test review CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47660855988); [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47661046428) passed all jobs. Phase 10 [PR #13](https://github.com/Aliz-f/agentic-painter/pull/13), branch `test/phase-10-backend`: adds actual Uvicorn subprocess TCP/HTTP/SSE tests using isolated temporary stores and an offline completion fixture, cross-process start exclusion, process kill/restart with retained reviewed image, graceful shutdown, provider timeout/failure and strict read-only HTTP evidence acceptance. No agent, prompt, schema or dependency changes. The first CI attempt stopped at an unused import before tests; corrected and added negative ZIP/SSE/CLI tests. [504-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47662996924) passed all three jobs (504 tests, 89 warnings per uv version). Owner live acceptance and supplied-artifact inspection succeeded; see [backend validation](BACKEND_VALIDATION.md). No new model requests by the assistant or CI. [PR #13](https://github.com/Aliz-f/agentic-painter/pull/13) was owner-authorized and squash-merged at `cbc217fa0e24b436b8209f951b7bf834ff545bc5` after [final-head CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47665265864); [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47665513627) passed all three jobs, 504 tests and 89 warnings per uv version. Phase 10 closed. Replace the exposed credential before further live requests. Final P0 delivery requires a fresh run on final source with both strict verification flags and visual inspection; this is deferred to delivery validation, not waived. Phase 11 closed: [PR #14](https://github.com/Aliz-f/agentic-painter/pull/14) owner-authorized and squash-merged at `faa0279a4a53e7593695a9780fa0bfca157ea1b8` after [final-head CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672283010) passed at `03f0af302243e566cdb35704c1a15f9bf0cc0312`. [Post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672571168) passed all three jobs (504 tests and 89 warnings per backend job, 75 formatted Python files, 34 documentation files, historical evidence verified). PR and main trees match. Owner approved the frozen Figma file, all 15 high-fidelity frames, and retaining 12 labeled artwork preview slots without sample images. No runtime changes. See [frontend specification](FRONTEND.md) and [frozen design handoff](UI_DESIGN.md). Phase 12.1 authorized for preparation only on `feat/phase-12-frontend` from verified main. [Figma Make handoff](FIGMA_MAKE.md) contains the master prompt, staged generation instructions, exact API mapping and export/review gate. Figma Make project not created, no frontend implementation, no code imported, no new dependencies, no Codex, no paid generation or inference. Next: owner runs Make with approved design references and returns source ZIP for review; do not generate or integrate code on this branch until separately authorized. Phase 13–14 not started. Credential rotation and final-current-source evidence remain open. Phase 12.1 preparation active; Phases 12.2–12.6 and 13–14 have not started. Real-model acceptance remains distinct from deterministic integration tests. See [PROJECT_STATE.md](PROJECT_STATE.md).

Each phase is a small PR from current main, reviewed before squash merge. Phase 00 establishes proposed requirements and architecture; Phase 01 reviews/freezes v1.0 and resolves design questions. Do not start coding until scope is agreed.

```mermaid
flowchart TD
  A[00 Specification draft] --> B[01 Review and freeze]
  B --> C[02 Foundation and model probe]
  C --> D[03 Canvas tools]
  D --> E[04 Vision]
  E --> F[05 Painter]
  F --> G[06 Critic]
  G --> H[07 ADK loop and CLI]
  H --> P[Engineering readiness: verified historical evidence and CI]
  P --> I[08 Persistence and events]
  I --> J[09 REST and SSE]
  J --> K[10 Backend validation]
  K --> L[11 Figma]
  L --> M[12 React]
  M --> N[13 Local Compose and delivery checks]
  N --> O[14 Final P0 live acceptance and README]
```

| Phase | Branch suggestion | Exit criterion |
|---|---|---|
| 00 | docs/phase-00-specification | Draft specification, diagrams, workflow and initial docs CI |
| 01 | docs/phase-01-architecture-freeze | Approved architecture baseline; context handoff, ADRs, uv/Ruff decisions and unresolved validation items |
| 02 | feat/phase-02-foundation | uv project, Python 3.11, exact course pins, committed lock and pip export, Ruff/pytest, config, ADK model probe; backend CI |
| 03 | feat/phase-03-canvas | Tested 200x200 canvas, 14 primitives, atomic batch, rendering options and validation |
| 04 | feat/phase-04-vision | Actual PNG input verified with ADK adapter and real model |
| 05 | feat/phase-05-painter | Painter with actual PNG and validated tool schemas; native ADK execution, bounded demo, saved PNG/trace and real autonomous drawing evidence |
| 06 | feat/phase-06-critic | Visual feedback and Critic-only termination mechanism |
| 07 | feat/phase-07-workflow | P0 CLI run, numbered images, logs, loop/cap tests and real evidence |
| Readiness gate | fix/pre-phase-08-readiness, fix/painter-response-recovery | Verified historical live bundle, deterministic regression tests, CI and owner-approved merge |
| 08 | feat/phase-08-storage | SQLite/file persistence, event contract, isolation, restart status |
| 09 | feat/phase-09-api | FastAPI REST/SSE, replay and export |
| 10 | test/phase-10-backend | Integration and real model validation |
| 11 | design/phase-11-figma | Reviewed Figma screens and components tied to API |
| 12 | feat/phase-12-frontend | React/Vite dashboard, UI tests and frontend CI |
| 13 | build/phase-13-compose | Two-container local Compose, builds and smoke checks |
| 14 | docs/phase-14-delivery | Final-current-source real outputs, strict assignment configuration verification, README observations, ZIP/repo submission |

P0 is the critical path. Deliver CLI first before Figma or UI. Optional P2 only after required functionality. Avoid introducing extra services or features without ADR. Do not use Codex to regenerate the whole repository between phases.
