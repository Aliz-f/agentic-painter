# Development workflow and CI/CD

## Branch and pull request strategy
Use trunk-based development: main remains runnable (planning baseline until code exists); short-lived phase branches from latest main; no long-lived develop branch. Names docs/phase-XX-name, feat/phase-XX-name, fix/phase-XX-name, test/phase-XX-name, build/phase-XX-name, design/phase-XX-name. Conventional commits e.g. docs: define requirements, feat: add canvas tools, test: verify loop termination. One focused PR per phase; include linked requirement IDs, change summary, tests and risks. Review diff and checks, squash merge only after approval, delete branch, sync main.

```mermaid
flowchart LR
  M[main] --> B[Short-lived phase branch]
  B --> C[Small commits and local tests]
  C --> P[Pull request]
  P --> G{CI and review}
  G -- Fail --> C
  G -- Pass --> S[Squash merge to main]
  S --> R[Local delivery artifact or Compose build]
  S --> M
```

## CI/CD pipeline
CI starts with docs checks on PRs and main pushes. Add backend Ruff/pytest in phase 02, frontend lint/typecheck/test/build in phase 12, Compose config/build and smoke test in phase 13. Prefer deterministic fixtures and dependency caching. Use least privilege (contents: read), no secrets for hosted checks, no live Lehmus requests, no automated Codex review by default. CI is verification; continuous delivery is reproducible local Docker builds and optionally a sanitized ZIP or tagged GitHub release. No continuous deployment to servers. Enable main branch protection/required status checks via GitHub settings if available for repository plan; until configured, manually enforce review and passing checks.

## Minimize Codex usage
Use repository specs as stable context; root AGENTS.md is short. Work by focused phase/task and explicit acceptance tests, not whole-repo prompts. Prefer direct deterministic edits, terminal commands, standard tooling, local tests and this chat/GitHub integration for planning and documentation; reserve Codex for nontrivial changes where it adds value. Provide only relevant docs, file paths, failing tests and minimal diff context; reuse prior decisions rather than asking for repeated repo audits. Run tests locally, send concise errors, request targeted patches. No autonomous repeated Codex review loops or broad refactors. Record approximate usage only if available; do not claim exact quota consumption or guarantee savings. Model calls inside the actual application are Lehmus calls, distinct from Codex; use mocks for most tests and small real probes before full runs.

## Definition of done
Requirements traced, tests executed and results recorded, docs/diagrams updated when architecture changes, no secrets, PR review and CI passed. If a hosted check is unavailable, state it explicitly rather than declaring success. Keep main untouched until approval. Changes to frozen architecture need ADR and PR.
