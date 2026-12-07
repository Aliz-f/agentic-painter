# Independent Critic agent

The Critic evaluates immutable actual image bytes and provides structured feedback. It uses the same configured multimodal model as the Painter and has no drawing tools.

## Architecture and input

```mermaid
flowchart TD
  S[Immutable CriticInput: subject, round and exact PNG] --> C[Critic LlmAgent]
  C --> T[submit_review typed fields]
  T --> V{Strict validation}
  V -->|Invalid| R[Recoverable error, no stop]
  R --> C
  V -->|Valid| K[Store critic_review with image SHA-256]
  K --> D{Decision}
  D -->|CONTINUE| E[Finish Critic turn only]
  D -->|STOP| X[Native ADK exit_loop]
```

build_critic(settings, input_supplier) creates a native LlmAgent, disables transfers and exposes only submit_review. Before each Critic turn it obtains a frozen CriticInput exactly once, clears stale review state, and reuses the same immutable 200x200 RGB PNG in every model request (including malformed-review retries). The existing vision adapter sends actual inline PNG bytes, not a path or textual surrogate. The round context contains subject, style, round_number, optional Painter summary and prior feedback. These are untrusted task data, not higher-priority instructions. The Critic independently inspects pixels and does not rely on Painter claims. The standalone diagnostic does not save numbered workflow rounds. Production workflow supplies exactly one image: the saved current PNG. An optional prior image remains supported by the standalone contract for diagnostics, but is disabled in production after live previous/current confusion.

## Feedback schema

A legacy scalar review_json input remains supported for compatibility; the primary typed interface avoids double-encoded JSON problems. The current provider-facing submit_review declaration uses seven simple top-level typed fields (six required, score optional). No nested JSON-string encoding is required. The pre-validation adapter still accepts the legacy review_json object or valid JSON object text (including a complete JSON code fence), and rejects malformed JSON, unknown fields, wrong types and wrong-round submissions before native ADK coercion. No inferred decision or approval. A valid review includes:

| Field | Contract |
|---|---|
| round_number | Integer 1..30 matching current round |
| strengths | List of 0..8 nonblank strings |
| issues | List of 0..5 nonblank strings, most important first |
| suggestions | List of 0..5 nonblank strings, most important first |
| decision | Exact CONTINUE or STOP |
| rationale | Nonblank explanation, max 1500 characters |
| score | Optional finite 0..10 number or null |

Each list item is at most 500 characters. Incoming JSON text is bounded to 16000 characters; decoded and persisted fields use the same semantic validator without reapplying the transport length to reserialized JSON; unknown fields, duplicate JSON keys, duplicate list entries (case/whitespace normalized for comparison), malformed input, wrong round, invalid score and empty CONTINUE issues/suggestions are rejected. The adapter preserves model-provided list order, not a programmatically inferred ranking. No automatic decision correction or numerical score threshold. STOP may contain minor issues or suggestions; the model judges whether the artwork is sufficiently complete. Semantic specificity and visual correctness still depend on the model. The adapter adds image_sha256 from actual input bytes; the model does not supply or guess it.

The external prompt evaluates subject/style, recognizable essential shapes, composition, colors, contrast, lighting, depth when relevant and details. It asks for region-specific feasible repairs in priority order, explicit preservation of successful elements, and one or two highest-impact targeted improvements, up to five when justified by complexity. When prior feedback is supplied, assess each earlier issue against current pixels; do not repeat resolved issues, but explain still-material unresolved problems. Match expectations to the 200x200 canvas and available drawing primitives. These are semantic instructions, not automatically verified visual claims. No predetermined approval, minimum rounds, fixed score threshold or arbitrary perfectionism. A plain text STOP is never approval.

## Native termination and state

```mermaid
sequenceDiagram
  participant A as ADK
  participant C as Critic
  participant T as submit_review
  participant S as Session state
  A->>C: Exact PNG and task context
  C->>T: JSON assessment
  T->>T: Validate current round and fields
  alt Valid CONTINUE
    T->>S: Store critic_review
    T-->>A: skip_summarization, no escalation
  else Valid STOP
    T->>S: Store critic_review
    T-->>A: ADK exit_loop escalation
  else Invalid assessment
    T-->>C: Error - retry possible
  end
```

Use a Critic-only review tool that calls the pinned native ADK exit_loop function after saving validated state. This avoids separate unguarded exit calls or losing final feedback when native exit_loop skips summarization. Both valid outcomes finish the Critic turn; only STOP sets native escalation. The after-agent guard rejects a completed turn with no valid review. A supplier is run-local and not shared across concurrent invocations. The production workflow connects the same state to Painter and enforces ordered rounds, cap and failure handling. The test-only Critic loop harness demonstrates native escalation; it is not the complete two-agent workflow.

## Local diagnostic

From backend/, with root .env configured as before and campus network/VPN, run:

    uv sync --locked
    uv run --locked python -m app.critic_demo --image ../data/painter-demos/RUN_ID/painting.png --subject "A red circle on a blue background"

Replace RUN_ID and subject with the actual painting. The input must be an original 200x200 RGB single-frame PNG, not a chat-converted WebP or screenshot. Optional flags: --style, --round (1..30), --painter-summary, --prior-feedback, --max-llm-calls (1..10, default 4), --timeout (1..600, default 120), --output-dir. No drawing or mutation of the input file.

The unique data/critic-demos directory stores reviewed.png (exact bytes), review.json (validated review on success), summary.json (status, reason, image hash, round, elapsed time, prepared request count, escalation) and conversation.jsonl (visible model text and tool arguments/results). The configured secret is redacted in textual artifacts; no raw requests, hidden reasoning or embedded image bytes in the trace. Failed/interrupted runs retain available logs and do not claim a valid completed review. This is diagnostic file storage, not transactional persistence.

## Visual review behavior

The production workflow sends exactly one current saved PNG, plus textual prior feedback. This avoids previous/current image confusion while preserving information about requested repairs. The standalone diagnostic may accept a round number and prior feedback; its result does not mutate the source image.

The optional numerical score is subjective: low scores indicate substantial missing or unclear content, intermediate scores indicate partial completion, and high scores indicate a largely recognizable subject. A score does not force STOP. The decision must follow the actual visual assessment and the required feedback fields. No minimum round count or score threshold is imposed. Missing scores remain null, not zero.

## Testing

```bash
uv run --locked pytest tests/test_critic.py tests/test_critic_demo.py tests/test_workflow.py
```

Tests exercise the actual native LlmAgent, frozen PNG binding, validated structured fields, wrong-round and malformed-review rejection, scoreless reviews, STOP escalation and feedback transfer. The [robot example](../examples/robot-portrait/README.md) contains genuine round-bound review files.
