# Implementation roadmap

Phase 00: merged ([PR #1](https://github.com/Aliz-f/agentic-painter/pull/1)). Phase 01: merged ([PR #2](https://github.com/Aliz-f/agentic-painter/pull/2)); architecture v1.0 frozen. Phase 02: merged ([PR #3](https://github.com/Aliz-f/agentic-painter/pull/3)); offline CI passed on both uv versions; owner subsequently reported successful text probe. Phase 03: merged ([PR #4](https://github.com/Aliz-f/agentic-painter/pull/4)); final CI passed 108 tests. Phase 04: merged ([PR #5](https://github.com/Aliz-f/agentic-painter/pull/5)); 128 tests passed in CI and locally; owner reported successful text and vision probes. Phase 05: merged ([PR #6](https://github.com/Aliz-f/agentic-painter/pull/6)); 238 tests passed and main CI green, live autonomous painting and scalar batch execution verified. Latest hard terminal result and final endpoint fix live validation remain follow-up evidence. Phase 06: merged ([PR #7](https://github.com/Aliz-f/agentic-painter/pull/7)); 286 tests and main CI passed. Eight owner-reported standalone live reviews of three distinct images. Phase 07: implementation on feat/phase-07-workflow; native loop and CLI; initial 300-test CI passed; owner real runs confirm native orchestration but exposed excessive tool use, timeout and visual regression/overapproval. Hardened per-turn guard, watchdog, preservation policy and regression tests in PR #8; 325-test hardening CI passed; interim easy STOP, medium/hard incomplete, targeted batch retry fixes passed 338 tests. Medium interrupted at Critic retry cap; hard reached three valid CONTINUE reviews. Flat typed Critic submission and retry diagnostics added. Current-head CI and full local retest required before merge. Phases 08–14: not started. See [PROJECT_STATE.md](PROJECT_STATE.md) for live handoff; reconcile against GitHub.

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
  H --> I[08 Persistence and events]
  I --> J[09 REST and SSE]
  J --> K[10 Backend validation]
  K --> L[11 Figma]
  L --> M[12 React]
  M --> N[13 Local Compose and delivery checks]
  N --> O[14 Final verification and README]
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
| 08 | feat/phase-08-storage | SQLite/file persistence, event contract, isolation, restart status |
| 09 | feat/phase-09-api | FastAPI REST/SSE, replay and export |
| 10 | test/phase-10-backend | Integration and real model validation |
| 11 | design/phase-11-figma | Reviewed Figma screens and components tied to API |
| 12 | feat/phase-12-frontend | React/Vite dashboard, UI tests and frontend CI |
| 13 | build/phase-13-compose | Two-container local Compose, builds and smoke checks |
| 14 | docs/phase-14-delivery | Final real outputs, README observations, ZIP/repo submission |

P0 is the critical path. Deliver CLI first before Figma or UI. Optional P2 only after required functionality. Avoid introducing extra services or features without ADR. Do not use Codex to regenerate the whole repository between phases.


Phase 07 follow-up: typed review transport passed 348 tests; request-only Critic context isolation and rejection metrics added. 352-test isolated-context CI passed; subsequent medium and hard owner terminal results show two reviewed rounds and STOP for each (12 and 17 model requests). Remaining avoidable review-field and background-reset rejections addressed with explicit per-request contract/guard guidance; current-head CI, original images/logs and local retest pending. No merge or Phase 08 work yet.

Phase 07 follow-up: 356-test CI passed; next owner runs reached round 2. Targeted two-base initial allowance and direct-only batch recovery implemented, with current-head CI and local retest pending. No merge or Phase 08 work.

Phase 07 follow-up: actual two-round execution verified but quality regressions observed; bounded prior-image comparison, repair context and failed-call accounting added. Current-head CI and local visual validation pending; no merge or Phase 08 work.

Phase 07 engineering closure: prior 360-test CI passed; owner latest medium completed cleanly with two rounds but weak artwork. Runtime provenance, fresh checkpoints and completion/trace integrity verifier added, with regression cases. Current-head CI and local verification pending. Owner approval required before merge.

Phase 07 follow-up: explicit refinement pixel-budget context, direct-only recovery after a rejected oversized batch, and interior polyline diagnostics. Prior 375-test CI passed; latest CI and live acceptance pending. No merge or Phase 08 work.
