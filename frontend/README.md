# Agentic Painter frontend

React 19, TypeScript and Vite. Adapted from the owner-provided Figma Make export; see [design handoff](../docs/UI_DESIGN.md) and [frontend specification](../docs/FRONTEND.md). The application has one production entry point and uses only persisted backend data. No demonstration route, embedded generated painting, alternate adapter, external fonts or direct provider access. Test-only fixtures are excluded from the build. Node >=22.12; npm lockfile committed.

```mermaid
flowchart LR
  UI[React UI] --> P[Loopback Vite REST/SSE proxy]
  P --> A[FastAPI and SQLite]
  A --> W[ADK workflow and original PNG files]
```

## Run locally

Start the backend using the [root README](../README.md), then from frontend/:

```sh
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. Vite binds to loopback and proxies relative /api paths to http://127.0.0.1:8000. Reading existing history requires no inference. Generate painting sends one explicit start request; do not generate with exposed or invalid credentials.

Use the subject form, recent-run sidebar (50 records per history page; Load older runs), or full history. Expand Full painting prompt for the original subject. Live Activity shows committed SSE records; select a saved round for its image and feedback or follow the latest. Logs and Metrics show backend-recorded journal and checkpoint data, with pagination. Scores are subjective and missing values stay unavailable. Compare two intact snapshots from the same run. Download original PNG or terminal evidence ZIP. Stop generation requests confirmed interruption of the matching API-owned run and retains committed evidence. A disconnected browser does not stop a run. Reconnect or Refresh details to recover reads. No automatic POST retries.

## Verify

```sh
npm run typecheck
npm test
npm run build
node tests/check-production.mjs
npm audit --omit=dev
npm audit
```

The build includes third-party runtime license notices. CI additionally runs a headless browser against an isolated actual backend/store with an offline provider stub; these are tests, not assignment artwork or real provider acceptance. No test-generated record is included in application assets. Browser test code and screenshots remain test-only. See [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) for verification. Full live/current-source acceptance is Phase 14, Compose deployment instructions are in the [deployment guide](../docs/DEPLOYMENT.md).

## Phase 13 — Compose deployment (historical implementation record)

Phase 12 closed: owner-authorized [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) squash-merged at `3abccbb3dd67e04035965ced3dfb1356d814a456`, identical final tested tree `d1e9c3a3ec99c14481939ff82abd2b7509957053`. [Final frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47692529419) passed 84 tests, browser acceptance, bundle/license checks and npm audits. [Final repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47692529412) passed all three jobs. [Post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47692793191) passed documentation (35 files), 506 tests and 91 warnings per backend job, Ruff, 75 formatted files and historical evidence verification. Phase 12 production-only UI is merged and closed; previous preview instructions are historical.

Owner authorized all of Phase 13 on 2026-12-06. Branch `build/phase-13-compose`, [PR #16](https://github.com/Aliz-f/agentic-painter/pull/16), starts from verified Phase 12 main. FR-17/NFR-03: two containers only, Python 3.11 slim and Node 22 slim, uv 0.13.13 locked runtime sync and npm locked build, no backend port publication, frontend host binding 127.0.0.1:5173, fixed internal Vite proxy to backend:8000, non-root processes, capabilities dropped, init and bounded shutdown, no direct provider access from browser. Existing `./data` bind mount to `/app/data` keeps CLI/API paths and current-source provenance. Use `mkdir -p data` and matching host UID/GID before starting; no automatic recursive chown or deletion. Build contexts allowlist required source, prompts, locks and frontend assets; no .env, local runs or tests in either image. Backend health is independent of model configuration; provider DNS/VPN reachability remains an owner-side check. Serve compiled UI with Vite preview for local use, not public production hosting (ADR-006 clarification). No course/runtime dependency changes, no backend source changes, no inference or Codex. Smoke harness seeds an isolated temporary store through actual application with offline completion stub, checks Compose configuration, build, both health checks, local-only port, exact persisted PNG, SSE replay/drain, metrics, journal, ZIP, no-model start rejection, origin rejection, runtime pins, source fingerprint and down/up persistence. No synthetic data ships in runtime images. Initial implementation `048918adec787547ef9177cac66812817c38407b` [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47700370355) passed 85 tests and browser acceptance. [Compose CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47700370479) and [repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47700370337) track implementation validation. Final merge requires all exact-head checks green. Phase 14 not started.

Current status: Phase 13 merged in PR #16, startup banner in PR #17. Phase 13.1 hardening and final review are recorded in [PR #18](https://github.com/Aliz-f/agentic-painter/pull/18); Phase 14 is next after its merge. Valid reviews with a null score retain their decision and feedback; no missing score is converted to zero. The live inspector distinguishes logical and individual attempt time, and reports the recorded retry decision. See the [API contract](../docs/API.md).

The current default maximum is four attempts per logical request; three-attempt historical records still render correctly. Configuration validation protects against insufficient default retry budgets.
