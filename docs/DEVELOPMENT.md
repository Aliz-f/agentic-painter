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
CI starts with docs checks on PRs and main pushes. Add backend uv lock/sync/export checks and Ruff/pytest in phase 02, frontend lint/typecheck/test/build in phase 12, Compose config/build and smoke test in phase 13. Prefer deterministic fixtures and dependency caching. Use least privilege (contents: read), no secrets for hosted checks, no live Lehmus requests, no automated Codex review by default. CI is verification; continuous delivery is reproducible local Docker builds and optionally a sanitized ZIP or tagged GitHub release. No continuous deployment to servers. Enable main branch protection/required status checks via GitHub settings if available for repository plan; until configured, manually enforce review and passing checks.

## Minimize Codex usage
Use repository specs as stable context; root AGENTS.md is short. Work by focused phase/task and explicit acceptance tests, not whole-repo prompts. Prefer direct deterministic edits, terminal commands, standard tooling, local tests and this chat/GitHub integration for planning and documentation; reserve Codex for nontrivial changes where it adds value. Provide only relevant docs, file paths, failing tests and minimal diff context; reuse prior decisions rather than asking for repeated repo audits. Run tests locally, send concise errors, request targeted patches. No autonomous repeated Codex review loops or broad refactors. Record approximate usage only if available; do not claim exact quota consumption or guarantee savings. Model calls inside the actual application are Lehmus calls, distinct from Codex; use mocks for most tests and small real probes before full runs.

## Definition of done
Requirements traced, tests executed and results recorded, docs/diagrams updated when architecture changes, no secrets, PR review and CI passed. If a hosted check is unavailable, state it explicitly rather than declaring success. Keep main untouched until approval. Changes to frozen architecture need ADR and PR.

## Python package and quality workflow (from Phase 02)
Work from backend/. Use uv rather than pip for development. Initialize the project and resolve exact course pins in Phase 02; add dependencies with uv add and dev tools with uv add --dev; review pyproject.toml and uv.lock changes. Use `uv lock --check` and `uv sync --locked` in CI. Export with `uv export --locked --format requirements-txt --no-dev --no-emit-project --no-hashes --no-header --output-file requirements.txt`; commit this generated file, never hand-edit it. CI must detect export drift and exact pinned versions. A grader can still install it using pip. Keep dev and runtime dependencies separate; use `uv sync --locked --no-dev` for the backend image, not dev tools. Use npm and its lockfile for React. Phase 02 allows uv >=0.10.0,<1.0 locally. CI tests uv 0.10.0 and 0.13.13; use 0.10.0 for the canonical export and initial Docker build unless a later ADR changes it. Verify lock compatibility in CI. The no-header export flag makes comparisons independent of destination path. Use one Python minor baseline (3.11) until compatibility is verified.

Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest` before PRs. Use Ruff for import sorting, linting and formatting; start with E4/E7/E9/F/I (or equivalent defaults plus I), configure centrally in backend/pyproject.toml, and avoid competing formatters. Ruff format and ruff check --fix may be used for targeted local edits. Do not use blanket ignores to pass CI.

## Durable handoff and recovery
Each phase PR updates [PROJECT_STATE.md](PROJECT_STATE.md), [ROADMAP.md](ROADMAP.md) and [CHANGELOG.md](../CHANGELOG.md); add or supersede an [ADR](decisions/README.md) for significant decisions, retain past rationale. All authored project Markdown includes a Mermaid diagram. A phase is only complete after its PR merges; state in a pending PR must distinguish branch changes from main. Do not require a separate follow-up commit just to restate a merge: derive merge status from GitHub and reconcile at the next phase. Record actual test results, open blockers and exact next task; never include secret values. For new chats first read root AGENTS.md and PROJECT_STATE.md, then inspect main, active PRs and CI, and load only relevant documents. GitHub status wins over stale prose.
