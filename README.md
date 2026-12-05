# Agentic Painter

A multimodal multi-agent AI painting studio built with Google ADK, featuring autonomous Painter–Critic collaboration, iterative visual refinement, real-time monitoring, and local Docker deployment.

**Status:** Phases 00–06 merged; Phase 07 native workflow delivered in [PR #8](https://github.com/Aliz-f/agentic-painter/pull/8) and owner-authorized for closure after final checks. [376-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47581637856) passed both uv versions. Real multi-round Painter–Critic collaboration demonstrated, with variable artistic quality. Phase 08 persistence is next after merge; web UI and Docker are not yet implemented. See [current project state](docs/PROJECT_STATE.md).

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
Python, Google ADK 2.14.1, LiteLLM 1.109.1, Gemma 4 through Lehmus AI, Pillow, FastAPI, SQLite, React/TypeScript/Vite, Figma design and local Docker Compose. Python dependencies are managed by uv; Ruff handles linting and formatting. No Nginx or production infrastructure.

Default subject: stylized northern lights over a snowy Finnish landscape with a moon, mountains, pine trees and a partially frozen lake.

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

Planning checks: run `python3 scripts/check_docs.py`. From Phase 02, the backend uses `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest` from `backend/`. The generated, committed `backend/requirements.txt` preserves the course's exact pins for pip-compatible submission. The standalone diagnostic instructions and live observations are documented below; the Phase 07 CLI is described below; final assignment evidence verification, web UI and Docker instructions remain pending. Lehmus access requires university network/VPN. Keep the key in local environment only.

## Current executable diagnostic
Use uv >=0.10.0,<1.0 (CI checks 0.10.0 and 0.13.13), copy `.env.example` to `.env` if it does not exist, and fill all three blank entries (MODEL_ID, API_BASE and LEHMUS_API_KEY) locally using the course values in the [specification](docs/SPEC.md) and your own key. Preserve existing .env values when updating. Both provider values are configurable; use the required course values for assignment runs. Connect to university network/VPN. From `backend/`, run `uv sync --locked` followed by `uv run --locked python -m app.probe`. See [foundation instructions](docs/FOUNDATION.md). This is a text-only diagnostic, not the painting application.

## Canvas engine
The independent 200x200 RGB canvas supports fourteen generic drawing primitives plus atomic batch, with opacity, optional anti-aliasing, outlines, rotation, curves, brush effects and textures, validated arguments, immutable PNG snapshots and structured tool results. See [canvas documentation](docs/CANVAS.md). It can be exercised offline; no model is called by canvas tests.

## Multimodal diagnostic
From backend/ with local .env configured and university network/VPN connected, run `uv run --locked python -m app.vision_probe`. It sends a real randomized 200x200 PNG through ADK and checks the visual answer. See [vision documentation](docs/VISION.md). Offline CI verifies the adapter path with a mocked client; the owner reported successful local text and vision probes on 2026-12-05. See the [validation record](docs/VISION.md#validation-record).

## Standalone Painter demo
From backend/ with root .env configured and university network/VPN connected:

    uv run --locked python -m app.painter_demo --subject "A red circle on a blue background"

The native ADK agent receives the actual canvas image and chooses drawing tool calls. The demo creates a unique local journal at start, streams progress and checkpoints conversation.jsonl, summary.json and partial.png. Successful visible changes and a final summary publish painting.png; interrupted/failed runs retain partial.png and the reason with a nonzero exit. See [Painter documentation](docs/PAINTER.md) for limits, advanced options and verification. Live primitive execution, autonomous completion and complex scalar batch execution are verified from owner-provided evidence. The final hard checkpoint and the new endpoint recovery are documented; a fresh hard run is optional follow-up evidence, not proof already obtained; standalone Critic is implemented; the native workflow is described below.

At the ADK adapter boundary, batch drawing advertises one JSON-text operations parameter, accepting legacy arrays, flattened or canonical nested operations and unambiguous numeric strings; all drawing tools retain the exact coordinate-200 recovery. Modestly overflowing unoutlined, unrotated convex polygon fills can also be geometrically clipped at the agent boundary, with a 32-pixel allowance. Modestly overflowing terminal polyline segments are clipped to boundary intersections within the same allowance, provided at least one vertex is inside and all interior vertices are inside. Other out-of-range arguments remain rejected. Canvas validation remains strict. Logs report corrections and separate batch statistics. Repeated batch failures automatically disable batch for the run, retaining the fourteen primitives. Use `--no-batch` for a primitive-only diagnostic. The terminal prints specific tool error messages and the journal records fallback.

Run the [three-level Painter benchmark](docs/PAINTER_BENCHMARK.md) from backend/ with the configured model and university network/VPN. The optional `--snapshots` flag retains observed revision PNGs and their hashes. The summary records available token usage, tool and model latency, unchanged tools, repeated primitive operations, primitive counts, original/sent history-text sizes, context compaction counts and the effective prompt hash. Completed status verifies execution, not independent artistic quality.

## Standalone Critic demo

Evaluate a previously generated 200x200 RGB PNG without changing it. From backend/ with the same configured model and university network/VPN:

    uv run --locked python -m app.critic_demo --image ../data/painter-demos/RUN_ID/painting.png --subject "A red circle on a blue background"

Use the actual subject of the supplied image. The Critic submits one validated structured assessment and makes its own CONTINUE or STOP decision. The diagnostic saves reviewed.png, review.json on success, summary.json and conversation.jsonl. STOP invokes native ADK escalation only after storing the review; there is no production loop in this diagnostic. See [Critic documentation](docs/CRITIC.md) for testing and limits. Owner-reported live Critic reviews correctly accepted the simple completed image and rejected the blank and complex incomplete images. The tuned version passed all four owner-reported follow-up reviews, including a simulated round 2 with resolved feedback; see [Critic validation](docs/CRITIC.md). Phase 06 was squash-merged in PR #7.

## Autonomous painting CLI

From backend/ with root .env configured and university network/VPN:

    uv sync --locked
    uv run --locked python -m app.main --subject "A red circle on a blue background" --max-llm-calls 60 --timeout 600

A single native ADK LoopAgent orders Painter and Critic, with a maximum of 30 rounds and validated Critic-only early approval. Each turn uses actual image input. The output directory contains numbered round PNGs, full validated reviews, visible conversation, event records and summary. The CLI reports failure or interruption distinctly and keeps partial evidence. See [workflow documentation](docs/WORKFLOW.md) for all options and live validation procedure. Initial actual multi-agent artwork and feedback-transfer observations are recorded in [workflow live evidence](docs/WORKFLOW.md#initial-live-evidence-2026-12-05). New per-turn model/time/tool/primitive limits, native handoff, watchdog, stagnation protection and refinement pixel-change cap are configurable; repeat the live experiments on the final revision for final delivery evidence.

### Observed real-model results

The owner reported completed easy and two-round medium/hard runs. In one completed medium run, 22 prepared model requests and 69 committed drawing primitives produced two reviewed images without tool or review errors. Critic scores increased from 5 to 9, but the final image still had weak silhouettes and unnatural reflections. In the initial complex experiments, timeouts, repeated operations and malformed review arguments exposed reliability problems; subsequent guard and recovery changes reduced wasted work. These are actual observations, not a guarantee of artistic improvement. See [workflow evidence](docs/WORKFLOW.md#engineering-closure-checks) for run IDs and evidence limitations.

### Offline evidence verification

From backend/, verify a completed original run directory without invoking the model or requiring credentials:

    uv run --locked python -m app.verify_run ../data/runs/RUN_ID

The verifier checks original PNG bytes and hashes, numbered reviews and their schema, turn/request ordering, terminal status, and transcript consistency. This is also checked before the engine reports completion. It does not certify the artistic score or external provider authenticity. Retain the original PNGs, not chat-transcoded previews. See [workflow evidence](docs/WORKFLOW.md#engineering-closure-checks) for the actual experimental observations and remaining limitations.
