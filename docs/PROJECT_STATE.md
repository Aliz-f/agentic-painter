# Project state — handoff

Updated: 2026-12-05 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 candidate, effective on Phase 01 merge.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 branch: docs/phase-01-architecture-freeze. This file describes its proposed contents; check the PR and CI before marking it complete. If this file is on main through that PR, the architecture is frozen and Phase 02 is next.
- No backend, frontend, actual dependency lock, Figma design or real painting exists yet. Do not claim runtime validation.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Review and freeze]
  B --> C[02 uv foundation and model probe]
  C --> D[03 to 07 core assignment]
  D --> E[08 to 14 local UI and delivery]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A done
  class B active
```

## Next action
Review and merge the Phase 01 PR after CI. Then branch feat/phase-02-foundation from updated main. Set up Python 3.11 with uv; create backend/pyproject.toml and .python-version; resolve google-adk==2.14.1 and litellm==1.109.1; commit uv.lock and generated requirements.txt; configure Ruff and pytest; add offline CI; create minimal ADK model connectivity probe and document how to run it locally. Do not create painting tools or UI in Phase 02. If lock resolution fails, report exact error and do not silently change course pins.

## Standing decisions
Local-only Docker Compose (two containers, React/Vite and FastAPI/Uvicorn), no Nginx or production services; modular monolith and lightweight Clean Architecture; ADK Generator–Critic loop; 200x200 real PNG input to both agents; Critic-only early stop or 30 rounds. REST/SSE, SQLite plus local files, Figma after backend. uv and Ruff; short-lived branches, reviewed PRs and CI; graphical diagrams in Markdown; minimize Codex usage; retain required requirements.txt. Full decisions: [ADR index](decisions/README.md).

## Blockers and pending validation
Exact course dependency availability/resolution, ADK callback signatures and vision/tool conversion, live university network/VPN credentials and Docker connectivity, actual artwork and transcript are unverified. Hosted CI must not use Lehmus or Codex. Branch protection was not enabled at Phase 00/01 inspection; manually enforce PR and CI until enabled if available. Mermaid presence checked, not rendered syntax.

## New chat / agent recovery
1. Open repository using connected GitHub access. Read root [AGENTS.md](../AGENTS.md) and this file.
2. Inspect main head, recent commits, active phase branch, open PRs and CI. If this file is outdated, trust verified GitHub state and reconcile it in the next PR.
3. Read [ROADMAP.md](ROADMAP.md), [SPEC.md](SPEC.md), relevant [requirements](REQUIREMENTS.md) and ADRs. Load only task-specific source/tests.
4. Summarize completed phases, active work, blockers and next action before changing anything. Use a phase branch and PR; never overwrite active work.
5. Update this document, roadmap, [changelog](../CHANGELOG.md) and any changed ADRs as part of the next PR.

Suggested new-chat prompt: Continue Agentic Painter (https://github.com/Aliz-f/agentic-painter). Read AGENTS.md and docs/PROJECT_STATE.md, verify main/open PRs/CI, recover the current phase and continue with the relevant specification and tests. Preserve decisions and minimize Codex usage.
