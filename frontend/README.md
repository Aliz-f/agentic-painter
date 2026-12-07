# Browser studio

**The React and TypeScript interface for the local Agentic Painter API.** It displays actual saved backend state, not simulated runs. The frontend has no drawing engine, provider key, direct inference client or automatic hidden start.

## Contents

[1. Setup and execution](#1-setup-and-execution) · [2. Using the interface](#2-using-the-interface) · [3. Source layout](#3-source-layout) · [4. Verification](#4-verification) · [5. Troubleshooting](#5-troubleshooting)

---

<a name="setup-and-execution"></a>

## 1. Setup and execution

> [!TIP]
> Use [Docker Compose](../README.md#run-with-docker-compose) to start the full application together. The following is an alternative for native frontend development.

### 1.1. Development server

Requires Node.js 22.12+. Start the Python API on 127.0.0.1:8000 (see [backend](../backend/README.md)), then run from `frontend/`:

```bash
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies `/api` requests to the local backend.

### 1.2. Production build

```bash
npm run build
npm run preview
```

Native preview uses port 4173. In Docker, `PAINTER_CONTAINER=1` configures the proxy to `http://backend:8000` and internal port 5173. Compose publishes only 127.0.0.1:5173.

> [!IMPORTANT]
> Keep this unauthenticated service local. Do not expose it publicly.

---

<a name="using-the-interface"></a>

## 2. Using the interface

![Figma studio design preview](../docs/images/frontend/studio.png)

The image is a design preview, not a current run screenshot. See the [visual studio guide](../README.md#4-browser-studio) for all four inspector images and descriptions of the implemented features.

| Area | What you can do |
|---|---|
| New painting | Enter a subject and explicitly start one run; allocation is not completion |
| Workspace | Inspect original saved images and the selected round's review |
| Activity | Follow committed events, request and attempt timers, retries and terminal diagnostics |
| Feedback | Read strengths, issues, suggestions, rationale, score and decision |
| Logs | Inspect visible messages and recorded tool calls/results |
| Metrics | Read requests, attempts, retries, tools, per-round counts and available usage records |
| History and comparison | Revisit runs and compare two saved rounds of the same run |
| Score chart | View recorded subjective scores; missing values stay missing |
| Export | Download original PNG or terminal evidence ZIP |
| Stop generation | Interrupt the matching active API-owned run |

Timers are estimates from event timestamps. Closing the browser does not cancel the run. See [frontend behavior](../docs/FRONTEND.md) and [API](../docs/API.md).

---

<a name="source-layout"></a>

## 3. Source layout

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

---

<a name="verification"></a>

## 4. Verification

### 4.1. Local frontend checks

```bash
npm ci --ignore-scripts
npm run typecheck
npm test
npm run build
node tests/check-production.mjs
npm audit --omit=dev --audit-level=high
```

### 4.2. Browser acceptance

Use the [frontend CI workflow](../.github/workflows/frontend-import.yml), or run from `backend/` with the frontend built, Playwright browser dependencies installed and test ports free:

```bash
PYTHONPATH="$PWD" uv run --locked --with playwright==1.56.0 python ../frontend/tests/browser_acceptance.py
```

The test starts an isolated backend, store and browser preview using an offline provider fixture. No remote model calls are made. See [testing](../docs/TESTING.md).

---

<a name="troubleshooting"></a>

## 5. Troubleshooting

| Problem | What to check |
|---|---|
| Backend unreachable | Confirm the local API address and stop other Vite processes using the port |
| Model not configured | Update the ignored root `.env` and recreate/restart the backend |
| Start response lost | Inspect history first; the POST is not automatically repeated |
| SSE disconnected | Reconnect and retrieve authoritative status; disconnect does not mean painting failed |
| Invalid artifact | Inspect the integrity error; never substitute an invented image |

The UI uses local system fonts, semantic controls and responsive panels. See [design reference](../docs/UI_DESIGN.md).
