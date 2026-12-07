# Requirements and acceptance criteria

Status: v1.0 baseline, effective on Phase 01 merge. P0 mandatory course requirements; P1 agreed local app extensions; P2 optional. IDs are stable for traceability.

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-01 | P0 | Two distinct ADK LlmAgents, same required model | Agent config and real run |
| FR-02 | P0 | 200x200 RGB canvas retained across rounds | PNG dimensions and canvas continuity tests |
| FR-03 | P0 | Painter has at least three distinct generic drawing tools available and chooses tool calls autonomously | Tool registry and execution trace |
| FR-04 | P0 | Both agents receive rendered PNG as image input | Model request inspection with MIME type and image hash; live vision probe |
| FR-05 | P0 | Painter receives latest Critic feedback and refines | Transcript and round comparisons |
| FR-06 | P0 | ADK LoopAgent executes Painter then Critic | Workflow config and deterministic test |
| FR-07 | P0 | Critic stops early via ADK mechanism or 30-round cap | Stop and cap tests |
| FR-08 | P0 | Exactly one saved numbered image per successful Painter turn | Ordered PNG files; no overwrite |
| FR-09 | P0 | Save full visible conversation, tool calls and results | Readable log and event records |
| FR-10 | P0 | Executable CLI and committed requirements.txt with pinned ADK/LiteLLM | Clean setup and real execution |
| FR-11 | P0 | README includes run steps, subject, pattern/tools and actual observations | Submission review |
| FR-12 | P1 | Start new runs, view status/history/rounds via REST | API tests |
| FR-13 | P1 | SSE streams ordered events and reconnects | Replay tests |
| FR-14 | P1 | Local dashboard with prompt, canvas, feedback, timeline and tool inspector | UI tests |
| FR-15 | P1 | Export all round PNGs and conversation | ZIP contents test |
| FR-16 | P1 | Figma design translated to frontend components | Design reference and UI review |
| FR-17 | P1 | One Docker Compose command launches app locally | Local smoke test |
| FR-18 | P2 | Score chart, comparison and optional GIF | UI/export tests |

| ID | Non-functional requirement | Acceptance evidence |
|---|---|---|
| NFR-01 | API key via environment only; no secrets in exports | Secret scan and redaction test |
| NFR-02 | One active run, separate session/canvas/output per run | Concurrent start returns conflict |
| NFR-03 | Local-only exposure (127.0.0.1); no Nginx | Compose inspection |
| NFR-04 | Persist images, logs and metadata across restarts | Restart test |
| NFR-05 | Failure/interruption explicitly recorded; no silent success | Failure test |
| NFR-06 | Clear module boundaries, shared CLI/web engine | Review and tests |
| NFR-07 | Deterministic CI without campus API or paid inference | CI logs |
| NFR-08 | Feature branches, reviewed PRs and passing checks | GitHub history |
| NFR-09 | Low Codex consumption through scoped changes and local checks | Development workflow |
| NFR-10 | Accessible UI with keyboard navigation and meaningful statuses | UI review |
| NFR-11 | Reproducible backend dependency management using uv and a committed lock; pip-compatible requirements export | Locked sync, export drift check, exact course pins |
| NFR-12 | Ruff lint and format compliance for Python | Ruff check and format check in CI |
| NFR-13 | Durable handoff state, roadmap, changelog and ADRs with diagrams | Phase PR and new-session recovery review |

```mermaid
flowchart LR
  A[Assignment P0] --> B[Core engine and CLI]
  B --> C[Real model evidence]
  D[Local application P1] --> E[REST and SSE]
  E --> F[Figma and React]
  F --> G[Compose and export]
  H[Engineering NFRs] --> I[PR and CI gates]
  C --> J[Submission]
  G --> J
  I --> J
```

No numerical quality score alone determines success. The Critic decides based on visual evidence. No manual approval or intervention between normal rounds.

## Owner-approved Phase 12.4.8 extension

- FR-19 (P1): Confirmed local user interruption of the matching API-owned active run; persisted `cancelled_by_user` reason and non-successful `interrupted` status, retained valid saved evidence, no normal manual approval or resume. Reject non-owned/terminal runs. Preserve the existing single-owner and local-origin restrictions.
- FR-20 (P1): Compact display-only subject labels with full subject disclosure, clearly labeled scores, bounded paginated activity/conversation/usage displays, and explicit recorded incomplete-run reasons.

## Phase 13.1 hardening traceability

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| NFR-14 | P1 | Configurable coordinated execution deadlines and bounded transport retries before dispatch | Slow first-attempt regression, four-attempt exhaustion/success, one-attempt reserve, real local HTTP adapter test |
| NFR-15 | P1 | Safe status-aware diagnostics, retry decisions, request and attempt timing | SDK exception, activity projection, restart and connectivity tests |
| NFR-16 | P1 | Verify newly instrumented completed transport evidence and preserve historical bundles | Corruption tests (marker, sequence, budget, timing, counters) and API counter comparison |
| NFR-17 | P1 | Test isolation and shared backend/frontend configuration contract | Isolated .env fixtures, example/Compose/native default consistency, custom Compose path/UID/GID, cross-layer CI |
| FR-21 | P1 | Valid scoreless review remains readable, with independent STOP/CONTINUE decision | Null-score decoder and local HTTP-provider regression |

These requirements extend the original assignment without changing its agents, drawing model, canvas, image bindings, termination or dependency pins.
