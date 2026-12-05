# Project state — handoff

Updated: 2026-12-05 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 frozen.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2) reviewed, [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47513172192), squash merged (daf6ac020e55e2f8c34e6c8c971ea37137eebb71); architecture frozen.
- Phase 02 [PR #3](https://github.com/Aliz-f/agentic-painter/pull/3) squash merged (6a2836378bb41b3822296125336a2c7db0b3077b); [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545280854) on uv 0.10.0 and 0.13.13 (18 offline tests). Provider settings are environment-driven; .env.example is blank; live Lehmus text probe remains outstanding.
- Phase 03 branch feat/phase-03-canvas: fixed-size Pillow canvas, owner-approved expansion to 14 drawing primitives plus atomic batch (15 tools), typed tool adapter, opacity, anti-aliasing, outlines, rotation, soft brushes and seeded textures, PNG snapshot bytes and offline tests. Pillow added as a direct runtime dependency (locked to 13.0.0); [lock/export regeneration and Ruff formatting passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545736080), commit d0229a1. Original six-tool [CI passed 59 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47545858999); expanded toolset needs no dependency change. [Expanded CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47547668985) passed 108 tests with both uv versions. A test-only deprecated Pillow API was replaced; verify final CI and review [PR #4](https://github.com/Aliz-f/agentic-painter/pull/4) before merge. ADK tool schema (especially nested batch arguments) and live tool selection must be validated in Phase 05. No Painter, Critic, frontend or actual AI artwork exists.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Merged]
  B --> C[02 Foundation merged]
  C --> D[03 Canvas]
  D --> F[04 to 07 core assignment]
  F --> E[08 to 14 local UI and delivery]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A,B,C done
  class D active
```

## Next action
Review Phase 03 implementation, dependency lock/export and CI; merge after approval. Then branch feat/phase-04-vision from main and implement actual PNG input using the pinned ADK/LiteLLM adapter. Run the still-outstanding local text probe and later vision probe via campus/VPN, recording sanitized results. Do not silently change course pins.

## Standing decisions
Local-only Docker Compose (two containers, React/Vite and FastAPI/Uvicorn), no Nginx or production services; modular monolith and lightweight Clean Architecture; ADK Generator–Critic loop; 200x200 real PNG input to both agents; Critic-only early stop or 30 rounds. REST/SSE, SQLite plus local files, Figma after backend. uv and Ruff; short-lived branches, reviewed PRs and CI; graphical diagrams in Markdown; minimize Codex usage; retain required requirements.txt. Full decisions: [ADR index](decisions/README.md).

## Blockers and pending validation
Exact dependency packages were resolved by uv in Actions; CI passed configuration and uv compatibility checks on 0.10.0 and 0.13.13.  ADK callback signatures and vision/tool conversion, live university network/VPN credentials and Docker connectivity, actual artwork and transcript are unverified. Hosted CI must not use Lehmus or Codex. Branch protection was not enabled at Phase 00/01 inspection; manually enforce PR and CI until enabled if available. Mermaid presence checked, not rendered syntax.

## New chat / agent recovery
1. Open repository using connected GitHub access. Read root [AGENTS.md](../AGENTS.md) and this file.
2. Inspect main head, recent commits, active phase branch, open PRs and CI. If this file is outdated, trust verified GitHub state and reconcile it in the next PR.
3. Read [ROADMAP.md](ROADMAP.md), [SPEC.md](SPEC.md), relevant [requirements](REQUIREMENTS.md) and ADRs. Load only task-specific source/tests.
4. Summarize completed phases, active work, blockers and next action before changing anything. Use a phase branch and PR; never overwrite active work.
5. Update this document, roadmap, [changelog](../CHANGELOG.md) and any changed ADRs as part of the next PR.

Suggested new-chat prompt: Continue Agentic Painter (https://github.com/Aliz-f/agentic-painter). Read AGENTS.md and docs/PROJECT_STATE.md, verify main/open PRs/CI, recover the current phase and continue with the relevant specification and tests. Preserve decisions and minimize Codex usage.
