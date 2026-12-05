# Repository working instructions

Read docs/SPEC.md and docs/ROADMAP.md first; open only the relevant design document and files for the current phase. Preserve the course pins, 200x200 PNG canvas, two ADK LlmAgents, actual vision input, native LoopAgent and 30-round cap. No manual agent-turn loops, hardcoded drawings, secrets or production infrastructure.

```mermaid
flowchart LR
  S[Relevant spec] --> T[Focused task and test]
  T --> C[Small change]
  C --> V[Local verification]
  V --> P[PR review and CI]
```

Use a phase branch from main, small conventional commits, focused PR, local deterministic tests, and review before merge. Minimize Codex usage: avoid full-repo scans or re-reading unchanged files; reuse specs; no unrelated refactors or repeated agent reviews; prefer local commands and direct edits. Ask for review of scope changes. Never call Lehmus from CI. Keep logs free of credentials. Document actual validation and limitations; do not invent artwork, observations or passing tests. See docs/DEVELOPMENT.md.
