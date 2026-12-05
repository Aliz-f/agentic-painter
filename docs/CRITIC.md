# Phase 06 — Independent Critic agent

Scope: FR-01, FR-04 (Critic), FR-05 feedback contract, FR-07 Critic-only stop mechanism; T02 and T04 isolated parts, T12 manual diagnostic. Both agents use the same configured course model through native ADK/LiteLlm. No new dependencies, drawing tools or manual agent loop. Phase 07 implements the real ordered two-agent loop and 30-round cap.

## Architecture and input

```mermaid
flowchart TD
  S[Immutable CriticInput: subject, round and exact PNG] --> C[Critic LlmAgent]
  C --> T[submit_review scalar JSON]
  T --> V{Strict validation}
  V -->|Invalid| R[Recoverable error, no stop]
  R --> C
  V -->|Valid| K[Store critic_review with image SHA-256]
  K --> D{Decision}
  D -->|CONTINUE| E[Finish Critic turn only]
  D -->|STOP| X[Native ADK exit_loop]
```

build_critic(settings, input_supplier) creates a native LlmAgent, disables transfers and exposes only submit_review. Before each Critic turn it obtains a frozen CriticInput exactly once, clears stale review state, and reuses the same immutable 200x200 RGB PNG in every model request (including malformed-review retries). The existing vision adapter sends actual inline PNG bytes, not a path or textual surrogate. The round context contains subject, style, round_number, optional Painter summary and prior feedback. These are untrusted task data, not higher-priority instructions. The Critic independently inspects pixels and does not rely on Painter claims. Future workflow supplies the exact saved round PNG; this phase tests exact bytes but does not save numbered workflow rounds.

## Feedback schema

The model chooses a decision and submits it using one scalar JSON-text parameter review_json, avoiding the deep tool schemas that caused earlier Painter compatibility failures. A valid review includes:

| Field | Contract |
|---|---|
| round_number | Integer 1..30 matching current round |
| strengths | List of 0..8 nonblank strings |
| issues | List of 0..8 nonblank strings |
| suggestions | List of 0..8 nonblank strings |
| decision | Exact CONTINUE or STOP |
| rationale | Nonblank explanation, max 1500 characters |
| score | Optional finite 0..10 number or null |

Each list item is at most 500 characters. JSON text is bounded to 16000 characters; unknown fields, duplicates, malformed input, wrong round, invalid score and empty CONTINUE issues/suggestions are rejected. No automatic decision correction or numerical score threshold. STOP may contain minor issues or suggestions; the model judges whether the artwork is sufficiently complete. Semantic specificity and visual correctness still depend on the model. The adapter adds image_sha256 from actual input bytes; the model does not supply or guess it.

The external prompt evaluates subject/style, recognizable essential shapes, composition, colors, contrast, lighting, depth when relevant and details. It asks for region-specific feasible repairs and preservation of successful elements. No predetermined approval, minimum rounds, fixed score threshold or arbitrary perfectionism. A plain text STOP is never approval.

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
    T-->>C: Error; retry possible
  end
```

Use a Critic-only review tool that calls the pinned native ADK exit_loop function after saving validated state. This avoids separate unguarded exit calls or losing final feedback when native exit_loop skips summarization. Both valid outcomes finish the Critic turn; only STOP sets native escalation. The after-agent guard rejects a completed turn with no valid review. A supplier is run-local and not shared across concurrent invocations. Phase 07 must connect the same state to Painter and enforce ordered rounds, cap and failure handling. The test-only Critic loop harness demonstrates native escalation; it is not the final two-agent workflow.

## Local diagnostic

From backend/, with root .env configured as before and campus network/VPN, run:

    uv sync --locked
    uv run --locked python -m app.critic_demo --image ../data/painter-demos/RUN_ID/painting.png --subject "A red circle on a blue background"

Replace RUN_ID and subject with the actual painting. The input must be an original 200x200 RGB single-frame PNG, not a chat-converted WebP or screenshot. Optional flags: --style, --round (1..30), --painter-summary, --prior-feedback, --max-llm-calls (1..10, default 4), --timeout (1..600, default 120), --output-dir. No drawing or mutation of the input file.

The unique data/critic-demos directory stores reviewed.png (exact bytes), review.json (validated review on success), summary.json (status, reason, image hash, round, elapsed time, prepared request count, escalation) and conversation.jsonl (visible model text and tool arguments/results). The configured secret is redacted in textual artifacts; no raw requests, hidden reasoning or embedded image bytes in the trace. Failed/interrupted runs retain available logs and do not claim a valid completed review. This is diagnostic file storage, not transactional persistence.

## Verification

Run the standard uv locked sync, Ruff and pytest checks. The native ADK/LiteLlm tests mock only external completion. Check both decisions, schema, malformed/wrong-round feedback, exact image transport, persisted review, retry without escalation, plain-text STOP rejection and round reset with a test-only native LoopAgent. No real model requests in CI.

For local live validation, review a previously completed simple red circle on blue, an incomplete painting of the same subject (use an observed intermediate PNG that lacks the circle, not a fabricated assignment result), and a complex completed painting with its original subject and style. Expect a satisfactory simple image may earn STOP, and a missing essential object should earn CONTINUE with concrete feedback. Do not force decisions in prompts. Record actual outputs, latency, decision, image hash and qualitative observations. The complex image may legitimately earn either decision. A schema-valid response is not evidence that the evaluation is correct; inspect the actual image. No provider execution has been performed for this phase yet.

Phase 07 remains responsible for complete native Painter–Critic ordered refinement, saved round identity, final termination reason, cap and real two-agent evidence.
