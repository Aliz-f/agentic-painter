# Frontend specification — Phase 11.1

Status: owner-approved scope, 2026-12-06; Phase 11.2 wireframes and Phase 11.3 high-fidelity designs owner-approved; Phase 11 design merged and closed; Phase 12.3 accepted by owner; Phase 12.4.1–12.4.4 REST and SSE foundation, eight endpoints implemented on draft PR #15; conversation, metrics and export not started. Based on [specification](SPEC.md), [requirements](REQUIREMENTS.md), [frozen architecture](ARCHITECTURE.md), [API contract](API.md), [data model](DATA_MODEL.md), [development workflow](DEVELOPMENT.md) and verified main `faa0279a4a53e7593695a9780fa0bfca157ea1b8`. Backend [PR #13](https://github.com/Aliz-f/agentic-painter/pull/13) is merged; [main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47665513627) passed all three jobs, 504 tests and 89 warnings per uv version.

## Purpose and scope

Agentic Painter is a local autonomous painting studio for a course demonstrator or developer. The user supplies a subject, observes Painter and Critic, inspects immutable 200x200 RGB round PNGs and actual feedback, browses prior runs, and downloads original evidence. The UI is not an agent orchestrator or a manual drawing editor. The independent CLI and course P0 obligations remain unchanged; UI is P1. Owner approved P2 score trend and same-run side-by-side snapshot comparison for design now and implementation after P0/P1 are satisfied; expanded metrics and GIF remain deferred. Basic observed counters may be shown in the P1 inspector using the existing endpoint; they are not required quality scores or billing metrics.

## User journeys and navigation

Proposed route names (client-only): / for Studio and new-run form, /runs for History, /runs/:id for the shared Studio/Run Detail layout. Round selection is local to the selected run (optional round query parameter); no backend mutation. Export is a contextual action, not a separate route. A history sidebar on desktop is a convenient shortcut, not a second source of truth. Browser back/forward and refresh preserve the selected run via URL. No automatic POST on navigation, reload, reconnect or retry of reads.

```mermaid
flowchart TD
  A[Open local Studio] --> H[Check health and history]
  H --> I[Enter subject]
  I --> P[Submit once]
  P --> Q{API response}
  Q -->|202| R[Run detail and SSE]
  Q -->|409 or error| E[Explain and refresh history]
  H --> B[Browse history]
  B --> R
  R --> S[Select saved round or follow latest]
  S --> V[Read feedback and tool events]
  R --> T{Terminal run}
  T -->|Yes| X[Download original evidence]
  T -->|No| R
```

## Screen inventory and layout

| ID | View | Required contents | Primary actions |
|---|---|---|---|
| UI-01 | Studio / new painting | Health/config status, subject textarea and character counter, run availability, empty canvas, brief two-agent explanation, history shortcut | Generate; use suggested winter subject; open history |
| UI-02 | Shared live run / run details | Subject, run ID and state, square canvas, saved-round strip, follow-latest toggle, Painter/Critic stage, selected-round feedback, tool/event inspector, conversation and observed metrics | Select round, follow latest, inspect details, refresh/reconnect reads |
| UI-03 | History | Newest-first persisted runs, subject, state, timestamps, stop reason if known; bounded pagination; no invented thumbnail when no registered image | Open run, load more, refresh, go to Studio |
| UI-04 | Contextual export | Original selected PNG when available, terminal ZIP with honest failure/interruption labels, download status and errors | Download PNG, download evidence ZIP, retry read |

Desktop design proposal: 1440x900 reference frame; left collapsible history/navigation (~240px), center workspace fluid with square painting and round strip, right inspector (~360px) with Activity, Feedback, Conversation, Metrics tabs. Keep subject form visible for new runs; selected run subject is read-only. Canvas is an original saved snapshot scaled for display only, not a drawing surface; no invented live partial frames. Show exact dimensions, round number, and whether waiting for first image. Default to follow latest when opening live run; selecting an older round pauses follow, with explicit return to latest. Feedback panel stays associated with the selected round; live activity is separately labeled. On terminal runs choose latest available saved round by default; no image placeholder masquerading as artwork.

Responsive proposals: desktop >=1200px three columns; tablet 768–1199px collapsible history and inspector below/alongside canvas where space permits; narrow 390px reference, usable down to 320 CSS px, one-column stacked canvas, round strip and tabbed inspector, history accessible via navigation. Do not rely on hover; allow horizontal scroll only inside intentionally scrollable strips or technical code blocks. Long subject/log text wraps, no fixed-height clipping of essential text.

