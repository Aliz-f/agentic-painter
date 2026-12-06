# Agentic Painter frontend — local REST and saved-round checkpoint

Adapted from the owner-provided Figma Make export `Agentic Painter Studio.zip` (SHA-256 e24d4d0960c5f7faf1a6b30caa457b7a24dc7f0cdfa556c232fb308787afcf4f). Source of truth: [approved Figma design](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f) and [frontend specification](../docs/FRONTEND.md). Owner approved the local mock UI on 2026-12-06. No external fonts, Figma tooling, direct provider requests or credentials in browser. Node 22.12+ and npm; committed lockfile.

```mermaid
flowchart LR
  UI[React UI] --> R[Default real REST adapter]
  R --> P[Loopback Vite proxy]
  P --> A[Existing FastAPI]
  UI -. Explicit mock mode .-> M[In-memory mock adapter]
```

## Install and verify

From frontend/:

```sh
npm ci --ignore-scripts
npm run typecheck
npm test
npm run build
```

Tests inject fetch responses and use a temporary loopback HTTP fixture with an isolated Vite proxy target. They do not contact your backend or model. The [29-test frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47684228068) passed locked install, typecheck and both build modes, including historical PNG byte/hash checks against local test fixtures; final-head CI is tracked on PR #15. Browser rendering and real backend read-only checks remain for owner review. Dependency license/vulnerability review and browser/a11y checks remain outstanding.

## Default real mode

Start the existing local backend separately using the repository launch instructions (no automatic painting on startup). From frontend/ run:

```sh
npm run dev
```

Open http://127.0.0.1:5173. Vite dev/preview servers bind loopback only and proxy relative /api paths to http://127.0.0.1:8000. No CORS changes, no exposed backend. The current UI reads health, history, run details, persisted round list/detail and original saved PNGs, and supports one explicit start request. **Generate painting can initiate real model inference; do not press it until credentials are replaced and a live run is separately authorized.** Reading health/history/details requires no inference. Missing model configuration does not block history. Use Refresh status/Refresh details; select persisted rounds and view their saved image and Critic feedback. Follow latest chooses the newest registered intact snapshot on refresh, not a stream. PNG is fetched as original bytes and checked against its stored SHA-256 and 200×200 RGB header. Loopback is a secure context for Web Crypto; no external image sources. Incomplete/invalid/missing images and reviews are explicit states. Live streaming, conversation, metrics, comparison and exports are not connected in this checkpoint.

Unknown POST outcomes require history verification and explicit acknowledgment; no automatic retry. A boolean session marker survives reload if browser storage is enabled.

## Explicit offline mock preview

```sh
VITE_STUDIO_MODE=mock npm run dev
```

No real backend calls in this mode. It preserves the approved mock screens, fixtures and /states gallery; reload resets the demo. No actual artwork or evidence downloads. A mock build can be generated with `VITE_STUDIO_MODE=mock npm run build`; unset the variable for real builds. Default mode never falls back to fixtures on error.

No changes to backend or frozen Figma file. Docker Compose is Phase 13; final live acceptance is Phase 14. See [project state](../docs/PROJECT_STATE.md).
