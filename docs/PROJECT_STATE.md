# Project state — handoff

Updated: 2026-12-05 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 frozen.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2) reviewed, [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47513172192), squash merged (daf6ac020e55e2f8c34e6c8c971ea37137eebb71); architecture frozen.
- Phase 02 [PR #3](https://github.com/Aliz-f/agentic-painter/pull/3) squash merged (6a2836378bb41b3822296125336a2c7db0b3077b); [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545280854) on uv 0.10.0 and 0.13.13 (18 offline tests). Provider settings are environment-driven; .env.example is blank; local text probe success subsequently reported by the owner on 2026-12-05 (see Phase 04 validation).
- Phase 03 [PR #4](https://github.com/Aliz-f/agentic-painter/pull/4) squash merged (3e9ea23a648d0de07ed2a7cad1190ea92e46fcbe); [final CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547788683) on both uv versions. Run-local Pillow RGB canvas, 14 primitives plus atomic batch, rendering options and immutable snapshots. Pillow 13.0.0 locked. ADK tool schemas and live selection remain Phase 05.
- Phase 04 branch feat/phase-04-vision: actual PNG part validation and run-local before-model callback, fresh/frozen supplier contract, bounded owned image context, pinned adapter regression and randomized live diagnostic. [PR #5](https://github.com/Aliz-f/agentic-painter/pull/5) passed [CI with 128 tests on both uv versions](https://github.com/Aliz-f/agentic-painter/actions/runs/47549048418). Owner reported 128 local tests passed (3 third-party warnings, 4.27 s) and successful local commands including text and vision probes on 2026-12-05. Raw live probe output/hashes were not shared; record this as owner-reported validation, not an independently observed provider run. Owner authorized finalization; final merge status is authoritative in PR #5. No Painter, Critic, workflow, frontend or actual AI artwork exists.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Merged]
  B --> C[02 Foundation merged]
  C --> D[03 Canvas merged]
  D --> V[04 Vision validated]
  V --> F[05 to 07 core assignment]
  F --> E[08 to 14 local UI and delivery]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A,B,C,D,V done
  class F active
```

## Next action
Phase 04 validation is complete within scope based on verified CI and owner-reported local probes. Once PR #5 is merged (verify GitHub), branch feat/phase-05-painter from main and implement Painter LlmAgent, prompt, drawing tool registration/schema tests (especially batch), fresh canvas callback, bounded standalone demo and real autonomous painting evidence. Do not silently change course pins.

## Standing decisions
Local-only Docker Compose (two containers, React/Vite and FastAPI/Uvicorn), no Nginx or production services; modular monolith and lightweight Clean Architecture; ADK Generator–Critic loop; 200x200 real PNG input to both agents; Critic-only early stop or 30 rounds. REST/SSE, SQLite plus local files, Figma after backend. uv and Ruff; short-lived branches, reviewed PRs and CI; graphical diagrams in Markdown; minimize Codex usage; retain required requirements.txt. Full decisions: [ADR index](decisions/README.md).

## Blockers and pending validation
Exact dependency packages were resolved by uv in Actions; CI passed configuration and uv compatibility checks on 0.10.0 and 0.13.13.  ADK callback/image conversion passed pin-specific offline tests; owner-reported live text/vision probes passed. Live tool schemas/selection, actual Painter/Critic wiring, saved-round identity, full loop, Docker network connectivity, actual artwork and transcript remain unverified. Three third-party Pydantic ReadOnly warnings are non-blocking; no dependency changes or global warning suppression. Hosted CI must not use Lehmus or Codex. Branch protection was not enabled at Phase 00/01 inspection; manually enforce PR and CI until enabled if available. Mermaid presence checked, not rendered syntax.

## New chat / agent recovery
1. Open repository using connected GitHub access. Read root [AGENTS.md](../AGENTS.md) and this file.
2. Inspect main head, recent commits, active phase branch, open PRs and CI. If this file is outdated, trust verified GitHub state and reconcile it in the next PR.
3. Read [ROADMAP.md](ROADMAP.md), [SPEC.md](SPEC.md), relevant [requirements](REQUIREMENTS.md) and ADRs. Load only task-specific source/tests.
4. Summarize completed phases, active work, blockers and next action before changing anything. Use a phase branch and PR; never overwrite active work.
5. Update this document, roadmap, [changelog](../CHANGELOG.md) and any changed ADRs as part of the next PR.

Suggested new-chat prompt: Continue Agentic Painter (https://github.com/Aliz-f/agentic-painter). Read AGENTS.md and docs/PROJECT_STATE.md, verify main/open PRs/CI, recover the current phase and continue with the relevant specification and tests. Preserve decisions and minimize Codex usage.