## API-to-UI contract

Use relative same-origin paths, via Vite proxy to local backend in development and internal backend service in Phase 13. Backend is authoritative; no additional endpoints proposed.

| Method and path | Consumer / data | UI behavior |
|---|---|---|
| GET /api/health | Connection indicator; status, model_configured | Reachable and configured are separate; not a provider connectivity probe; allow history reads when not configured |
| POST /api/v1/runs | Subject only | Nonblank, <=2000 characters, valid UTF-8; send exactly subject; 202 opens returned run ID; fixed max_rounds 30 |
| GET /api/v1/runs | History items, limit, offset | Default 50; limit 1..100; newest first; refresh first page after creation/status changes; deduplicate run IDs when loading more |
| GET /api/v1/runs/{id} | Selected run and summary | Reconcile authoritative status, dates, reason, error; handle not found and changed terminal state |
| GET /api/v1/runs/{id}/rounds | Ordered saved/pending round records | Use actual round numbers and nullable image_url; do not infer missing rounds |
| GET /api/v1/runs/{id}/rounds/{n} | Selected round metadata and critic_feedback | Score, decision, strengths/issues/suggestions when present; not yet reviewed state |
| GET /api/v1/runs/{id}/rounds/{n}/image | Original verified image/png | Display exact image URL; preserve aspect ratio and original bytes for download; handle failed image loads |
| GET /api/v1/runs/{id}/events | SSE typed journal | Ordered live and replay; explicit named-event listeners or SSE parser; connection state independent of run |
| GET /api/v1/runs/{id}/conversation | Canonical visible journal projection | Preserve sequence, distinguish user/Painter/Critic/system; expandable tool arguments/results rendered as text |
| GET /api/v1/runs/{id}/metrics | Observed counters and checkpoints | Elapsed, reviewed/completed counts, prepared requests, tool calls/results/errors; null means unavailable; no inferred tokens/cost |
| GET /api/v1/runs/{id}/export | Terminal ZIP | Check response and media; download exact bytes; disable for active run, label failed/interrupted exports as evidence, not successful artwork |

Subject form offers the exact default winter-landscape prompt from SPEC as an optional fill action. Initial subject may be blank. No style field, editable round cap, model picker, API key input, pause/cancel/approve, delete/edit, or resume action. A read retry cannot create a new paid request. Disable submit while POST is pending and while a known active run exists; backend 409 still authoritative (including CLI or a different tab). If POST response is lost, do not auto-repeat: refresh history and ask user to verify whether a run was allocated before explicitly starting again. No unbounded history loading to infer whether all runs are inactive.

## State model and interaction rules

Run states: queued, running, completed, failed, interrupted. Separate connection states: checking, connected, reconnecting, disconnected; data fetch states: loading, available, empty, error; round states: pending, snapshot_saved, reviewed, incomplete, error (incomplete may retain an intact saved image without a committed review). A browser disconnect is not a run failure. Missing configuration is not provider failure. Completed with max_rounds means cap reached, not Critic approval. Critic STOP at cap retains critic_approved. Failed/interrupted is never success; show committed intact rounds when available. Later artifact_integrity failure supersedes earlier completion; do not erase original timeline. No silent auto-resume.

| Scenario | Design and interaction |
|---|---|
| Initial load / no history | Skeleton then meaningful empty state; no fabricated art |
| Config missing (503 on start) | Explain local server configuration/restart; keep history readable; no secret inputs |
| Queued / Painter drawing before saved PNG | Waiting status, no fake percentage or partial image |
| Snapshot saved / Critic pending | Show committed image and pending review, last actual event time |
| CONTINUE | Show actual issues and suggestions; next round begins only on backend event |
| STOP / critic_approved | Completion label and actual final review; enable terminal export |
| max_rounds | Cap reached label; do not imply approved |
| SSE disconnect / heartbeat silence | Reconnecting notice; last known image retained; no fabricated progress or cancellation |
| HTTP 409 | Start conflict or export not ready/changed; refresh authoritative run/history; no automatic POST |
| 404 / 422 / 415 | Not found or safe input/request error; retain user input; avoid echoing arbitrary response data |
| 400 / 403 | Local request rejected; check local proxy/origin configuration; no weakening security |
| 500 / transport failure | Safe read retry; distinguish image/export error from run terminal state |
| Failed / interrupted | Actual reason when available; preserve accessible committed artifacts; explicitly label incomplete |
| Later artifact corruption | Reconcile status; error banner, affected rounds marked unavailable, export may fail; no silent reapproval |

