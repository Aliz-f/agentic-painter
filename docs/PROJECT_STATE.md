# Project state — handoff

Updated: 2026-12-06 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 frozen.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2) reviewed, [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47513172192), squash merged (daf6ac020e55e2f8c34e6c8c971ea37137eebb71); architecture frozen.
- Phase 02 [PR #3](https://github.com/Aliz-f/agentic-painter/pull/3) squash merged (6a2836378bb41b3822296125336a2c7db0b3077b); [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545280854) on uv 0.10.0 and 0.13.13 (18 offline tests). Provider settings are environment-driven; .env.example is blank; local text probe success subsequently reported by the owner on 2026-12-05 (see Phase 04 validation).
- Phase 03 [PR #4](https://github.com/Aliz-f/agentic-painter/pull/4) squash merged (3e9ea23a648d0de07ed2a7cad1190ea92e46fcbe); [final CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547788683) on both uv versions. Run-local Pillow RGB canvas, 14 primitives plus atomic batch, rendering options and immutable snapshots. Pillow 13.0.0 locked. ADK tool schemas and live selection were verified in Phase 05.
- Phase 04 [PR #5](https://github.com/Aliz-f/agentic-painter/pull/5) squash merged (d355e643014f21e43c459a638e9e1aa813937031); [final CI passed 128 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47550569876) on both uv versions. Actual PNG adapter, fresh/frozen supplier contract and randomized vision probe. Owner supplied local 128-test summary and reported successful text and vision probes on 2026-12-05; raw live outputs and hashes not independently inspected (see [VISION.md](VISION.md#validation-record)).
- Phase 05 [PR #6](https://github.com/Aliz-f/agentic-painter/pull/6) squash merged (97ae7d1d18500e4cb5c99ff749d2ecb15abef30d); [final CI passed 238 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47564634158) and [main CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47564718364). Final review fixes journal reuse isolation, malformed-data JSON serialization and documentation consistency.
- Phase 05 implementation: reusable native Painter LlmAgent; external prompt; same 14 primitives plus atomic scalar JSON batch; fresh actual PNG callback; strict engine validation, bounded argument recovery, run-local fallback; single Runner diagnostic with explicit budgets, optional observed revision PNGs, incremental safe trace, partial/final image and metrics. No dependency or architecture change. Full chronological evidence and limitations are in [PAINTER.md](PAINTER.md).
- Verified live evidence (owner-provided): completed landscape with 37/39 successful tools (264.77 s); completed scalar batch circle (one batch, two primitives, 14.92 s); completed sunset plus two complex checkpoints with 16/16 outer tools and 14/14 batches across those three runs. Later enhanced prompt benchmark: easy and medium completed; hard was a running checkpoint. Latest garden checkpoint (c94f26b7a94f46ea8c652824976e7b4a): 9/10 batches, 92 committed primitives, 31 repeated primitives, 496.115 s. Replayed exact rejected eleven-operation batch and fixed its negative polyline endpoint by bounded clipping. The terminal response of that run and real execution of the latest targeted endpoint fix are unverified. Context compaction was observed. Artistic quality, repetition and provider latency remain limitations, not reasons to claim universal success. Owner authorized closure based on existing completed live evidence and passing regression tests, without requiring another expensive full benchmark.
- Phase 06 branch feat/phase-06-critic: reusable Critic LlmAgent, round-bound immutable input, scalar submit_review tool, strict structured validation, store review before native exit_loop for STOP, no drawing or transfers, standalone image review diagnostic and offline native ADK tests. Owner supplied four successful live reviews of three distinct images: red circle and identical revision 1 STOP/10, garden CONTINUE/3, initial white canvas CONTINUE/0. Tuned feedback priority, preservation, spatial specificity, feasibility, prior-issue resolution and optional score bands; cap issues/suggestions at five and reject duplicate entries. Initial CI failed Ruff formatting in five files; fixes and regression tests added. [Tuned CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47566737386); 284 tests. Owner supplied four additional successful tuned reviews: circle STOP/10, blank CONTINUE/0, garden CONTINUE/3 with five ordered issues/suggestions, and simulated round 2 with resolved feedback STOP/10. Eight total reviews of three distinct images, all owner-reported. Actual multi-round refinement remains unverified. [Evidence-only CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47567161143). Owner authorized closure after final consistency review. The review separates transport decoding from persisted-field validation to avoid erroneous Unicode reserialization failures, preserves specific duplicate-key errors and adds regression tests. [PR #7](https://github.com/Aliz-f/agentic-painter/pull/7) was squash-merged at ca8e973641e0efd976d3ca980c582e8145cc0e92; [pre-merge CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47567593833) and [main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47567691365) passed with 286 tests on both uv versions.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Merged]
  B --> C[02 Foundation merged]
  C --> D[03 Canvas merged]
  D --> V[04 Vision validated]
  V --> P[05 Painter merged]
  P --> F[06 Critic merged]
  F --> L[07 workflow closure PR]
  L --> E[08 persistence next]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A,B,C,D,V,P,F,L done
  class E active
```

## Phase 07 closure

[PR #8](https://github.com/Aliz-f/agentic-painter/pull/8) implements the native ordered Painter–Critic loop, 200x200 real PNG input, immutable numbered artifacts, CLI, bounded execution, safe drawing/review recovery, comparative review, runtime provenance, and completion/offline evidence verification. [376-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47581637856) passed all three jobs on both uv versions with 376 tests, 54 warnings and 57 formatted Python files. The final closure review adds saved-review schema verification and reconciles stale documentation; check the current PR head and main CI for final results.

Owner-authorized closure on 2026-12-06: completed real easy/medium/hard runs demonstrate autonomous collaboration. Medium and hard terminal evidence shows two rounds and STOP in 12 and 17 prepared requests respectively; later medium 6e466e85d8ae43eeba2a971134df74e4 completed two rounds in 337.342 s, 22 requests, 69 primitives and zero tool/dispatch/review errors, with previous/current recorded image hashes agreeing. The images remain artistically limited and Critic approval can be overgenerous. Latest medium f507dc21694a4b7590f237f46b762814 reached round 4; final outcome not supplied. Complete history, exact evidence limits and observed failures are in [WORKFLOW.md](WORKFLOW.md). No fresh Lehmus run or original-byte local verifier output for the final revision was supplied. Owner authorizes merging based on existing real evidence, code review and passing CI; do not claim final submission P0 validation or artistic quality is complete. GitHub PR merge status is authoritative.

## Next action

After verifying PR #8 is merged and main CI is green, start Phase 08 from current main: SQLite/file persistence, event contract, one-active-run enforcement, isolation, restart reconciliation and explicit interrupted state. Do not start REST/SSE, UI or deployment early. Preserve the existing CLI/engine port, native agent order, dependency pins, and exact image contracts.

## Standing decisions
Local-only Docker Compose (two containers, React/Vite and FastAPI/Uvicorn), no Nginx or production services; modular monolith and lightweight Clean Architecture; ADK Generator–Critic loop; 200x200 real PNG input to both agents; Critic-only early stop or 30 rounds. REST/SSE, SQLite plus local files, Figma after backend. uv and Ruff; short-lived branches, reviewed PRs and CI; graphical diagrams in Markdown; minimize Codex usage; retain required requirements.txt. Full decisions: [ADR index](decisions/README.md).

## Blockers and pending validation

No known code or dependency blocker to Phase 07 closure, subject to final-head CI. Remaining validation: run the final merged version locally on campus/VPN, preserve original PNGs and logs, run the offline verifier, record real visual observations (including failures) and confirm assignment evidence before final delivery. Latest hard terminal artifacts and latest medium terminal outcome remain unsupplied. Existing two-round live evidence establishes collaboration, not guaranteed visual improvement. No model calls in CI. SQLite transactional storage, crash/restart reconciliation, web concurrency and Docker networking are later phases. Keep expected third-party warnings visible and course pins unchanged. Branch protection was not enabled at Phase 00/01 inspection; manually enforce PR approval and passing checks. Mermaid presence is checked, not rendered syntax.

## New chat / agent recovery
1. Open repository using connected GitHub access. Read root [AGENTS.md](../AGENTS.md) and this file.
2. Inspect main head, recent commits, active phase branch, open PRs and CI. If this file is outdated, trust verified GitHub state and reconcile it in the next PR.
3. Read [ROADMAP.md](ROADMAP.md), [SPEC.md](SPEC.md), relevant [requirements](REQUIREMENTS.md) and ADRs. Load only task-specific source/tests.
4. Summarize completed phases, active work, blockers and next action before changing anything. Use a phase branch and PR; never overwrite active work.
5. Update this document, roadmap, [changelog](../CHANGELOG.md) and any changed ADRs as part of the next PR.

Suggested new-chat prompt: Continue Agentic Painter (https://github.com/Aliz-f/agentic-painter). Read AGENTS.md and docs/PROJECT_STATE.md, verify main/open PRs/CI, recover the current phase and continue with the relevant specification and tests. Preserve decisions and minimize Codex usage.
