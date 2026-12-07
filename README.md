# Agentic Painter

A multimodal multi-agent AI painting application built with Google ADK. The native CLI and local REST/SSE backend share the same autonomous Painter–Critic workflow, SQLite history and independently verifiable evidence bundles. The browser dashboard provides live activity, saved images, reviews, history, comparison and evidence exports. Docker Compose provides a local two-container deployment.

**Status:** Phases 00–13 merged and closed. Phase 13.1 reliability implementation and final review are recorded in [PR #18](https://github.com/Aliz-f/agentic-painter/pull/18). After its merge, [Phase 14 final assignment delivery](docs/ROADMAP.md#phase-14-delivery-checklist) is next; live final-source evidence remains required. See [project state](docs/PROJECT_STATE.md).

```mermaid
flowchart LR
  U[CLI or local web] --> A[Shared application service]
  A --> P[ADK Painter]
  P --> X[200x200 PNG]
  X --> C[ADK Critic]
  C -->|Feedback| P
  C -->|Stop or cap| O[Images and logs]
```

## Design baseline
The assignment implementation uses Python, Google ADK 2.14.1, LiteLLM 1.109.1, the required Gemma 4 model through Lehmus AI, and Pillow. Python dependencies are managed by uv; Ruff handles linting and formatting. FastAPI, SQLite, React/TypeScript/Vite, Figma and local Docker Compose belong to the agreed P1 local application roadmap, beyond the course's P0 minimum; P2 alone is optional. No Nginx or production infrastructure is implemented or planned.

Default CLI subject: stylized northern lights over a snowy Finnish landscape with a moon, mountains, pine trees and a partially frozen lake. The curated assignment evidence uses a friendly blue robot portrait so feedback can be applied through safe local edits rather than destructive scene repainting.

## Assignment checklist

| Requirement | Implementation / evidence |
|---|---|
| Two ADK agents and native orchestration | Painter and Critic are distinct `LlmAgent` instances inside one `LoopAgent(max_iterations=30)` invocation. |
| Actual multimodal input | Both agents receive an inline `image/png`; Critic is bound to the exact immutable saved round bytes. |
| 200×200 drawing and tools | One persistent RGB canvas, fourteen generic pixel primitives plus atomic batch, and one numbered PNG per completed Painter turn. |
| Iterative feedback | [Robot portrait evidence](examples/robot-portrait) records two rounds, both reviews, all events and the full visible conversation. |
| Reproducible submission | [Locked backend requirements](backend/requirements.txt), CLI instructions below, offline verifier, README observations and exported run ZIP support. |

The committed robot bundle demonstrates real feedback-driven improvement but predates the latest source/configuration fingerprint. Before final submission, generate a completed, current-source run with a valid replacement key that demonstrates actual feedback-driven refinement, and pass both strict verifier flags as described under [offline evidence verification](#offline-evidence-verification). Do not alter historical evidence to make it appear current.

## Run with Docker Compose (recommended)

From the repository root, stop old native processes and run:

```sh
mkdir -p data
test -f .env || cp .env.example .env
sh scripts/start.sh
```

The startup command prints the browser and API addresses after both containers are healthy. Open http://127.0.0.1:5173. The backend is internal; existing `./data` history persists. Leave the key blank for read-only history or configure a valid replacement in the ignored `.env` and connect to university VPN before generating. `docker compose down` stops the app without deleting host data. See [deployment guide](docs/DEPLOYMENT.md) for CLI, health checks, ownership, VPN diagnostics and evidence validation.

## Local web interface (without Docker)

Start the backend from `backend/`:

```sh
uv sync --locked
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

In a separate terminal, from `frontend/`:

```sh
npm ci --ignore-scripts
npm run dev
```

Open http://127.0.0.1:5173. For historical read-only access no model credential is required. Starting a painting requires the configured course model, valid secret in the ignored environment and university network/VPN. The UI displays only backend-derived results; never falls back to demonstration records. See [frontend guide](frontend/README.md).

## Documentation
- [Native Painter–Critic workflow and CLI](docs/WORKFLOW.md)
- [Critic agent and standalone demo](docs/CRITIC.md)
- [Painter agent and standalone demo](docs/PAINTER.md)
- [Multimodal integration and vision probe](docs/VISION.md)
- [Canvas engine and drawing tools](docs/CANVAS.md)
- [Backend foundation and local probe](docs/FOUNDATION.md)
- [Project state / handoff](docs/PROJECT_STATE.md)
- [Architecture decisions](docs/decisions/README.md)
- [Changelog](CHANGELOG.md)
- [Specification](docs/SPEC.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Agent design](docs/AGENTS.md)
- [API](docs/API.md)
- [Data model](docs/DATA_MODEL.md)
- [Testing](docs/TESTING.md)
- [Roadmap](docs/ROADMAP.md)
- [Development workflow](docs/DEVELOPMENT.md)

Planning checks: run `python3 scripts/check_docs.py`. From `backend/`, use `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest`. The generated, committed `backend/requirements.txt` preserves the course's exact pins for graders using `python -m pip install -r backend/requirements.txt`. Lehmus access requires university network/VPN. Keep the key in local environment only.

## Why this design

The system uses the Generator–Critic pattern because it maps directly to the assignment: Painter makes a visible change, Critic independently evaluates the exact saved pixels, and native ADK orchestration returns actionable feedback for the next round. `LoopAgent` owns the Painter-then-Critic sequence and 30-round cap; Python only observes events and persists evidence.

Painter receives fourteen generic primitives plus an atomic batch. Lines, polygons, ellipses and gradients establish composition and silhouettes; curves, arcs and soft brushes support organic forms and lighting; points and patterns add repeated detail efficiently. They remain generic rather than drawing a hardcoded subject. Critic receives no drawing tools—only a validated review tool that records feedback before requesting native loop exit for STOP.

## Current executable diagnostic
Use uv >=0.10.0,<1.0 (CI checks 0.10.0 and 0.13.13), copy `.env.example` to `.env` if it does not exist, and set only `LEHMUS_API_KEY` locally. The example already contains the required non-secret course model and endpoint. Preserve existing `.env` values when updating. Connect to university network/VPN. From `backend/`, run `uv sync --locked` followed by `uv run --locked python -m app.probe`. See [foundation instructions](docs/FOUNDATION.md). This is a text-only diagnostic, not the painting application.

## Canvas engine
The independent 200x200 RGB canvas supports fourteen generic drawing primitives plus atomic batch, with opacity, optional anti-aliasing, outlines, rotation, curves, brush effects and textures, validated arguments, immutable PNG snapshots and structured tool results. See [canvas documentation](docs/CANVAS.md). It can be exercised offline; no model is called by canvas tests.

## Multimodal diagnostic
From backend/ with local .env configured and university network/VPN connected, run `uv run --locked python -m app.vision_probe`. It sends a real randomized 200x200 PNG through ADK and checks the visual answer. See [vision documentation](docs/VISION.md). Offline CI verifies the adapter path with a mocked client; the owner reported successful local text and vision probes on 2026-12-05. See the [validation record](docs/VISION.md#validation-record).

## Standalone Painter demo
From backend/ with root .env configured and university network/VPN connected:

    uv run --locked python -m app.painter_demo --subject "A red circle on a blue background"

The native ADK agent receives the actual canvas image and chooses drawing tool calls. The demo creates a unique local journal at start, streams progress and checkpoints conversation.jsonl, summary.json and partial.png. Successful visible changes and a final summary publish painting.png; interrupted/failed runs retain partial.png and the reason with a nonzero exit. See [Painter documentation](docs/PAINTER.md) for limits, advanced options and verification. Live primitive execution, autonomous completion and complex scalar batch execution are verified from owner-provided evidence. The final hard checkpoint and the new endpoint recovery are documented; a fresh hard run is optional follow-up evidence, not proof already obtained; standalone Critic is implemented; the native workflow is described below.

At the ADK adapter boundary, batch drawing advertises one JSON-text operations parameter, accepting legacy arrays, flattened or canonical nested operations and unambiguous numeric strings. Observed provider transport typos are repaired only when their meaning is structurally unambiguous: a missing opening quote on an allowlisted field name, or one missing outer operation-closing brace for each otherwise complete `tool`/`arguments` object. Repairs are staged: allowlisted keys are recognized outside strings at object-field boundaries, followed by strict reparse. Only if parsing still fails may a structural outer-array walker restore missing closing braces of complete canonical tool/arguments pairs; strict reparse and full validation precede atomic execution. A valid hex color redundantly wrapped in a second pair of quotes is similarly unwrapped; arbitrary strings and invalid colors are not. Unknown fields, duplicate keys, missing array delimiters and other syntax errors remain rejected. All drawing tools retain the exact coordinate-200 recovery. Scalar coordinates outside 0..199 are rejected before preview with the exact field and value plus 200x200 guidance. Reversed x/y corner pairs are reordered and logged only for box-region tools (rectangle, ellipse, gradient, arc, rounded rectangle and pattern); directional lines and point sequences are never reordered, and the canvas engine itself remains strict. Direct primitives and ordinary batch arrays use pixel positions. An explicit JSON batch envelope with `coordinate_space: normalized_1000` maps every integer x/y position from 0..999 to nearest pixels 0..199; sizes, angles and other parameters are unchanged. Untagged out-of-range positions remain rejected. Typed coordinate-range rejections and policy deferrals do not advance the batch breaker; two counted failures without a successful batch still disable it. Production workflow defers sibling calls after the first rejection in a response and preserves an actionable error across rounds. Modestly overflowing unoutlined, unrotated convex polygon fills can also be geometrically clipped at the agent boundary, with a 32-pixel allowance. Modestly overflowing terminal polyline segments are clipped to boundary intersections within the same allowance, provided at least one vertex is inside and all interior vertices are inside. More distant or interior polyline errors identify the offending vertex and, for an eligible terminal segment, its boundary intersection. Other out-of-range arguments remain rejected. Canvas validation remains strict. Logs report corrections and separate batch statistics. Use `--no-batch` for a primitive-only diagnostic. The terminal prints specific tool error messages and the journal records fallback.

Run the [three-level Painter benchmark](docs/PAINTER_BENCHMARK.md) from backend/ with the configured model and university network/VPN. The optional `--snapshots` flag retains observed revision PNGs and their hashes. The summary records available token usage, tool and model latency, unchanged tools, repeated primitive operations, primitive counts, original/sent history-text sizes, context compaction counts and the effective prompt hash. Completed status verifies execution, not independent artistic quality.

## Standalone Critic demo

Evaluate a previously generated 200x200 RGB PNG without changing it. From backend/ with the same configured model and university network/VPN:

    uv run --locked python -m app.critic_demo --image ../data/painter-demos/RUN_ID/painting.png --subject "A red circle on a blue background"

Use the actual subject of the supplied image. The Critic submits one validated structured assessment and makes its own CONTINUE or STOP decision. The diagnostic saves reviewed.png, review.json on success, summary.json and conversation.jsonl. STOP invokes native ADK escalation only after storing the review; there is no production loop in this diagnostic. See [Critic documentation](docs/CRITIC.md) for testing and limits. Owner-reported live Critic reviews correctly accepted the simple completed image and rejected the blank and complex incomplete images. The tuned version passed all four owner-reported follow-up reviews, including a simulated round 2 with resolved feedback; see [Critic validation](docs/CRITIC.md). Phase 06 was squash-merged in PR #7.

## Autonomous painting CLI

From backend/ with root .env configured and university network/VPN:

    uv sync --locked
    uv run --locked python -m app.main --subject "A red circle on a blue background"

A single native ADK LoopAgent orders Painter and Critic, with a maximum of 30 rounds and validated Critic-only early approval. Each turn uses actual image input. Painter requests retain current-turn tool exchanges and bounded latest feedback; Critic receives only the exact current saved PNG plus textual feedback. Prior full conversation is preserved in the journal. The output directory contains numbered round PNGs, full validated reviews, visible conversation, event records and summary. The CLI reports failure or interruption distinctly and keeps partial evidence. Use the documented defaults for the standard acceptance protocol; a valid STOP or 30-round completion remains valid under other budgets. Lower `--max-llm-calls` or `--timeout` values can interrupt before STOP/round 30; interrupted runs are diagnostic evidence, not successful completion. See [workflow documentation](docs/WORKFLOW.md) for all options and live validation procedure.

`--max-llm-calls` is a ceiling, not a quality target. A value such as 400 permits a costly long run; to conserve credit, start with the curated compact subject or a diagnostic ceiling near 60 and keep any interrupted result labeled as diagnostic evidence.

### Observed real-model results

The curated [robot portrait run](examples/robot-portrait) completed two rounds in nine prepared model requests. Round 1 already had a centered blue head, yellow eyes, bolts, panel lines, highlights and shadow, but its mouth was a weak thin line and the antenna looked like a dot. Critic returned CONTINUE/6 with those two localized repairs. Round 2 added a clear antenna stem and strengthened the curved smile while preserving every successful element; Critic returned STOP/10. The original bundle passes exact-byte, transcript, ordering and schema verification. Its fingerprint matched source revision `8868b37`; the subsequent batch key-quote repair is covered offline rather than by another paid run.

Earlier landscape experiments remain documented because they exposed real limitations: broad refinements could obscure successful features, and a two-image previous/current Critic request led the provider to approve the wrong visual state. Production Critic input now contains exactly one image—the current saved round—with prior feedback supplied as text. Artistic quality is still model-dependent; internal verification proves evidence consistency, not that a score is objectively correct.

A later Japanese-garden run completed ten rounds and 63 requests, but exposed invalid 1000-scale coordinates, a far-outside polyline and one STOP review missing its mandatory empty `suggestions` array. The guards preserved the image and the Critic retry succeeded. Visual inspection found the final bridge and flat fish shapes only moderately convincing despite STOP/9, so this run is regression evidence rather than the curated submission example. The exact failures and offline follow-up are documented in [workflow evidence](docs/WORKFLOW.md#post-closure-japanese-garden-replay).

### Offline evidence verification

From backend/, verify a completed original run directory without invoking the model or requiring credentials:

    uv run --locked python -m app.verify_run ../examples/robot-portrait

The verifier checks original PNG bytes and hashes, numbered reviews and their schema, original task agreement, refinement-start image continuity, turn/request ordering, terminal status and transcript consistency. CI verifies the committed historical robot bundle without credentials or network access. `--require-current-source` additionally checks the active checkout and succeeds for this bundle at recorded source revision `8868b37`; it is expected to reject the later compatibility-only source delta. For final delivery, run `uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source --require-assignment`. The separate assignment check requires the recorded course model and exact non-secret endpoint, current uv.lock hash, Python >=3.11, required ADK/LiteLLM pins and locked Pillow version. Other endpoints are not persisted to avoid exposing embedded credentials. Historical bundles without the new fields remain internally verifiable but fail the strict assignment check. This verifies recorded configuration, not external provider authenticity or the entire installed environment. Internal consistency is also checked before the engine reports completion. It does not certify the artistic score or external provider authenticity. Retain the original PNGs, not chat-transcoded previews. See [workflow evidence](docs/WORKFLOW.md#engineering-closure-checks) for the actual experimental observations and remaining limitations.

## Durable local run history (Phase 08)

The existing CLI now uses the application run service and a local SQLite store. Default artifacts remain in `data/runs/<uuid>/`; metadata and canonical ordered events live in `data/painter.sqlite3`. A nonstandard `--output-dir` has its own store (`painter.sqlite3` inside that directory, or beside it when its basename is `runs`). One active owner per store is enforced by an exclusive POSIX file lock plus a database constraint; separate stores may run independently. A later CLI start reconciles abandoned queued/running runs as interrupted, never resumes them, quarantines unreferenced numbered artifacts and flags missing/corrupt references. JSONL, conversation and summary files remain independently verifiable evidence projections. Earlier file-only run directories are left intact and are not automatically imported into SQLite. Phase 08 introduced storage and Phase 09 added the API described below; the current browser UI and Compose deployment use that same persisted backend. See [persistence contract](docs/DATA_MODEL.md).

History queries initialize an absent/empty database automatically. Reconciliation keeps historical review counts even when an artifact later becomes invalid; inspect the run's summary.artifact_integrity field for detected affected rounds and valid reviewed count. Read queries do not reconcile active or abandoned runs implicitly. See [data model](docs/DATA_MODEL.md).

## Local REST/SSE backend (Phase 09)

From `backend/`, after `uv sync --locked`:

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Open http://127.0.0.1:8000/docs for interactive OpenAPI documentation. Health and history require no model call. New runs require valid root `.env` or exported settings and network access to Lehmus; replace the exposed credential before further live requests. If model configuration is absent, history remains readable but POST returns 503; restart the server after configuring it. Use one worker and localhost only. Browser requests must use a loopback origin and a trusted Host (localhost or 127.0.0.1; internal backend host is reserved for the Compose Vite proxy). Non-browser local clients without Origin remain supported. No cross-origin CORS access is enabled. No `--reload` while painting. The CLI and API share the default data store and exclusive run lock.

```bash
curl -sS http://127.0.0.1:8000/api/health
curl -sS http://127.0.0.1:8000/api/v1/runs
curl -sS -X POST http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"subject":"A red circle on a blue background"}'
# Replace RUN_ID with the returned run_id.
curl -N http://127.0.0.1:8000/api/v1/runs/RUN_ID/events
curl -sS http://127.0.0.1:8000/api/v1/runs/RUN_ID/rounds
curl -f -o painting.zip http://127.0.0.1:8000/api/v1/runs/RUN_ID/export
```

POST returns HTTP 202 after durable queued allocation; the run continues independently of client connections. An overlapping start returns 409. SSE replays durable ordered IDs, streams new committed events and heartbeats, and returns 204 when a terminal cursor has no more events. To resume, send Last-Event-ID. Export is available only for terminal runs with intact referenced artifacts; it includes exact numbered PNG/review bytes and canonical summary, events and conversation, not arbitrary local files. See [API contract](docs/API.md) for all endpoints, fields, errors, replay, metrics and export semantics.

## Backend acceptance (Phase 10)

From `backend/`, run the new local TCP tests and acceptance-validator tests (no provider credentials or inference needed):

```bash
uv run --locked pytest tests/test_backend_tcp.py tests/test_backend_acceptance.py
```

For real-model validation, start the normal local API as above with the course configuration and a valid replacement key, then create one suitable subject through POST or Swagger UI. Prefer a moderately detailed subject that can elicit feedback-driven refinement without the costly hard benchmark. After the run actually reaches completed, copy its returned run ID and run this read-only check from the same checkout while the API is still listening:

```bash
uv run --locked python -m app.validate_backend --run-id RUN_ID
```

Use `--port` for a non-default local port. It performs only GET requests to 127.0.0.1, checks the current source and recorded assignment configuration, verifies the ZIP with the independent evidence verifier, and compares HTTP round/review/image bytes, ordered SSE and reconnect history, conversation, metrics and terminal state. It uses temporary files and does not change run data or trigger a new painting. A completed run from older source (including an earlier phase) fails the strict source check by design. Inspect the original saved images and Critic feedback manually; a successful mechanical check is not proof of artistic quality or external provider authenticity. See [backend validation](docs/BACKEND_VALIDATION.md).

## Model reliability settings (Phase 13.1)

The CLI and Docker/web backend share validated settings from the root `.env`. See [execution settings](docs/DEPLOYMENT.md#execution-settings-phase-131) and `.env.example`. Existing files need not be overwritten: unset options use the new defaults, but explicitly configured older timeouts must be updated to use the current profile. The example file explicitly selects 40/40/10 per-turn call caps; omitted keys retain conservative 12/8/5 fallback limits. Defaults now allow four 120-second attempts with 2/4/8-second backoff inside a 510-second logical request, with a 30-minute overall run cap. Initial/refinement/Critic turn targets are 600/540/540 seconds; the existing 60-second hard-turn grace remains. Startup rejects inconsistent budgets. During a turn, the Painter can continue if one full attempt fits; a full four-attempt sequence is not guaranteed late in a turn. Stop any active run before applying settings and rebuild/recreate the services using `sh scripts/start.sh`. Longer budgets do not guarantee provider availability. The Activity inspector distinguishes transport waiting, retries and terminal failure; a cancelled or interrupted run never counts as assignment success.

### Diagnose first-call failures

After updating the existing root `.env` values (do not overwrite the credential), recreate the backend and run `docker compose exec backend python -m app.connectivity`. The command checks DNS/TCP/TLS and authenticated model metadata without inference. See [the troubleshooting procedure](docs/DEPLOYMENT.md#first-call-failure-diagnosis). A real model response remains an owner-side acceptance check. The explicit `docker compose exec backend python -m app.probe` text probe uses the same bounded retry policy; it is not a vision or painting test. Follow the [Phase 14 checklist](docs/ROADMAP.md#phase-14-delivery-checklist) after successful connectivity.
