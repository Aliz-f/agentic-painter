# Phase 06 — Independent Critic agent

Scope: FR-01, FR-04 (Critic), FR-05 feedback contract, FR-07 Critic-only stop mechanism; T02 and T04 isolated parts, T12 manual diagnostic. Both agents use the same configured course model through native ADK/LiteLlm. No new dependencies, drawing tools or manual agent loop. Phase 07 implements the real ordered two-agent loop and 30-round cap.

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

The original scalar review_json transport worked in standalone testing but repeatedly failed in a Phase 07 medium run. The current provider-facing submit_review declaration uses seven simple top-level typed fields (six required, score optional). No nested JSON-string encoding is required. The pre-validation adapter still accepts the legacy review_json object or valid JSON object text (including a complete JSON code fence), and rejects malformed JSON, unknown fields, wrong types and wrong-round submissions before native ADK coercion. No inferred decision or approval. A valid review includes:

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
    T-->>C: Error; retry possible
  end
```

Use a Critic-only review tool that calls the pinned native ADK exit_loop function after saving validated state. This avoids separate unguarded exit calls or losing final feedback when native exit_loop skips summarization. Both valid outcomes finish the Critic turn; only STOP sets native escalation. The after-agent guard rejects a completed turn with no valid review. A supplier is run-local and not shared across concurrent invocations. Phase 07 connects the same state to Painter and enforces ordered rounds, cap and failure handling. The test-only Critic loop harness demonstrates native escalation; it is not the final two-agent workflow.

## Local diagnostic

From backend/, with root .env configured as before and campus network/VPN, run:

    uv sync --locked
    uv run --locked python -m app.critic_demo --image ../data/painter-demos/RUN_ID/painting.png --subject "A red circle on a blue background"

Replace RUN_ID and subject with the actual painting. The input must be an original 200x200 RGB single-frame PNG, not a chat-converted WebP or screenshot. Optional flags: --style, --round (1..30), --painter-summary, --prior-feedback, --max-llm-calls (1..10, default 4), --timeout (1..600, default 120), --output-dir. No drawing or mutation of the input file.

The unique data/critic-demos directory stores reviewed.png (exact bytes), review.json (validated review on success), summary.json (status, reason, image hash, round, elapsed time, prepared request count, escalation) and conversation.jsonl (visible model text and tool arguments/results). The configured secret is redacted in textual artifacts; no raw requests, hidden reasoning or embedded image bytes in the trace. Failed/interrupted runs retain available logs and do not claim a valid completed review. This is diagnostic file storage, not transactional persistence.

## Verification

Run the standard uv locked sync, Ruff and pytest checks. The native ADK/LiteLlm tests mock only external completion. Check both decisions, schema, malformed/wrong-round feedback, exact image transport, persisted review, retry without escalation, plain-text STOP rejection and round reset with a test-only native LoopAgent. No real model requests in CI.

For local live validation, review a previously completed simple red circle on blue, an incomplete painting of the same subject (use an observed intermediate PNG that lacks the circle, not a fabricated assignment result), and a complex completed painting with its original subject and style. Expect a satisfactory simple image may earn STOP, and a missing essential object should earn CONTINUE with concrete feedback. Do not force decisions in prompts. Record actual outputs, latency, decision, image hash and qualitative observations. The complex image may legitimately earn either decision. A schema-valid response is not evidence that the evaluation is correct; inspect the actual image. All eight owner-reported live review outputs, including four tuned-version tests, are recorded below.

Phase 07 remains responsible for complete native Painter–Critic ordered refinement, saved round identity, final termination reason, cap and real two-agent evidence.

## Live validation and final tuning (2026-12-05)

The owner reported four standalone diagnostic completions using the course model before the final prompt refinement. Each ended with PASS: validated review. No raw image or diagnostic files were supplied in this turn, so hashes and decisions below are transcribed from the owner-provided terminal output; durations, raw events and independent file hash verification are unavailable.

| Input | Run ID | Decision | Score | Observed behavior |
|---|---|---|---:|---|
| Completed red circle on blue | 063669638ee9487aafb1a45c3a0ab11d | STOP | 10 | Correct subject, edges, contrast and centering |
| Same image at revision 1 | 417e8f607bc14569b73098cdc51939cb | STOP | 10 | Consistent approval; not a distinct incomplete image |
| Completed Painter turn, Japanese garden | 8eff0995702d4ffba9f5803672a018b1 | CONTINUE | 3 | Identified bridge, reflections, bamboo and foliage weaknesses; proposed targeted changes |
| Initial white canvas at revision 0 | 6a52333c67b544b5a9b3630c3646b837 | CONTINUE | 0 | Correctly identified missing red circle and blue background |

The first two share the exact reported SHA-256 c27b31283a406bc53d24cc7efe48e6abd156756c7278f8fc08b382a5bce08591 because revision 1 was an atomic completed batch. Garden hash: 4d96b30b1ebcafdee6dfd1c0cbae99acb14c774acc37f0d44e29061c8a58760a. Blank hash: c3f5efc687fc0ed6be5a5d7f1ca295654459bdfc88f89bcbfb27164edff3e0c8. Four assessments of three distinct images demonstrate both valid native decisions and visual subject sensitivity, not broad statistical reliability or actual multi-round improvement.

### Score calibration

| Score | Interpretation |
|---|---|
| 0..2 | Blank or most essential elements missing |
| 3..4 | Recognizable sketch with substantial weaknesses |
| 5..6 | Adequate major elements; important refinements needed |
| 7..8 | Good and coherent; largely meets task |
| 9..10 | Excellent and complete for requested complexity |

Scores remain optional, subjective and independent of termination. Do not inflate scores or enforce monotonic improvement. The prompt prioritizes missing essentials, legibility and then details; it favors explicit spatial/action guidance and preservation of good regions. Keep the existing JSON fields and native stop semantics. Enforce at most five issues and five suggestions, at most eight strengths, and no duplicate entries; one issue and one suggestion suffice for CONTINUE. Do not force three improvements on simple artwork. Native model-call exhaustion is recorded as interrupted / model_call_limit, not an accepted review. Initial CI reported Ruff formatting failures in five files; the final branch corrects them and adds validation/priority/context and model-limit regression tests.

```mermaid
flowchart TD
  A[Current image and prior feedback] --> B[Check actual subject coverage]
  B --> C[Recognize resolved issues and strengths]
  C --> D[Rank remaining issues and feasible repairs]
  D --> E[Calibrate optional score independently]
  E --> F[Validated ordered review]
  F --> G{Visual decision}
  G -->|CONTINUE| H[Targeted feedback for next round]
  G -->|STOP| I[Store final review then native exit]
