# Project state — handoff

Updated: 2026-12-05 | Repository: Aliz-f/agentic-painter | Architecture baseline: v1.0 frozen.

## Verified baseline
- Phase 00 specification [PR #1](https://github.com/Aliz-f/agentic-painter/pull/1) reviewed by owner, documentation CI [passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47511628427), squash merged to main (067d87f498ae663df46c496fdb938fe68774ca63).
- Phase 01 [PR #2](https://github.com/Aliz-f/agentic-painter/pull/2) reviewed, [CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47513172192), squash merged (daf6ac020e55e2f8c34e6c8c971ea37137eebb71); architecture frozen.
- Phase 02 [PR #3](https://github.com/Aliz-f/agentic-painter/pull/3) squash merged (6a2836378bb41b3822296125336a2c7db0b3077b); [final CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47545280854) on uv 0.10.0 and 0.13.13 (18 offline tests). Provider settings are environment-driven; .env.example is blank; local text probe success subsequently reported by the owner on 2026-12-05 (see Phase 04 validation).
- Phase 03 [PR #4](https://github.com/Aliz-f/agentic-painter/pull/4) squash merged (3e9ea23a648d0de07ed2a7cad1190ea92e46fcbe); [final CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547788683) on both uv versions. Run-local Pillow RGB canvas, 14 primitives plus atomic batch, rendering options and immutable snapshots. Pillow 13.0.0 locked. ADK tool schemas and live selection remain Phase 05.
- Phase 04 [PR #5](https://github.com/Aliz-f/agentic-painter/pull/5) squash merged (d355e643014f21e43c459a638e9e1aa813937031); [final CI passed 128 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47550569876) on both uv versions. Actual PNG adapter, fresh/frozen supplier contract and randomized vision probe. Owner supplied local 128-test summary and reported successful text and vision probes on 2026-12-05; raw live outputs and hashes not independently inspected (see [VISION.md](VISION.md#validation-record)).
- Phase 05 branch feat/phase-05-painter: Painter LlmAgent factory, external instruction file, 14 primitives plus scalar JSON batch adapter, fresh canvas callback, optional task guidance, bounded single-invocation demo and local output bundle. [PR #6](https://github.com/Aliz-f/agentic-painter/pull/6); [code CI passed 154 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47551912728) on both uv versions, 26 new tests; final documentation-only CI and owner review are merge gates. Owner's first complex live attempt hit an unspecified execution limit; the old demo discarded its trace. Added incremental journal, partial PNG and explicit terminal reason; [158 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47553875944). Owner supplied a second live running checkpoint: 19 calls, four successful primitives, 14 failed batches with numeric strings and one invalid coordinate 200. Added typed normalization, strict bounds, run-local automatic batch fallback after two consecutive failures, prompt guidance and visible error diagnostics. [179 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47555485760). Next live running checkpoint: 29 successful of 35 calls, six errors (two flattened batches, four point coordinates equal to 200), automatic fallback observed. Added pre-validation native FunctionTool adapter to restore flat batch structure, normalize typed arguments, repair exactly 200 to 199 only in coordinates, preserve strict engine validation, and report correction and batch metrics. Prompt includes canonical JSON example and generic shape-efficiency guidance. [187 tests passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47556627227). Third live running checkpoint: 10/12 successes, coordinate recovery verified, both batches rejected despite canonical logged payloads. Added exact replay fixtures and stage/type diagnostics; [offline replay CI passed](https://github.com/Aliz-f/agentic-painter/actions/runs/47557384446). Owner then supplied final completed run 58732767999546e1aec245061730fb1b: 37/39 successful tools, two failed batches, 9 prepared requests, 264.77 seconds, revision 37. Real autonomous artwork confirmed; original PNG hash not independently verified. Both recorded batches are valid and replay offline, so historical runtime type is unresolved. Replace advertised nested schema with bounded scalar JSON transport, retaining legacy arrays, strict canvas validation and fallback. Scalar transport CI passed 205 tests; owner supplied completed simple batch test (2 operations, no errors), completed sunset and two complex running checkpoints (16/16 tools, 14/14 batches, 95 total primitive operations). Enhanced Painter prompt, explicit radial opacity guidance, visual self-review, run-local serialized tools, dynamic demo budget context, optional observed-revision snapshots and timing/token/context/unchanged-operation metrics added. Latest quality benchmark and PR review pending. No Critic, multi-agent workflow or frontend yet.

```mermaid
flowchart LR
  A[00 Merged] --> B[01 Merged]
  B --> C[02 Foundation merged]
  C --> D[03 Canvas merged]
  D --> V[04 Vision validated]
  V --> P[05 Painter]
  P --> F[06 to 07 core assignment]
  F --> E[08 to 14 local UI and delivery]
  classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
  classDef active fill:#fef3c7,stroke:#b45309,color:#78350f
  class A,B,C,D,V done
  class P active
```

## Next action
Review Phase 05 CI and run the [standalone Painter demo](PAINTER.md) locally via campus/VPN with course configuration. The completed real painting and successful scalar batch evidence are recorded. Run the [three-level quality benchmark](PAINTER_BENCHMARK.md) on the enhanced version; share final images and summaries, distinguish completion from quality and partial checkpoints from final results. Merge after owner review and validation, then branch feat/phase-06-critic from main. Do not silently change course pins.

## Standing decisions
Local-only Docker Compose (two containers, React/Vite and FastAPI/Uvicorn), no Nginx or production services; modular monolith and lightweight Clean Architecture; ADK Generator–Critic loop; 200x200 real PNG input to both agents; Critic-only early stop or 30 rounds. REST/SSE, SQLite plus local files, Figma after backend. uv and Ruff; short-lived branches, reviewed PRs and CI; graphical diagrams in Markdown; minimize Codex usage; retain required requirements.txt. Full decisions: [ADR index](decisions/README.md).

## Blockers and pending validation
Exact dependency packages were resolved by uv in Actions; CI passed configuration and uv compatibility checks on 0.10.0 and 0.13.13.  ADK callback/image conversion passed pin-specific offline tests; owner-reported live text/vision probes passed. Real autonomous Painter completion is verified from owner-provided evidence; live scalar batch acceptance and successful execution are verified in the supplied test runs; final enhanced-prompt benchmark remains pending; the actual Critic binding, saved-round identity, full loop, Docker network connectivity and complete multi-agent transcript remain unimplemented/unverified. Three third-party Pydantic ReadOnly warnings are non-blocking; no dependency changes or global warning suppression. Hosted CI must not use Lehmus or Codex. Branch protection was not enabled at Phase 00/01 inspection; manually enforce PR and CI until enabled if available. Mermaid presence checked, not rendered syntax.

## New chat / agent recovery
1. Open repository using connected GitHub access. Read root [AGENTS.md](../AGENTS.md) and this file.
2. Inspect main head, recent commits, active phase branch, open PRs and CI. If this file is outdated, trust verified GitHub state and reconcile it in the next PR.
3. Read [ROADMAP.md](ROADMAP.md), [SPEC.md](SPEC.md), relevant [requirements](REQUIREMENTS.md) and ADRs. Load only task-specific source/tests.
4. Summarize completed phases, active work, blockers and next action before changing anything. Use a phase branch and PR; never overwrite active work.
5. Update this document, roadmap, [changelog](../CHANGELOG.md) and any changed ADRs as part of the next PR.

Suggested new-chat prompt: Continue Agentic Painter (https://github.com/Aliz-f/agentic-painter). Read AGENTS.md and docs/PROJECT_STATE.md, verify main/open PRs/CI, recover the current phase and continue with the relevant specification and tests. Preserve decisions and minimize Codex usage.