SSE: one selected-run subscription; register documented named events (run.started, round.started, painter.started, tool.called, tool.completed, canvas.updated, painter.completed, critic.started, critic.feedback, critic.completed, round.completed, run.completed, run.failed, run.interrupted, model.requested, agent.message, painter.handoff, model.usage). Treat unknown types forward-compatibly as safe text/metadata, not automatic state mutation. Track cursor per run with exact decimal event ID (avoid unsafe JS numeric rounding); deduplicate; reconnect using Last-Event-ID or after (header precedence); stop stale subscriptions and requests on selection changes. Heartbeat comments do not advance cursor. Do not close solely on first terminal event; drain replay/live window, honor 204 terminal drain, then reconcile detail/rounds/metrics/conversation. Explicit refresh/reopen observes later reconciliation. On unexpected cursor rejection, reset that run's projection and replay from zero; bounded backoff on transport failures. No client-side polling as substitute for SSE. Refresh REST projections on relevant committed events and terminal reconciliation, coalescing reads; no second source of run truth. Historical inspection does not start inference. Exact implementation and 204 detection/reconnect handling to be tested in Phase 12.

## Components and visual requirements

| Component | Key states / responsibilities |
|---|---|
| AppShell, Navigation, HistoryList, RunListItem | Selected/unselected, active/terminal, empty/loading/error, keyboard focus |
| BackendStatus, RunStatus, ConnectionStatus | Separate storage reachability, model configured, transport and run status |
| SubjectForm, GenerateButton | Empty/invalid/valid/submitting/disabled/conflict, 2000-character limit |
| CanvasViewer, RoundStrip, RoundItem | No image, saved, selected, reviewing, reviewed, unavailable, follow latest |
| AgentStage, ActivityTimeline, ToolEventRow | Painter/Critic/system labels, timestamps, tool success/error, expand args/results |
| CriticReview | Pending or actual score/decision/strengths/issues/suggestions, selected round identity |
| ConversationPanel, MetricsPanel | Ordered visible entries, null/unknown values, measured vs subjective labels |
| ExportActions, InlineNotice, EmptyState | Enabled/disabled/download/error, safe retry read, reason for unavailable |

Frozen design direction: dark-first creative/technical studio; Inter or comparable sans-serif and monospace technical details; neutral dark surfaces, purple primary, blue Painter, violet Critic, semantic success/warning/error accents. Approved core tokens: background #11151D, surface #1E2430, primary #A78BFA, Painter #60A5FA, Critic #C084FC, success #22C55E, warning #F59E0B, error #F87171, text #F3F4F6. Selected contrast pairs reviewed in UI_DESIGN; use dark foreground on primary and verify runtime contrasts. Propose 4/8px spacing scale, consistent radii and 44px touch targets. Keyboard navigation, visible focus, semantic labels, no color-only status, WCAG 2.2 AA contrast targets (4.5:1 normal text, 3:1 large text and relevant controls), reduced-motion support. Announce status changes and errors without announcing every tool event; preserve focus and scroll when reading older events; accessible canvas alt identifies run/round/subject, not unverified visual interpretation. No auto-scroll while user inspects history.

## Implementation boundary and Figma handoff

