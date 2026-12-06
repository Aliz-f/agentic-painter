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

The build includes third-party runtime license notices. CI additionally runs a headless browser against an isolated actual backend/store with an offline provider stub; these are tests, not assignment artwork or real provider acceptance. No test-generated record is included in application assets. Browser test code and screenshots remain test-only. See [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) for verification. Full live/current-source acceptance is Phase 14, Compose is Phase 13.