```

The follow-up protocol repeated the completed red circle, revision zero blank and garden with the updated prompt, then tested the completed circle at round 2 with prior feedback describing the missing circle and blue background. The standalone prompt must not be forced to choose a decision. Phase 07 will validate actual multi-round improvement and feedback consumption. No new dependencies or external model calls in CI.

## Tuned-version live validation

The owner supplied all four follow-up terminal outputs after the prompt and validation changes. Each returned PASS: validated review.

| Input | Run ID | Round | Decision | Score | Observations |
|---|---|---:|---|---:|---|
| Completed red circle | 8dd83f85eb114acda552802151bed07f | 1 | STOP | 10 | Four strengths; no unnecessary issues or suggestions |
| Initial white canvas | 39fc023ad7f74ab29e7ee716fc95bbdc | 1 | CONTINUE | 0 | Identified blank canvas and both missing elements; two ordered repairs |
| Japanese garden | 935356f51877425f99de745fe3801719 | 1 | CONTINUE | 3 | Five issues and five suggestions, bridge first, then fish and bamboo, lighting and details |
| Completed circle with earlier blank-canvas feedback | 886d625ce23b41aea7ed651927b6968a | 2 | STOP | 10 | Recognized requested elements are present; no repeated resolved issues |

The reported SHA-256 values match the three previously evaluated images. No raw image files or full diagnostic logs were supplied for these four runs; file hashes and terminal outcomes are owner-reported, not independently recomputed. The garden review is more focused on recognizable objects and complies with the five-item bound. Preservation guidance is still mostly implicit in strengths, and some suggestions are broad (e.g. atmospheric gradients); Phase 07 must establish whether the Painter can implement such feedback without damaging successful regions. The round-2 review used an existing image plus manually supplied earlier feedback, not an actual multi-agent refinement round. Across both rounds of standalone tests there were eight successful reviews of three distinct images. This is a useful smoke test, not statistical validation of judgment accuracy.

[Final tuned-code CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47566737386) passed all jobs; 284 tests passed in the preceding [code CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47566642713) on both uv versions. Known LoopAgent deprecation warning remains under the assignment-pinned ADK. The isolated Phase 06 exit criterion is met by the owner-reported live reviews and automated tests. The final closure review is recorded below. Do not claim the actual two-agent loop or iterative artistic improvement is validated.

## Closure review

Owner authorized review, consistency fixes and squash merge on 2026-12-05. The [evidence-only CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47567161143) passed. The closure review found that reserializing an already accepted review with ASCII escaping could exceed the 16000-character transport bound and cause the diagnostic to reject valid Unicode feedback after the tool had stored it. Separate decoding/transport validation from the shared decoded-field validator; the demo revalidates stored fields directly. Duplicate JSON keys now report the specific validation error. Regression tests exercise both changes through the parser and the native ADK diagnostic. The model-limit regression catches the specific expected exception types. No changes to the prompt, score policy, model, tools, image contract or dependencies. Current-head CI is required before merge. The owner-reported tuned live results predate these narrow validation/diagnostic changes; no new live run was performed.

Input bounds: subject 2000, style 1000, Painter summary and prior-feedback text 4000 characters each. In Phase 07, retain the full validated review in round artifacts/session state, and explicitly format a bounded prior-feedback context rather than assuming an arbitrarily serialized review fits the context field. Actual feedback application, saved numbered rounds and the 30-round cap remain Phase 07 acceptance gates. Verify GitHub merge status before branching from main.

## Phase 07 isolated review context

The request-only Critic callback now rebuilds context from its immutable current input plus the latest validation error when retrying, instead of replaying past drawing calls or malformed review payloads. The full native session and visible logs are unchanged; each review still uses the exact current PNG and prior bounded feedback. Missing fields are identified precisely; unexpected fields and invalid types remain rejected. See [workflow follow-up](WORKFLOW.md#follow-up-reliability-isolated-visual-review-context).


The follow-up review context explicitly lists required fields and current round on every request. STOP still requires all three array fields (empty where appropriate), and missing fields are never inferred. The owner medium run eventually approved after two generic field-contract errors in an earlier revision; the actual malformed arguments were not supplied. See [completed terminal evidence](WORKFLOW.md#completed-medium-and-hard-live-retest-owner-terminal-evidence).
