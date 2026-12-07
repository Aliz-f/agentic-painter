# Browser studio

React and TypeScript interface for the local Agentic Painter API. The frontend displays actual committed backend state; it has no independent drawing engine, simulated run, provider key, direct inference client or hidden automatic start.

## Setup and execution

Requires Node.js ≥22.12.0. Start the Python API on 127.0.0.1:8000 first (see [backend](../backend/README.md)), then from this directory:

```bash
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. Vite uses a same-origin `/api` proxy to the local backend. To build and serve the production bundle locally:

```bash
npm run build
npm run preview
```

Native preview listens on port 4173. In Docker, `PAINTER_CONTAINER=1` is a server-side switch for proxying to `http://backend:8000` and listening internally on port 5173. Compose publishes only 127.0.0.1:5173. Never expose the unauthenticated service publicly.

## Using the interface

- Enter a subject and explicitly start one painting. The start response allocates a run; it does not mean inference has completed.
- The workspace displays immutable saved round images and the Critic's actual review for the selected round.
- Activity displays ordered committed events, the current request and individual attempt timer, retry backoff and terminal diagnostics. Timers are estimates from event timestamps.
- Logs show visible conversation and tool calls/results. Metrics show measured requests, attempts, retries, tools, per-round counts and available usage records.
- History preserves prior runs. Select two saved rounds of one run to compare; the score chart displays recorded subjective scores, not interpolated values. Missing scores remain missing.
- Export a saved original PNG or a terminal evidence ZIP. Stop generation requests explicit non-successful cancellation of the matching active API-owned run. Closing the browser does not cancel it.

See [frontend behavior](../docs/FRONTEND.md) and [API](../docs/API.md).

## Source layout

```mermaid
flowchart LR
  U[Components and routes] --> H[Hooks]
  H --> S[Services and decoders]
  S --> A[Same-origin API]
  A --> E[Durable REST and SSE]
  E --> H
```

| Path | Responsibility |
|---|---|
| `src/main.tsx`, `App.tsx`, `RestApp.tsx` | Entry point, shared shell, route and workspace integration |
| `src/components/` | Subject form, history, selected round/feedback, live activity, inspector, comparison, score chart, export and stop controls |
| `src/hooks/` | Read lifecycle, run history, live run/SSE and inspector reconciliation |
| `src/services/apiClient.ts`, `apiMappers.ts` | Same-origin transport, timeouts, safe error classification, validated wire records |
| `src/services/runService.ts`, `roundService.ts`, `roundMappers.ts` | Run commands and persisted round reads |
| `src/services/eventStream.ts`, `eventProjection.ts`, `reconcile.ts` | Ordered SSE cursor/reconnect and activity projection |
| `src/services/inspectorService.ts` | Conversation and metrics |
| `src/services/artifactService.ts`, `browserDownload.ts` | Verified image/ZIP retrieval and safe local download |
| `src/services/comparison.ts`, `presentation.ts`, `subject.ts` | Subject/display normalization, score/comparison data |
| `src/services/integrationState.ts`, `startGuard.ts` | Prevent duplicated starts and stale UI work |
| `src/types/` | DTO and view-model types |
| `src/index.css` | Responsive local design tokens and styles |
| `vite.config.ts` | Local-only native proxy and container configuration |
| `scripts/write-notices.mjs` | Third-party runtime license notices in the production bundle |
| `tests/` | Offline Node unit/integration tests, proxy and production-source audit, headless browser acceptance |

## Verification

```bash
npm ci --ignore-scripts
npm run typecheck
npm test
npm run build
node tests/check-production.mjs
npm audit --omit=dev --audit-level=high
```

To exercise the real browser/backend integration with an offline provider fixture, use the [frontend CI workflow](../.github/workflows/frontend-import.yml). From `backend/`:

```bash
PYTHONPATH="$PWD" uv run --locked --with playwright==1.56.0 python ../frontend/tests/browser_acceptance.py
```

The test starts an isolated backend/store and local browser preview; it does not call the remote model. It requires the built frontend, Playwright browser dependencies and free local test ports. See [testing](../docs/TESTING.md).

## Troubleshooting

If health fails, check that the backend is listening at the correct local address and stop other Vite processes occupying the port. If health is reachable but the model is not configured, update the ignored root `.env` and recreate/restart the backend as appropriate. A lost POST acknowledgment is not retried automatically: inspect history before starting again. SSE disconnects do not imply painting failure; reconnect and retrieve authoritative status. An artifact integrity error is not resolved by inventing a substitute image.

The UI uses local system fonts, semantic controls and responsive panels. [Design reference](../docs/UI_DESIGN.md).