Phase 11: specification review; one native Figma Design file with overview, tokens/components, wireframes, desktop, responsive and state frames; owner feedback; documented frame links and approval; design PR review/CI/merge. Intended folder [Agentic Painter](https://www.figma.com/files/team/1690492610345827279/folder/706257829) in owner Education workspace. Folder placement is not yet verified: MCP accepts projectId, while provided URL uses folder; do not guess equivalence. If unsupported, create in authorized workspace and owner moves it. No Figma file created in 11.1.

Phase 12: owner-approved designs supplied to Figma Make for initial code generation with deterministic labeled mock fixtures only; hosted preview must not access the local API, actual secrets, or expose local backend. Export ZIP or separate repo, inspect licensing/dependencies/security, adapt to React/TypeScript/Vite and npm lockfile; integrate via feature branch into frontend/. Use reusable components, features, pages, hooks, services and types; same-origin proxy; isolate mock adapter from default actual API path. Do not trust generated code as complete or verified. No new services, external analytics, hosted assets required at runtime, credentials, direct provider calls, or remote deployment. Select concrete routing/state/testing libraries in Phase 12 only when justified; prefer native React/browser APIs. Figma Make direct editing/export not available in current MCP; owner executes Make and exports. A direct design-to-code implementation is fallback, subject to owner approval. Phase 13 handles Docker, Phase 14 fresh strict current-source real evidence and final delivery. No new paid model or Figma AI generation in this specification task.

```mermaid
flowchart LR
  S[Approved specification] --> D[Editable Figma Design]
  D --> F[Approved frames and tokens]
  F --> M[Figma Make with mock data]
  M --> Z[Export source for review]
  Z --> R[React TypeScript Vite]
  R -->|Relative REST and SSE| P[Same-origin Vite proxy]
  P --> A[Existing FastAPI]
```

## Acceptance and traceability

| Requirement | Design review gate | Phase 12 or later verification |
|---|---|---|
| FR-12 | Subject only, history, status, rounds, one-run conflict | 202, 409, 422, 503, read retry, lost acknowledgment, navigation tests |
| FR-13 | Ordered activity, reconnect and terminal states | Named events, cursor/dedup, replay, 204, corruption supersession, stale subscription tests |
| FR-14 | Canvas, feedback, timeline, tool inspector, accessible states | Snapshot/selected round correctness, tool/error rendering, keyboard and responsive tests |
| FR-15 | Original PNG and terminal export actions | Exact download bytes, active export blocked, failed/interrupted labeling, error/retry |
| FR-16 | Approved Figma frames and reusable components mapped to UI | Match approved layout/tokens, review imported code and component boundaries |
| NFR-01/03 | No secret input, local-only connection | No client credentials, same-origin proxy, no public exposure |
| NFR-02/04/05 | Concurrent conflict, durable history, explicit failure | Reload/reconnect and recovery test, no false success |
| NFR-06/07/08/09/13 | No new orchestration, scoped workflow | Deterministic UI lint/typecheck/test/build in Phase 12 CI, docs and reviewed PR |
| NFR-10 | Keyboard, focus, meaningful labels, contrast, responsive layout | Accessibility review and automated checks where practical |
| FR-17 / FR-18 | Compose deferred; score and comparison wireframes included | Phase 13 Compose / approved P2 enhancements after P0/P1 |

Design approval checklist: 4 view/action groups, core components, 1440 desktop and 390 narrow examples plus tablet behavior, all listed important states, no unsupported control, keyboard/focus/contrast review, Figma link and component mapping, owner approval. Phase 11 exit requires design PR and CI; Phase 11.1 exit requires owner review of this proposed spec before any design is created.

## Owner-approved decisions (2026-12-06)

1. Dark-first technical creative studio, rather than a light or neutral default.
2. Shared live and historical run workspace, separate history route, contextual export rather than standalone export page.
3. Three-panel desktop, stacked narrow layout; proposed reference sizes and inspector tabs.
4. Basic observed counters, plus score charts and same-run image comparison as approved P2 enhancements after required functionality. GIF remains deferred.
5. Native Figma Design first, Figma Make only after approval and export review; no backend changes or public exposure.

No open architectural change is proposed. See [UI design](UI_DESIGN.md) for wireframe links, token revisions and actual validation scope. Final visual design is frozen; implementation dependencies remain later decisions.

## Approved P2 behavior

Score chart uses persisted reviewed-round scores from the existing round records and metrics; actual round numbers, 0–10 scale, accessible numeric labels/table, no interpolation or zero substitution for missing or invalid scores. Scores are subjective and may decrease. Selecting a score selects the corresponding available round without changing backend state. Compare any two intact saved snapshots of the same run using original image URLs; equal aspect ratio, explicit round identities, actual score/decision when present, pending/unavailable states, stacked mobile layout. Never generate, modify or infer pixels; no additional model call or endpoint. Implement after P1 acceptance; GIF and cross-run comparison remain out of scope.

Owner accepted the existing Figma preview slots without embedded sample paintings on 2026-12-06. Actual UI uses backend image URLs; no historical example is a runtime default. See [final design freeze](UI_DESIGN.md). Phase 12.1–12.3 accepted; owner authorized REST foundation and four endpoints only; SSE and remaining integrations not authorized. See [Figma Make handoff](FIGMA_MAKE.md).

Phase 11 closed: [PR #14](https://github.com/Aliz-f/agentic-painter/pull/14) owner-authorized and squash-merged at `faa0279a4a53e7593695a9780fa0bfca157ea1b8` after [final-head CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672283010) passed at `03f0af302243e566cdb35704c1a15f9bf0cc0312`. [Post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672571168) passed all three jobs (504 tests and 89 warnings per backend job, 75 formatted Python files, 34 documentation files, historical evidence verified). PR and main trees match. Owner approved the frozen Figma file, all 15 high-fidelity frames, and retaining 12 labeled artwork preview slots without sample images. No runtime changes. See [frontend specification](FRONTEND.md) and [frozen design handoff](UI_DESIGN.md).

## Phase 12.3 — Mock frontend import and validation (2026-12-06)

Phase 12.1 preparation completed; owner supplied and approved review of the Figma Make export `Agentic Painter Studio.zip` (SHA-256 `e24d4d0960c5f7faf1a6b30caa457b7a24dc7f0cdfa556c232fb308787afcf4f`), authorized Phase 12.3 cleanup/import. [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) remains draft on `feat/phase-12-frontend`, main `faa0279a4a53e7593695a9780fa0bfca157ea1b8` unchanged. [Phase 12.1 CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47673555929) passed all three jobs. Imported 24 cleaned files in `15e08aef552c34870f7ea66d5bef642aed917ae1` with exact source-transfer SHA-256 checks; preserved nine UI components and original CSS, removed Figma infrastructure, external font references, Tailwind and pnpm, corrected mock run isolation, URL selection, duplicate start and form handling, added two mock service tests. Recovered and verified actual npm-generated lock (SHA-256 `ad742516d37c99c25df013a258cf0b5a1bf04af39fdbf9f30c1eb63b388e06d3`) in `dfe1d28e841ab5a7494e0f4b5c4366fc2b68453c`. [Frontend import verification](https://github.com/Aliz-f/agentic-painter/actions/runs/47681090367) passed initial dependency resolution, strict typecheck, two mock tests and build; [locked rerun](https://github.com/Aliz-f/agentic-painter/actions/runs/47681243484) passed npm ci, typecheck, both tests, Vite build. Local registry DNS blocked dependency install; mock tests passed locally. No local browser verification, full vulnerability/license review or runtime API integration yet. Mock-only in-memory adapter, loopback Vite server, no API proxy, image/ZIP downloads disabled; no actual painting or inference. Next: review the preview locally and separately authorize Phase 12.4 REST/SSE integration. No merge, backend changes, Codex or inference; Phase 13–14 not started. Credential rotation and final-current-source evidence remain open.

Dependency choices: retain exact direct versions React/React DOM 19.2.4, TypeScript 5.9.3, Vite 8.1.7 and the React plugin from the export; npm lockfile v3 has 57 package entries including optional platform packages, all resolved from npm registry with SHA-512 integrity; Linux CI installed 28 packages with lifecycle scripts disabled. Only two direct runtime dependencies. Lock metadata records MIT, Apache-2.0, MPL-2.0, ISC, BSD-3-Clause and 0BSD; this is preliminary metadata inspection, not a completed license or vulnerability audit. Removed unneeded generated favicon with unclear attribution, external fonts and Tailwind preflight; local system font fallbacks with explicit CSS reset. Strict TS check and Vite production bundle passed on hosted Node 22. Mock preview retains example-only controls and labels; one queued mock run per page session, reload resets demo. Browser behavior, responsive/a11y testing and actual state/event/error semantics are later verification requirements. No claims of visual browser equivalence or final UI acceptance.

## Phase 12.4.1–12.4.2 — REST checkpoint

Phase 12.4.1–12.4.2 authorized by owner following local mock UI approval (no independent browser screenshots or detailed test report supplied). Exact accepted mock head `1e48be0ad77a8f2dadcb4702587aa6a101b85b07` passed [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47681401730) and [repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47681401748), all four jobs. [Draft PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) remains on `feat/phase-12-frontend`, main `faa0279` unchanged. Four REST endpoints now integrated: health, start (subject only, fixed 30 cap, explicit user POST), paginated run history, run detail. Strict wire DTO decoders and presentation mappers; relative same-origin HTTP with timeouts, sanitized errors and no retries; loopback Vite dev/preview proxy to 127.0.0.1:8000. Default real mode, explicitly selected mock mode retained with the original UI and isolated fixtures. Real run detail shows persisted metadata/checkpoint count, reason, incomplete/integrity state; round viewer, feedback, activity, conversation, metrics, compare and export are explicitly unavailable until their respective integration steps, never substituted with fixtures. No client polling or SSE yet. Lost/malformed POST acknowledgment, transport or uncertain server error triggers history verification and explicit user acknowledgment; a boolean sessionStorage marker is written before POST, retained on uncertain outcomes and removed only after definite result or owner review. No subject or credentials persisted in browser storage; in-memory guard remains if storage is unavailable. New submissions disabled when known active, pending, history unavailable or backend/model config missing; backend 409 authoritative. No auto-start on navigation or reload. Safe GET refreshes and stale-response cancellation; bounded pagination tracks raw offsets. Owner can inspect known active run via details/refresh. No backend changes, new dependencies or lock changes, no Codex, no actual inference, no Phase 12.4.3/4 or later work. Before any real inference replace exposed credential. Full browser/a11y/security/license and final live evidence remain outstanding.

Implementation `1af3f35fb7560a9481931a635da8385aee48f727` first frontend CI [47682625787](https://github.com/Aliz-f/agentic-painter/actions/runs/47682625787): npm ci and typecheck passed, Node strip-only test runner rejected parameter property syntax; corrected in `0a48eb60154f74e1432a2116afe46619b87407db`. [Frontend rerun](https://github.com/Aliz-f/agentic-painter/actions/runs/47682796884) passed 16 tests, typecheck, build; [repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47682796932) passed. Added offline proxy test with ephemeral loopback fake backend and explicit resolved proxy target assertion; [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47683027307) at `e445594396304f97ca909b4a949b0491454d4e97` passed locked install, typecheck, all 17 tests (2 existing mock, 14 REST/guard, 1 real Vite proxy to offline fixture), default real and explicit mock builds. No request reached actual backend/model; POST test requests addressed only injected fetch or offline fixture. Final documentation/navigation-key correction requires exact-head CI recheck. Backend checks remain unchanged; no merge. Local browser integration not yet verified by assistant; owner mock approval is user-reported. Next: review CI and real UI read-only, then separately authorize round metadata/PNG and feedback integration (12.4.3).

## Phase 12.4.3 — Saved round checkpoint

Phase 12.4.3 authorized conditionally; verified exact prior head `9b3e84fdff7760c206c1d88880530c857e5ae5e6` [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47683266256) and [repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47683266182), all four jobs successful before editing. [Draft PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) remains on `feat/phase-12-frontend`, main `faa0279a4a53e7593695a9780fa0bfca157ea1b8` unchanged. Round list, selected round detail, original PNG GET now integrated (7/11 endpoints). Strict wire DTOs preserve actual round identities, five persisted statuses including backend `incomplete`, nullable fields, score and image/review association. Default follow latest intact registered snapshot (or newest record if no saved image); manual selection retains number across refresh and does not fabricate missing rows. One selected detail projection feeds both canvas and feedback. Independent list/detail GETs are not atomic; changed status or digest requires explicit refresh. Known run-level affected-round integrity flags override stale list metadata. Flagged rounds suppress historical score/review and image; intact incomplete snapshots can display without invented review. PNG transport checks status/media, same-origin canonical URL, 200×200 8-bit RGB IHDR, and SHA-256 against stored hash via Web Crypto; original bytes rendered using revocable object URL, browser decode/dimension errors shown explicitly. Refresh and selection cancel obsolete reads and clear unconfirmed image/review rather than display stale evidence; no live polling. This is a conservative REST checkpoint, not a fully synchronized live view. Feedback uses actual score, STOP/CONTINUE, strengths, issues, suggestions, rationale; recorded STOP is not itself proof of terminal success. Existing explicit mock mode preserved. Activity/SSE, conversation, metrics, downloads, real P2 score trend/compare remain unavailable. No backend, dependency, lock, Figma changes, Codex or inference; no merge. Before any real inference replace exposed credential.

Implementation `def7270148208aae8d686be2d064684d09b2e56f` passed [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47684061142) with 26 tests. Integrity reconciliation `2963e89b4466d01bfda15c3fb7d5f18cf8fb398a` passed [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47684228068): locked npm install, strict typecheck, 29 tests (17 prior + 12 new round/PNG tests), both real and mock production builds. Tests inject fetch responses and read existing historical robot PNG/review only as test fixtures, verify exact original bytes and SHA-256, reject foreign/malformed identity, review mismatch, wrong media/hash/dimensions, canceled reads, and stale/corrupt metadata. Prior isolated Vite proxy test remains offline. No actual provider or backend requests in these frontend tests. Final documentation head needs its own CI result; browser rendering/interaction and live backend read-only acceptance not independently exercised in this step; browser accessibility, licensing/security audit, final live evidence remain outstanding. Next: review exact-head CI and owner read-only UI with existing persisted runs, then separately authorize 12.4.4 SSE. Do not start it now.

## Phase 12.4.4 — SSE checkpoint

Phase 12.4.4 authorized conditionally; verified exact prior head `95a2db24d84b4f382b66b73b2aa8041e64eeb28a` [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47684364663) and [repository CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47684364645), all four jobs passed before implementation. Draft [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) remains on `feat/phase-12-frontend`; main `faa0279a4a53e7593695a9780fa0bfca157ea1b8` unchanged. Eight of eleven endpoints integrated, now including GET events. One selected-run fetch-based SSE subscription with exact canonical decimal cursor and BigInt comparison (signed SQLite 64-bit max), lexical envelope ID equality, UTF-8 streaming parser, CR/LF boundaries, comment heartbeats, explicit event/id, ordered contiguous delivery, duplicate suppression, unknown event safe metadata, no cursor advancement for partial/invalid/gap frames. Last-Event-ID on every connection. Idle timeout 30 seconds; five consecutive no-progress reconnect delays 250/500/1000/2000/4000 ms; progress resets backoff. HTTP 422 with nonzero cursor resets projection and replays from zero once per attempt; repeat rejection or permanent 4xx stops, manual reconnect available. Never stop at first terminal event; reconnect at EOF until 204 or bounded failure; 204 marks journal drained and triggers final read. Explicit refresh/reconnect can discover later integrity supersession. Aborted navigation prevents stale callbacks, cancels stream reader and REST reads, does not stop run. Cursor stored in selected-run memory only; reopening replays from zero, manual reconnect resumes. No automatic POST or client polling. Activity shows ordered recorded event names, timestamps, Painter/Critic stages, tool names/status from backend fields, cursor, separate connection state; last 200 displayed with earlier-event expansion, all accepted activity records retained for current run. Raw arguments/results and conversation/metrics UI deferred. Run and round REST data are authoritative; relevant commits, connect and drain schedule serialized coalesced REST batches with one trailing refresh when dirty, independent GETs are not atomic. 422 clears projections and invalidates pending reads. Follow latest updates on saved round reconciliation; manual selection preserved. Valid last-known snapshots remain on transport disconnect; run integrity event affected rounds immediately suppressed, prior completion not treated as current success when failure recorded. Selected metadata remains bound to round/digests, original verified PNGs only. No backend, dependency, lock, Figma changes, Codex or inference; no merge. Before any real inference replace exposed credential.

Transport commit `b1fc30b4e054f51d8efcca09f08853aa8f8b6d29` [CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47685168045) failed typecheck due to ES2022 Object.hasOwn under ES2020; fixed in workspace integration `e624e2e0917ff97aa48792288357387efa5a146f`, [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47685290006) passed 40 tests and both builds. Reset invalidation `cdbe454f8849687b6cec62754f516be90ddc5247` [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47685398516) passed 43 tests. Extended existing proxy test at `7c8eeada50ce77243fe5386afdb41df2f9c1bbaf` [frontend CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47685480898) passed locked npm install, strict typecheck, 43 tests (29 prior + 14 SSE/reconciliation), real and mock builds, actual SSE GET/reconnect/204 and Last-Event-ID through Vite to ephemeral loopback fixture. Tests cover large IDs, partial UTF-8 and frame boundaries, duplicate/unknown/gap events, terminal supersession, cursor rejection, retry exhaustion, idle/cancellation, coalescing/reset stale reads. Final activity payload mapping and docs commit adds a 44th test; final exact-head CI required. Browser rendering/interaction and real backend read-only acceptance not independently exercised; full accessibility, security/license review and final-current-source evidence remain open. No real provider requests. Next: verify final CI and review, separately authorize 12.4.5 conversation/metrics. Do not start it now.
