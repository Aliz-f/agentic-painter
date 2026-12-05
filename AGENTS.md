# Repository working instructions

Start with [project state](docs/PROJECT_STATE.md), then [roadmap](docs/ROADMAP.md) and [specification](docs/SPEC.md). Check GitHub main, active PRs/branches and CI for newer facts; do not assume the handoff is current. Load only relevant ADRs, design documents, source and tests. Preserve the course pins, 200x200 PNG canvas, two ADK LlmAgents, actual vision input, native LoopAgent and 30-round cap. No manual agent-turn loops, hardcoded drawings, secrets or production infrastructure.

```mermaid
flowchart LR
  S[Relevant spec] --> T[Focused task and test]
  T --> C[Small change]
  C --> V[Local verification]
  V --> P[PR review and CI]
```

Use a phase branch from main, small conventional commits, focused PR, local deterministic tests, and review before merge. Minimize Codex usage: avoid full-repo scans or re-reading unchanged files; reuse specs; no unrelated refactors or repeated agent reviews; prefer local commands and direct edits. Ask for review of scope changes. Never call Lehmus from CI. Keep logs free of credentials. Document actual validation and limitations; do not invent artwork, observations or passing tests. See docs/DEVELOPMENT.md.

Use uv for backend dependency management and Ruff for lint/format (from Phase 02). Commit pyproject.toml and uv.lock; generate requirements.txt from the lock, retaining exact course pins. Never hand-edit the generated export. Update project state, roadmap and changelog in every phase PR; add ADRs for architecture changes. See [development workflow](docs/DEVELOPMENT.md).
