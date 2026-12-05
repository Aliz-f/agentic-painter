# Project state — handoff

Updated: 2026-12-05 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 frozen.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2) reviewed, [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47513172192), squash merged (daf6ac020e55e2f8c34e6c8c971ea37137eebb71); architecture frozen.
- Phase 02 branch feat/phase-02-foundation: project config, model factory, text-only probe, tests and backend CI proposed; lock and export generated in [Actions](https://github.com/Aliz-f/agentic-painter/actions/runs/47513974572) (e70fb7cdde1a8df7558f4d41c74127014744cbde); both pins verified; [original CI passed 10 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47514169049). Owner feedback: move model and endpoint to env, relax uv constraint and test the installed 0.13.13 version in CI; owner left all .env.example values blank and ignored .idea/. [CI on owner commit 7447db5 passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545129718) on both uv versions. Owner requested merge; live probe is explicitly outstanding and must be completed before relying on live inference. PR #3 remains the authoritative merge status. No canvas, frontend, actual artwork or Figma design exists.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Merged]
  B --> C[02 uv foundation and model probe]
  C --> D[03 to 07 core assignment]
  D --> E[08 to 14 local UI and delivery]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A,B done
  class C active
```

## Next action
After PR #3 merges, branch feat/phase-03-canvas from main. Run `uv run --locked python -m app.probe` locally via campus/VPN per [foundation instructions](FOUNDATION.md) and record sanitized result; live model validation is outstanding, separate from the offline canvas implementation. Do not silently change course pins.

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
