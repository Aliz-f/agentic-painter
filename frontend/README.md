# Agentic Painter frontend — local frontend integration-review checkpoint

Adapted from the owner-provided Figma Make export `Agentic Painter Studio.zip` (SHA-256 e24d4d0960c5f7faf1a6b30caa457b7a24dc7f0cdfa556c232fb308787afcf4f). Source of truth: [approved Figma design](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f) and [frontend specification](../docs/FRONTEND.md). Owner approved the local mock UI on 2026-12-06. No external fonts, Figma tooling, direct provider requests or credentials in browser. Node 22.12+ and npm; committed lockfile.

```mermaid
flowchart LR
  UI[React UI] --> R[Default real REST and SSE adapter]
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

Tests inject fetch responses and use a temporary loopback HTTP fixture with an isolated Vite proxy target. They do not contact your backend or model. The [81-test frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47688759748) passed locked install, typecheck, both build modes and compiled mode marker isolation; final-head CI is tracked on PR #15. Vite resolves exactly one app entry for real/default or explicitly selected mock mode. Local image verification failure withholds associated score/review/download until successful image retry; authoritative backend integrity remains separate. Browser rendering and real backend read-only checks remain for owner review. Dependency license/vulnerability review and browser/a11y checks remain outstanding.

## Default real mode

Start the existing local backend separately using the repository launch instructions (no automatic painting on startup). From frontend/ run:

```sh
npm run dev
```

Open http://127.0.0.1:5173. Vite dev/preview servers bind loopback only and proxy relative /api paths to http://127.0.0.1:8000. No CORS changes, no exposed backend. The current UI reads health, history, run details, persisted round list/detail and original saved PNGs, and supports one explicit start request. **Generate painting can initiate real model inference; do not press it until credentials are replaced and a live run is separately authorized.** Reading health/history/details requires no inference. Missing model configuration does not block history. Use Refresh status/Refresh details; select persisted rounds and view their saved image and Critic feedback. Follow latest chooses the newest registered intact snapshot on event-driven reconciliation and explicit refresh; selecting a round pauses follow. The Activity tab receives ordered committed events, with independent connection status. The selected run is the only subscription; navigate away to abort it without stopping the backend run. Reconnect resumes the last accepted cursor (reopen replays from zero). Terminal 204 means history drained; Reconnect events or Refresh details can observe later committed changes. PNG is fetched as original bytes and checked against its stored SHA-256 and 200×200 RGB header. Loopback is a secure context for Web Crypto; no external image sources. Incomplete/invalid/missing images and reviews are explicit states. Logs presents canonical visible journal entries and expandable tool arguments/results as text. Metrics presents observed checkpoint counters, per-round summary and individual raw usage reports; aggregate tokens and billing remain unavailable. Relevant SSE events and terminal drain reconcile both panels independently; refresh errors keep labeled last-known data. Download PNG retrieves original saved bytes with SHA-256 verification; Export ZIP retrieves the backend's integrity-checked terminal evidence archive unchanged. Both check fresh metadata before/after transfer. Active runs cannot export ZIP; failed/interrupted runs may export intact evidence, not proof of success. The browser reports download initiation, not completed disk save. The score chart shows actual reviewed scores on a fixed 0–10 scale, with gaps for unavailable values; selecting a valid score selects the round. Compare rounds opens two independent same-run selections using verified original PNGs; unavailable and corrupt rounds remain unavailable. Mobile layout stacks images and chart scroll is contained. Browser layout and interaction still need local review. No client polling or automatic POST.

Unknown POST outcomes require history verification and explicit acknowledgment; no automatic retry. A boolean session marker survives reload if browser storage is enabled.

## Explicit offline mock preview

```sh
VITE_STUDIO_MODE=mock npm run dev
```

No real backend calls in this mode. It preserves the approved mock screens, fixtures and /states gallery; reload resets the demo. No actual artwork or evidence downloads. A mock build can be generated with `VITE_STUDIO_MODE=mock npm run build`; unset the variable for real builds. Default mode never falls back to fixtures on error.

No changes to backend or frozen Figma file. Docker Compose is Phase 13; final live acceptance is Phase 14. See [project state](../docs/PROJECT_STATE.md).

## Owner review corrections

Run titles are shortened for display only; expand Full painting prompt to inspect the original. Activity, Logs and raw usage reports use bounded client-side pages. Incomplete runs show the recorded reason. Stop generation requires confirmation and requests interruption of the matching API-owned task; wait for persisted Cancelled by user. Saved evidence is retained. Restart the backend after updating the branch because the new cancellation route requires the matching backend version. No live model call is needed to review historical UI.

## Phase 12.4.8 — Scrollable recent runs

Owner requested removal of the three-run sidebar limit before Phase 12.5. Recent runs now displays all loaded history records, newest first, in a bounded independently scrollable desktop list; the existing shared 50-record history pages are reachable via Load older runs, with loading/error/refresh feedback. The full history route remains available on tablet/mobile; navigation/status refresh retains existing first-page refresh behavior. Mock mode displays all local fixture records without network transport. Short subject labels and accessible full-subject link names retained. No backend, API, dependency, Figma or inference changes. Phase 12.5 not started.
