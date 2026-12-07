# Frontend behavior

The local React/TypeScript studio renders persisted backend data through REST and SSE. It does not execute agents or invent model results.

## Navigation and workspace

| Area | Behavior |
|---|---|
| New painting | Subject-only form, explicit start, disable duplicate start while pending/active |
| Studio / run detail | Selected run, saved round navigation, original 200×200 image, current status and terminal reason |
| Activity | Painter and Critic stage, ordered events, logical request timer, current attempt number and timer, retry reason/backoff |
| Feedback | Structured strengths, issues, suggestions, rationale, decision and optional score for selected round |
| Logs | Visible model messages, tool arguments/results and recorded review events |
| Metrics | Observed provider attempts/retries, logical requests, available usage reports, per-round tool/primitives and elapsed time |
| History | Paginated durable run list, recent runs and selection |
| Comparison | Two intact saved rounds of the same run, original image URLs, actual decisions and scores |
| Export | Selected saved PNG and intact terminal evidence ZIP |
| Stop generation | Confirmed cancellation of matching active API-owned task; wait for persisted interruption |

The app uses client navigation for `/`, `/runs` and `/runs/:id`. Round selection is local to the selected run. Browser back/forward and refresh preserve run selection. A selection does not mutate the backend. Recent titles may be compacted for display; full subject remains available.

```mermaid
flowchart LR
  R[Run selection] --> H[REST snapshot]
  R --> S[One selected-run SSE stream]
  H --> W[Workspace]
  S --> E[Event projection and reconciliation]
  E --> W
  W --> I[Round, review, comparison and metrics]
```

## State and recovery

Distinguish queued, running, completed, failed and interrupted run states from transport connection state. A browser disconnect is not a failed run. Completed by round cap is different from Critic approval. Missing provider configuration leaves reads available. An active/unknown start response must not be blindly repeated; reconcile with history first. A 409 remains authoritative even if another tab or CLI initiated the run.

SSE uses stable cursors and reconnects via Last-Event-ID. Render events only when committed; reconcile terminal state through authoritative reads. An incomplete round can have a saved original image but no review. Scoreless valid reviews preserve STOP/CONTINUE and show Not scored, never zero. Subjective score trends may fall or contain missing data. Corrupt artifacts show a safe unavailable state, not substitutes.

Live timers estimate elapsed and remaining seconds from backend event timestamps and stop updating after terminal status or disconnection. The backend enforces the actual deadlines. Activity, conversation and usage are paginated or scrollable rather than unbounded panels.

## HTTP and browser safety

The API is accessed only through relative same-origin paths. Wire records are validated before display; errors are sanitized. The browser has no model key, API base, direct provider calls or mock fallback. Artifact downloads check referenced image integrity and current metadata. No automatic POST after a lost acknowledgment; no automatic retry of cancellation. See [API contract](API.md).

## Implementation and verification

[Frontend source map and startup](../frontend/README.md) · [Design reference](UI_DESIGN.md) · [Testing](TESTING.md). Use the existing responsive CSS, keyboard-accessible controls and local system fonts. The UI represents original backend evidence, not designed placeholders.
