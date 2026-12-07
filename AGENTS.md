# Repository working instructions

Read [README](README.md), [architecture](docs/ARCHITECTURE.md), [documentation index](docs/README.md) and the relevant component guide before changing code. Check the current main branch and open pull requests to avoid overwriting work.

Preserve Python ≥3.11, ADK 2.14.1, LiteLLM 1.109.1, the native two-LlmAgent LoopAgent with a 30-round cap, actual 200×200 RGB PNGs, distinct agent roles, genuine Critic-only successful early stop and local-only architecture. Do not manually orchestrate turns, hardcode artwork, fabricate responses or alter original run evidence.

Use focused branches, conventional commits, deterministic tests and reviewed pull requests. Keep secrets in the ignored local environment. Never call Lehmus from CI. Use uv with locked dependencies, Ruff and the generated runtime requirements export. Use npm and the committed frontend lock. Update applicable docs and changelog; significant design changes require an ADR. Distinguish observed live output from offline fixtures.

See [development](docs/DEVELOPMENT.md) and [testing](docs/TESTING.md).
