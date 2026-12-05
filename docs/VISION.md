# Phase 04 — Multimodal integration

FR-04, T02 (partial integration), T12 (manual vision probe). The implementation provides actual PNG input through Google ADK, without direct API calls or alternative agent frameworks. Phase 04 did not implement Painter, Critic or the native loop; [Phase 05](PAINTER.md) adds the standalone Painter binding; [Phase 06](CRITIC.md) adds the standalone Critic binding.

## Data flow

```mermaid
flowchart LR
  P[Painter current canvas] --> S[Run-specific PNG supplier]
  C[Critic frozen round PNG] --> S
  S --> V[Validate RGB PNG 200x200]
  V --> I[ADK inline_data Part]
  I --> R[before_model_callback]
  R --> L[LiteLlm adapter]
  L --> M[OpenAI image_url content block]
  M --> G[Lehmus Gemma model]
```

The shared canvas engine provides immutable PNG bytes. vision.py validates the signature, maximum size (200000 bytes), actual format, dimensions, RGB mode, single frame, integrity and successful decode. It does not re-encode or resize; the exact bytes enter google.genai.types.Part.from_bytes(data=png, mime_type="image/png"). SHA-256 identifies the encoded snapshot for future round storage and diagnostics.

make_canvas_callback takes a run-local supplier Callable returning PNG bytes. Painter binds canvas.png_bytes to see fresh pixels before every model request (including follow-up after tools). Critic binds a supplier returning the immutable round PNG saved by the future workflow; it must never read mutable canvas state in place of that snapshot. Separate callback instances isolate runs. This phase tests these binding contracts; actual agent wiring and durable snapshots are later.

## Image context and tool ordering

```mermaid
sequenceDiagram
  participant A as ADK LlmAgent
  participant B as before_model_callback
  participant C as Run PNG supplier
  participant L as LiteLlm
  A->>B: LlmRequest with existing history
  B->>C: Obtain current or frozen PNG
  C-->>B: Immutable bytes
  B->>B: Validate, replace only previous owned image message
  B-->>A: Updated request, return None
  A->>L: Real text and image parts
  L->>L: Serialize PNG as image_url data URI
```

The callback appends a separate user-role Content containing a reserved canvas-context label and one inline PNG Part. It removes only earlier messages matching that exact owned two-part structure, not subject text, feedback, unrelated attachments or tool results. The latest image follows existing tool responses, not mixed into their content. This avoids duplicate injected images on reused requests. Callback mutation is limited to the model request; it does not write image bytes into session state or user events. Other conversation history remains under ADK control in the reusable vision callback. The Phase 05 standalone diagnostic separately compacts only eligible older outbound tool exchanges while preserving the native session and full local journal. Do not log full binary data or model request bodies. Any malformed snapshot raises VisionError before request mutation, not a text-only fallback.

The actual pinned ADK source was inspected: [LiteLlm v2.14.1](https://github.com/google/adk-python/blob/v2.14.1/src/google/adk/models/lite_llm.py) and [LlmRequest v2.14.1](https://github.com/google/adk-python/blob/v2.14.1/src/google/adk/models/llm_request.py). The adapter serializes inline image bytes into an image_url data URI as a structured message block, not ordinary text. The private converter is referenced only in a pin-specific regression test. The application uses public ADK agent, callback and Runner APIs.

## Verification

Offline tests validate exact image bytes/MIME, invalid PNGs, unchanged request on failure, latest image replacement, unrelated history preservation, isolated suppliers, frozen Critic snapshot hash, ordered assistant tool call/tool response/image messages through the actual LiteLlm converter, and the actual ADK Runner-to-LiteLLM client boundary with a mocked completion. No provider or API key is used. Phase 05 adds the Painter binding and tests fresh post-tool images; Phase 06 binds an actual Critic LlmAgent to a frozen per-turn input and tests exact PNG bytes and review hash. The persisted round identity in the two-agent workflow remains Phase 07.

Run from backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest

## Live vision probe (local, opt-in)

Configure all three root .env placeholders with the course model, endpoint and key as in [SPEC.md](SPEC.md) and [FOUNDATION.md](FOUNDATION.md). Connect to campus or VPN. Run from backend/:

    uv run --locked python -m app.probe
    uv run --locked python -m app.vision_probe

The second command draws a random ordered pair of distinct colored rectangles using the canvas engine (12 possible combinations), supplies the actual PNG via the callback, and asks the configured model to identify the colors left to right. The answer is not included in the prompt. The model must answer both correctly; a pass is a limited visual smoke test, not proof of complex artistic understanding (a random correct guess has probability 1/12 if uniform). Repeat with independent random challenges for stronger evidence. The probe prints only fixed status and the PNG SHA-256 on success; no raw requests, provider exceptions or credentials. Exit 0 = success, 1 = incorrect answer/timeout/provider failure, 2 = missing config. A timeout is 120 seconds. Model calls may consume quota. No hardcoded artwork or drawing sequence is part of the future Painter.

Record sanitized pass/fail and configured course model locally; do not claim a live result from offline tests. Phase 04 local probe success is recorded below as owner-reported evidence. Phase 05 verified actual primitive and scalar batch tool execution in live runs. Phase 07 must establish real two-agent image/feedback and saved-round evidence.

## Validation record

Date: 2026-12-05. [PR #5](https://github.com/Aliz-f/agentic-painter/pull/5).

| Check | Result | Evidence |
|---|---|---|
| Hosted CI, uv 0.10.0 and 0.13.13 | Passed | [Run 47549048418](https://github.com/Aliz-f/agentic-painter/actions/runs/47549048418), 128 tests, Ruff, dependency checks and documentation |
| Local pytest | Passed | Owner supplied summary: 128 passed, 3 warnings in 4.27 s |
| Local text probe | Successful (owner-reported) | Owner stated all requested commands ran successfully |
| Local randomized vision probe | Successful (owner-reported) | Same owner report; exact stdout, number of attempts, model configuration and image SHA-256 not independently inspected |

The three pytest warnings come from Pydantic schema handling of third-party TypedDict ReadOnly qualifiers. Keep course pins unchanged and do not globally suppress warnings. Hosted CI does not contact Lehmus. This record supports finishing Phase 04 based on the owner's report; this Phase 04 record alone does not prove real tool calling or completed painting; the separate Phase 05 evidence does. Both agents' image input in the actual loop remains a later acceptance gate.
