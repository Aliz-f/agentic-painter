# Development and contributions

Use short-lived feature/fix/documentation branches from current main, small conventional commits and a focused pull request. Review source, tests and documentation together; merge only after approval and passing checks. Preserve native ADK orchestration, actual image inputs, fixed canvas and round cap, runtime dependency pins and local-only architecture.

```mermaid
flowchart LR
  M[main] --> B[Focused branch]
  B --> C[Implementation and local tests]
  C --> P[Pull request]
  P --> G{Review and CI}
  G -->|Changes needed| C
  G -->|Pass| M
```

## Python and frontend tooling

From `backend/` use uv >=0.10.0,<1.0 and the committed lockfile. Add runtime or dev dependencies through uv, keep exact ADK/LiteLLM pins, run `uv lock --check` and `uv sync --locked`. Generate runtime requirements from the lock with canonical uv 0.10.0:

```bash
uv export --locked --format requirements-txt --no-dev --no-emit-project --no-hashes --no-header --output-file requirements.txt
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

Do not hand-edit the generated requirements. From `frontend/` use Node >=22.12.0, npm ci, typecheck, unit tests and production build. Commit dependency lock changes with intentional dependency changes only.

## CI and release discipline

CI has read-only repository permissions and verifies documentation, locked Python environments, offline native ADK tests, historical evidence, frontend production behavior and local Compose. No hosted CI uses Lehmus credentials or calls the real provider. Deployment is reproducible local execution; there is no automated public server deployment.

Update the relevant source guides, API/data contracts and [changelog](../CHANGELOG.md). Document substantial architectural changes in [ADRs](decisions/README.md). Keep actual run artifacts immutable and distinguish tests from live results. Do not put keys in code, prompts, examples, logs or pull requests. Avoid unrelated refactors; report failed or unexecuted checks. See [testing](TESTING.md).
