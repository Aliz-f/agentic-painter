# Implementation roadmap

Phase 00: merged ([PR #1](https://github.com/Aliz-f/agentic-painter/pull/1)). Phase 01: merged ([PR #2](https://github.com/Aliz-f/agentic-painter/pull/2)); architecture v1.0 frozen. Phase 02: merged ([PR #3](https://github.com/Aliz-f/agentic-painter/pull/3)); offline CI passed on both uv versions; owner subsequently reported successful text probe. Phase 03: merged ([PR #4](https://github.com/Aliz-f/agentic-painter/pull/4)); final CI passed 108 tests. Phase 04: merged ([PR #5](https://github.com/Aliz-f/agentic-painter/pull/5)); 128 tests passed in CI and locally; owner reported successful text and vision probes. Phase 05: Painter implementation and standalone demo in [PR #6](https://github.com/Aliz-f/agentic-painter/pull/6); 154 tests passed in code CI; owner's complex live attempt hit a limit; incremental diagnostic journal fix in review. Added fixes based on live numeric strings, flattened batch structures and exact coordinate-200 errors, with automatic fallback, audit metrics and improved instructions. Owner supplied a completed real painting (37/39 successful calls, 9 prepared requests, 264.77 s); both failed batches replay successfully offline. Scalar JSON transport replaces the deeply nested batch declaration; 205-test CI and successful live simple/complex batches verified. Enhanced prompt, self-review, budget guidance, serialized tool execution and optional snapshot/metric diagnostics added; 209-test CI passed. Owner benchmark exposed two out-of-bounds convex polygons in the medium run and inefficient repeated redraws in the running hard checkpoint. Added bounded edge clipping, exact replay tests, arc/targeted refinement guidance, repeat audit, time-aware finish recommendation and conservative request-only history compaction. 221-test CI passed; latest hard checkpoint exposed one negative polyline endpoint. Added bounded endpoint clipping and exact batch replay; [benchmark](PAINTER_BENCHMARK.md) and current review pending. Phases 06–14: not started. See [PROJECT_STATE.md](PROJECT_STATE.md) for live handoff; reconcile against GitHub.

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
