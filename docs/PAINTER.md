# Phase 05 — Painter agent

FR-01/03/04 (Painter portion), FR-05 input preparation, T02/T03 (single-agent subset) and manual T12 tool/vision diagnostic. No Critic, multi-agent orchestration, final persistence layer or UI yet.

## Component and execution design

```mermaid
flowchart TD
  U[Subject, optional style and feedback] --> R[Single ADK Runner invocation]
  R --> P[Painter LlmAgent]
  M[Shared model factory] --> P
  I[Painter instruction file] --> P
  P -->|Function calls| T[ADK FunctionTool registry]
  T --> C[Run-local CanvasTools and Canvas]
  C -->|Exact PNG bytes| V[Phase 04 vision callback]
  V --> P
  P -->|Visible final summary| R
  R --> O[Validate actual changes and publish demo bundle]
```

build_painter(settings, canvas) returns a fresh LlmAgent with the existing configured LiteLlm model, fourteen typed primitive FunctionTools and a scalar JSON batch adapter, the current-image callback and instruction loaded from backend/prompts/painter.txt. No drawing or provider call occurs during construction. Agent transfers to parent/peers are disabled; the only callable tools are drawing functions. output_key=painter_summary is available for later session-state orchestration. Future workflow reuses this factory and the same canvas across rounds; it must not repeatedly invoke the standalone demo.

PainterRequest validates nonblank subject (max 2000 characters), optional style (max 1000), optional feedback (max 4000), and serializes those strings as a user message. The instruction tells Painter to treat task fields as artwork guidance, inspect the canvas, layer the composition, use valid generic tools, avoid unnecessary work, preserve useful existing art, and return a brief truthful visible summary. No subject-specific drawing routine or precomputed painting. The demo starts on a blank canvas; its optional feedback is guidance only, not a real Critic evaluation or resumed run. The native workflow supplies latest real feedback via session state.

## Tool schema and execution

```mermaid
sequenceDiagram
  participant R as ADK Runner
  participant P as Painter model
  participant T as FunctionTool
  participant C as Canvas
  R->>P: Subject and current PNG
  P-->>R: Drawing tool call
  R->>T: Execute validated arguments
  T->>C: Apply primitive or atomic batch
  C-->>T: Status and revision
  T-->>R: Tool result
  R->>P: Result and fresh PNG
  P-->>R: More calls or final summary
```

The existing CanvasTools contract is documented in [CANVAS.md](CANVAS.md). All fourteen standalone primitives keep their signatures. The ADK-facing draw_batch wrapper now declares a single required string parameter, operations, containing a JSON array of 1..20 objects with tool and arguments fields. The pre-validation adapter accepts that text or a legacy array, decodes strictly bounded JSON, normalizes to ordinary operation dictionaries and serializes the validated structure to a scalar string for native ADK invocation. The drawing function decodes that string before calling the existing atomic engine. No nested Pydantic argument model is needed. The engine is still the source of truth for allowlisting, bounds, 1..20 operations and atomic rollback. The provider-facing DrawingFunctionTool subclass normalizes arguments before native ADK validation/execution, without changing individual primitive signatures. The batch adapter accepts canonical nested objects and flattened objects with tool plus primitive fields; mixed forms, extra fields, unknown primitives and missing arguments are rejected. The adapter normalizes only argument values whose declared primitive type permits conversion: integer strings (including nested points), finite decimal strings, integral floats for integers, and explicit true/false strings. Colors and other text remain strings; exact redundant quotes around an otherwise valid hex color are removed and logged. It rejects ambiguous, nonfinite, fractional integer and unknown arguments; it never rounds fractional coordinates or broadly clips. As a narrowly scoped provider compatibility exception, exactly 200 is mapped to 199 in x/y, bounding-box coordinates and points only, for both standalone and batch calls. Other scalar coordinates outside 0..199 are rejected during adapter normalization with the exact field and supplied value. This does not change widths, radii, seeds or other numeric parameters. The edge recovery additionally supports bounded geometric clipping for unrotated, unoutlined convex polygon fills and eligible terminal polyline segments within 32 pixels of the image boundary (see below). The internal canvas engine continues to reject all out-of-range coordinates including 200. The advertised string schema intentionally avoids deep provider/ADK object conversion. The operation shape is described in the tool documentation and a complete escaped JSON example in the Painter prompt. The decoder rejects duplicate keys, nonfinite constants, empty/oversized arrays, text above 100000 UTF-8 bytes and malformed JSON generally. Its staged repairs recognize missing opening quotes only at allowlisted object-field boundaries outside strings, then strictly reparse. If still invalid, a structural outer-array walker can restore one missing outer closing brace per complete canonical tool/arguments object; the entire result must strictly reparse and validate. Legacy arrays and single JSON-encoded operation/arguments objects are supported as compatibility inputs. Missing tool names, array delimiters and arbitrary structure are never guessed. Use only one ordered batch (or sequential calls) for overlapping operations; ADK can schedule multiple independent calls concurrently. Batch remains enabled by default to retain efficiency and allow the repaired path to be tested. The run-local guard disables batch permanently after two counted batch errors (a successful batch resets the count before activation; typed coordinate-range errors and workflow policy deferrals are excluded); future model requests omit its declaration and dispatch entry while preserving all fourteen primitives. A first failure leaves batch declared so a corrected call does not become an unavailable-tool dispatch error. Already-issued subsequent batch calls are rejected if the permanent guard is open. --no-batch exposes only individual primitives from the start if needed. This is a compatibility diagnostic, not proof that the provider supports batch execution. Do not remove the engine batch tool or claim live batch validation without evidence.

The standalone demo uses exactly one native Runner.run_async invocation. Its event loop observes ADK events, never manually dispatches tools or selects the next model/agent. Explicit RunConfig max_llm_calls defaults to 30 (1..80), demo-scoped before_tool_callback max_tool_calls defaults to 100 (1..300, counts attempts; one batch is one call), and asyncio timeout defaults to 300 seconds (1..900). Native ADK limits and the timeout abort incomplete execution; the pinned ADK also emits limit exceptions as error events, which the demo maps to a safe limit failure instead of treating them as successful output; they are not the future workflow's 30-round cap. These budgets are demo-level safeguards, not cost guarantees. Use modest subjects to start and do not set a conflicting ADK_MAX_LLM_CALLS environment override. The Phase 07 multi-round budget policy is separate; see [WORKFLOW.md](WORKFLOW.md). A failed/incomplete invocation or no visible pixel change is not a successful demo.

## Local demonstration and outputs

From backend/ after configuring root .env as in [FOUNDATION.md](FOUNDATION.md) and connecting to university network/VPN:

    uv sync --locked
    uv run --locked python -m app.painter_demo --subject "Northern lights over a snowy Finnish landscape" --style "Layered stylized illustration" --max-llm-calls 60 --timeout 600

Try a simpler subject for the initial live tool check, for example:

    uv run --locked python -m app.painter_demo --subject "A red circle on a blue background" --max-llm-calls 12 --timeout 120

The model chooses actual operations; these example prompts are not hardcoded in the application. --help lists the options. --output-dir overrides the output root; by default local data/painter-demos is ignored by Git. --no-batch explicitly disables the batch tool for diagnosis. Run once and inspect the output before retrying; calls may consume quota.

```mermaid
flowchart LR
  A[Start unique run journal] --> B[Append visible events and checkpoint partial PNG]
  B --> C{Successful completed turn?}
  C -->|Yes| D[Publish painting.png and completed status]
  C -->|No| E[Retain partial.png and failure reason]
```

    data/painter-demos/<unique-run-id>/
      painting.png
      conversation.jsonl
      summary.json

painting.png contains exact final 200x200 RGB bytes. conversation.jsonl records user task, visible agent text, tool names, IDs, arguments and results in event order (excluding hidden reasoning, raw model requests and image data). summary.json records run ID, UTC timestamp, configured model ID, PNG hash, revision, tool call counts, successful tool results and visible summary. The configured API key is redacted from JSON data. Do not put unrelated secrets in task text; this is targeted redaction, not a general secret scanner. Local diagnostic errors are summarized without raw provider exceptions. The CLI creates the unique directory and an initial running summary/partial.png before model execution, prints the path immediately, appends each visible event to conversation.jsonl, and checkpoints the PNG and summary after tool results and before model requests. Successful completion writes painting.png and removes partial.png. Interrupted or failed runs retain partial.png, the visible trace and explicit status/reason; exit remains nonzero. summary.json also includes configured limits, elapsed seconds, batch mode and model_requests_prepared (callback count, not a billed provider-call count; it can include a request blocked by ADK). Terminal reason distinguishes model_call_limit, tool_call_limit, timeout and cancellation. The demo gives the model the configured budgets in its instructions. Terminal progress prints sanitized tool error details, and the journal records batch_disabled and batch_available so automatic fallback is observable. Tool responses include argument_corrections and bounded correction_details when normalization occurs. summary.json includes failed_tools, batch_calls, batch_successes, batch_failures, batch_operations_committed and argument_corrections. Batch calls count outer requests; committed operations count inner primitives, not revisions. In-flight calls need not have results at a running checkpoint. Correction count counts transformation steps, including corrections attempted on rejected calls, not successful drawing actions. Existing defaults and hard bounds remain unchanged. A hard process kill or disk failure can leave the last checkpoint and running status; automatic recovery/resume and durable multi-agent per-round storage remain later phases.

## Verification

Run the standard uv locked sync, Ruff and pytest checks. The new tests use actual ADK LlmAgent, FunctionTool, Runner and pinned LiteLlm conversion, replacing only the external completion with a scripted response. They cover subject validation, tool registration, the scalar JSON batch schema (earlier nested schema tests were superseded) and execution, invalid batch rollback, exact before/after image bytes, tool context, successful output and no-change/incomplete failure, run isolation, limits, safe trace and unique bundle publishing. [Code CI passed 154 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47551912728) on both uv versions (26 new tests), including actual nested tool schema and execution, native limit-error events, tool budget and timeout. First CI exposed formatting and the ADK-specific error-event behavior; both corrected. Offline scripted tool calls are test fixtures, not real autonomous artwork. Verify the current PR head's final CI before merging.

Live acceptance: run the diagnostic locally with the configured course model and share sanitized CLI status, painting.png (if desired), summary.json and relevant tool-call count/trace (without secrets). Inspect the actual image, verify meaningful tool calls, including a real batch call if selected, and record observations. A passing offline test alone does not establish live schema acceptance, artistic quality or autonomy. If the provider accepts the declarations but chooses only primitives, live batch execution is still unverified. Phase 06 introduces Critic; Phase 07 must establish the actual two-agent native loop, per-round image identity and termination.

Owner's first complex live attempt hit an unspecified execution limit and the old demo discarded its logs. The journal change addresses this diagnostic gap without treating unfinished art as success. Retry with explicit limits only after inspecting the trace; increasing limits may consume additional quota and does not guarantee completion. The previous unsaved run cannot be reconstructed.

## Live batch failure and corrective design

The owner shared a running checkpoint on 2026-12-05: 19 returned tool calls, four successful operations, 14 rejected batches and one direct gradient with y2=200; revision 4 at 183.024 seconds. The partial image showed the sky, moon and lower gradient. This is live evidence of primitive execution, not of completed artwork or successful batch execution. Every failed batch contained quoted numeric fields (including nested coordinate arrays); some also used the invalid coordinate 200. Later calls corrected the boundary but retained numeric strings.

```mermaid
flowchart TD
  A[Model batch arguments] --> B[Allowlisted signature-based type normalization]
  B --> C[Strict canvas validation and atomic transaction]
  C -->|Success| D[Commit and reset failure streak]
  B -->|Invalid| E[Error result]
  C -->|Invalid| E
  E --> F{Two consecutive batch errors?}
  F -->|No| G[Report specific error and allow correction]
  F -->|Yes| H[Disable batch for this run]
  H --> I[Next request exposes 14 individual tools]
  G --> J[ADK next model request]
  D --> J
  I --> J
```

The revised prompt explicitly shows correct numeric JSON, warns that 199 is the final pixel, requests ordered small batches and directs the model to stop retrying batch after repeated failures. Offline regression fixtures recreate the observed string-number arguments, invalid boundaries, rollback and fallback. Live retry is required; the provider's future behavior and painting quality are not guaranteed. No dependency change, no extra model invocation or custom agent execution loop is introduced.

## Second live checkpoint and compatibility refinement

The next owner-provided running checkpoint showed revision 29, 35 tool calls, 29 successes, six errors, six prepared model requests, 130.575 seconds elapsed, and batch unavailable after fallback. The trace contained two flattened batch calls rejected for missing arguments objects; four standalone calls failed because a point contained 200. The partial image visibly contained moon, aurora, mountain shapes, simple trees and a pale foreground. This is not a completed run.

```mermaid
flowchart TD
  A[ADK drawing tool call] --> B{Batch?}
  B -->|Yes| C[Restore canonical arguments object]
  B -->|No| D[Bind primitive signature]
  C --> D
  D --> E[Normalize numeric and boolean types]
  E --> F[Repair only exact one-past-edge coordinates]
  F --> G[Native ADK validation and tool execution]
  G --> H[Strict engine and atomic batch]
  H --> I[Tool result and correction audit]
  I --> J[Next image and visible journal]
```

The new adapter replays the observed flattened gradient and ellipse payloads and direct polyline boundary error as deterministic tests. At that point the canonical nested schema was still advertised; accepting flattened objects was a recovery path. The current schema is the scalar JSON transport described above. The prompt adds a complete generic nested batch example, encourages filled masses, efficient repeated-detail primitives and avoidance of redundant calls. No subject-specific drawing tools or forced artistic composition are introduced. Batch remains enabled by default with the existing two-failure fallback. That change produced the completed live painting recorded below; subsequent scalar transport experiments verified live batch execution.

## Third live checkpoint: valid logged payloads, unexpected adapter rejection

The owner supplied a running checkpoint with 10 successful primitive calls out of 12 total calls, two failed batches, 26 argument corrections and 108.327 seconds elapsed. The live direct polygon correction 200 to 199 succeeded. Both recorded batch requests contain canonical nested operation objects, including the final polygons named in the error. This differs from earlier malformed flat payloads; the log alone does not explain the discrepancy at execution. The exact two recorded batches are preserved as non-secret test fixtures and replayed through the adapter and actual pinned ADK with mocked completion. Error messages distinguish non-object operations from missing tool fields and identify adapter validation versus native tool execution. No new permissive structural workaround is introduced without evidence. At this intermediate checkpoint, live batch execution and completed artwork were unverified; subsequent results are recorded below. A primitive-only demo remains available via --no-batch.

## Completed live run and scalar batch transport

On 2026-12-05 the owner supplied the final summary and visible trace for run 58732767999546e1aec245061730fb1b: completed / finished_turn, 264.77 seconds, 9 prepared model requests, 39 tool calls, 37 successes, 2 failed batches, 27 argument corrections, revision 37, batch disabled after fallback. The uploaded artwork shows aurora, moon, mountain silhouettes, trees, snow and reflections. This validates real autonomous Painter completion, not batch success or Critic quality. The supplied final image was WebP; the original PNG hash in the summary was not independently verified. No raw credentials are included here.

Both rejected batches in the saved trace are canonical nested operation arrays, and the precise fixtures already pass through the pinned ADK with a mocked provider. Therefore the historical runtime type causing rejection is not reproducible from the serialized trace; it is not established to be a particular ADK bug. The new scalar JSON schema removes the deeply nested argument conversion from the advertised provider-facing interface, while preserving old payload compatibility and the two-failure safety net.

```mermaid
flowchart LR
  A[Model: operations JSON string] --> B[Strict bounded JSON decode]
  X[Legacy operation array] --> B
  B --> C[Normalize allowlisted typed fields]
  C --> D[Native ADK scalar FunctionTool]
  D --> E[Decode and atomic CanvasTools batch]
  E --> F[Result, committed count and PNG]
```

A small local test is recommended before repeating the complex scene:

    uv run --locked python -m app.painter_demo --subject "A red circle on a blue background" --style "Use draw_batch with a JSON array string containing two ordered operations" --max-llm-calls 12 --timeout 120

Inspect summary.json: status completed, batch_successes >= 1, batch_operations_committed >= 2. A completed run using only individual tools does not validate batch. If the model does not use batch or the provider rejects the new format, share the trace with stage/type diagnostics. The real endpoint is not accessed in CI.

## Live batch validation and quality improvement

The owner subsequently supplied a completed red-circle diagnostic: one successful batch, two committed primitive operations, two prepared model requests, zero corrections, 14.92 seconds. Complex examples recorded six successful outer tool calls (five batches, 30 inner operations) in the northern-lights checkpoint, six successful calls (five batches, 24 inner operations) in the completed mountain sunset, and four successful calls (four batches, 39 inner operations) in the Japanese-garden checkpoint. All 16 returned tool results and 14 batches were successful. Together they committed 95 primitive operations (93 inside batches plus two individual calls). The northern-lights and garden summaries were running checkpoints, not final completed runs. This establishes live scalar transport compatibility for the tested requests, not universal provider correctness. The earlier completed landscape with fallback remains valid baseline evidence. [205-test scalar transport CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47557980095) passed.

The garden image exposed an artistic problem: a large late radial gradient used center opacity 0.4 but omitted end_opacity (defaults to 1.0), obscuring major objects. Keep the existing renderer's contract; clarify both opacity parameters in the tool description and Painter instruction. The prompt now encourages subject-aware composition planning, depth order, restrained lighting, readable silhouettes, intentional anti-aliasing, a visual self-review, targeted correction if budget permits, and honest omissions. It does not impose a specific subject or a separate model call. Technical completion still requires changed artwork, a successful tool and a visible summary; independent artistic approval belongs to the future Critic. The run-local async lock serializes native tool execution and its measurements; the pinned ADK two-call ordering is regression-tested. Use atomic batches for guaranteed dependent ordering; do not rely on arbitrary parallel scheduling. Duplicate operations are discouraged, not removed, because intentional repeated translucent strokes can be meaningful.

```mermaid
flowchart TD
  A[Enhanced instruction and task] --> P[Painter LlmAgent]
  P --> T[Serialized native tool calls]
  T --> C[Strict canvas]
  C --> V[Current PNG and transient budget context]
  V --> P
  T --> J[Visible trace and metrics]
  C --> J
  P --> R[Self-review and visible summary]
  R --> J
```

The standalone demo injects a replaced transient progress message before each request, with approximate remaining model/tool calls and time. Counters are observed/prepared counts, not billed requests; ADK limits remain authoritative. After-model callback measures completed response durations and aggregates token fields only when reported. Empty token maps mean unavailable, not zero consumption. History-text character count includes text and serialized tool arguments/results, excludes binary images and tool-schema sizes; it is not a token estimate. Preserve the full local session and journal. The later demo-only request compaction removes only old complete, matched pure tool exchanges when history text exceeds a soft 12000-character threshold, keeping at least three latest eligible exchanges, all non-tool content and the current PNG. Record original and sent history sizes. No hard context limit or token savings guarantee. Tool duration includes adapter/validation and PNG comparison, not queue wait; unchanged_tools counts successful outer calls whose before/after PNG is identical, not individual operations inside a batch. Primitive count counts committed inner operations plus successful standalone calls. Prompt SHA-256 covers the effective static instruction including demo budget, not the user task or transient context. The journal and legacy save_result helper now share persistence logic. Invalid Unicode batch text is rejected safely. The optional --snapshots flag saves distinct observed revision PNGs at journal checkpoints, with file paths and SHA-256 in summary.json; multiple native calls within a response may advance several revisions before an event is observed, so not every internal operation is captured. This remains a diagnostic journal, not durable transactional multi-agent persistence.

Run the [easy, medium and hard benchmark](PAINTER_BENCHMARK.md) to compare quality and inspect telemetry. At that historical checkpoint, live verification of those prompt/diagnostic changes remained pending.

## Final benchmark follow-up — edge geometry and refinement efficiency

The owner supplied three runs on the 209-test version (2026-12-05): easy completed (1/1 outer tools, 1/1 batches, 2 primitives, 15.922 s, 7766 reported tokens); medium completed (10/12 tools, 8/10 batches, 39 committed primitives, 274.032 s, 74648 tokens); hard running checkpoint (11/11 batches, 105 primitives, 386.42 s, 82753 reported tokens). The hard summary has no terminal status or final summary, so do not claim failure, timeout or completion. Uploaded WebP previews do not independently establish original PNG hashes. The run start timestamps are within 18 seconds; the runs overlap according to those timestamps and elapsed times, so latency comparisons with previous runs cannot isolate the code changes. Run the next tests sequentially.

The medium errors are native validation failures at batch operations 4 and 7: rightmost polygon vertices x=215 and x=205. Other batch operations rolled back as designed. Preserve the exact rejected batch arrays in tests/fixtures/live_edge_batches.json. Before invoking the strict engine, the agent adapter geometrically intersects modestly overflowing convex polygon fills with the 0..199 image rectangle, using rational edge intersections and rounding only those intersections to the nearest pixel. The allowance is at most 32 pixels beyond each edge; no general clamping. Reject concave, degenerate, fully outside, rotated or outlined overflowing polygons rather than changing their geometry ambiguously. Exact coordinate 200 recovery remains compatible; at that stage all non-polygon primitives retained their prior bounds. See the later polyline endpoint fix below. All inner operations remain atomic and corrections appear in tool results. The engine itself still rejects every out-of-bounds coordinate.

The hard trace contains repeated tree, pond and bridge operations; drawing the lower half of an ellipse arc and then filling an ellipse does not create an open upward arch. Tool descriptions now explicitly state that arc 180..360 is upper half, 0..180 lower half. Prompt guidance favors recognizable essential shapes, restrained detail, intentional openings, subdued reflections, one focused review and small targeted repairs over repeated redraws. Repeat auditing counts normalized committed primitives with equivalent explicit/default arguments, but never suppresses deliberate repeated strokes. The standalone demo reserves a response for completion by providing a finish_now recommendation based on recent observed model response durations, remaining time and call budgets; this is guidance only, not a synthetic completion or guarantee. Existing hard timeout and ADK limits remain authoritative.

```mermaid
flowchart TD
  A[Model selected drawing] --> B[Type and structure normalization]
  B --> C[Bounded polygon and terminal polyline clipping]
  C --> D[Strict engine and atomic batch]
  D --> E[Audit repeated committed operations]
  D --> F[Actual current PNG]
  E --> G[Budget and progress guidance]
  H[Full native session and journal] --> I[Conservative request-only compaction]
  I --> P[Next model request]
  G --> P
  F --> P
```

The latest demo conservatively omits eligible older complete tool exchanges from the outbound request only, above a soft text-size threshold of 12000 characters. It retains all task text, current image, progress and the latest three eligible exchanges, and does not remove unmatched or mixed text/tool messages. It logs max_sent_history_text_chars, history_compaction_requests, max_omitted_tool_exchanges and repeated_primitive_operations. Old call/result pairs remain in the native session and complete journal. This can reduce redundant history but may not engage when there are no eligible pairs; it does not guarantee lower latency, tokens or artistic quality. Future multi-agent context strategy remains separate. No extra model requests, new tools or dependencies. Repeat the same benchmark prompts on the revised version before owner review.

## Garden endpoint clipping follow-up

The owner supplied a new running garden checkpoint (run c94f26b7a94f46ea8c652824976e7b4a): 9/10 successful batches, 92 committed primitives, 31 repeated primitives, 496.115 seconds, 79542 reported tokens. Batch 2 operation 3 contained polyline points [[30,40],[10,30],[-10,40]] and failed native x-coordinate validation, rolling back all eleven operations. The next batch recovered. The new adapter clips the terminal segment at [0,35], retaining the other vertices, stroke parameters and atomic transaction. It uses exact rational intersections and nearest-pixel rounding, within the existing 32-pixel edge allowance. It handles either or both endpoints when all interior points are inside and at least one vertex is inside. Reject paths that leave and reenter through interior vertices, fully outside paths, excessive overrun and degenerate clipped paths; never connect separate visible runs. This clips the centerline rather than rendering an unrestricted thick stroke, so the precise edge cap can differ. The canvas engine still rejects all outside vertices. No new tools or dependencies. The exact eleven-operation batch is retained in tests/fixtures/live_polyline_batch.json for native ADK replay; direct calls are tested too.

Request compaction activated on five requests (maximum original history 20031 characters versus maximum sent 11603, not directly comparable token counts). The last request recommended finish_now=true with 103 seconds remaining; the supplied trace ends before its response. Do not infer completion or timeout. Repeated operations remain an artistic efficiency concern, and model response time dominates total elapsed time. No additional prompt or context-policy change in this targeted fix. Independent critique/refinement belongs to the later phases.

```mermaid
flowchart LR
  A[Inside vertex 10,30] --> B[Outside endpoint -10,40]
  B --> C[Intersect left edge x=0]
  C --> D[Normalized endpoint 0,35]
  D --> E[Strict engine and atomic batch]
```

## Phase 05 closure review

Owner authorized review, consistency fixes and squash merge on 2026-12-05. Existing completed real artwork and successful scalar JSON batches meet the single-agent phase exit criterion. [235-test pre-closure CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47563260332) passed. The closure review corrects current-versus-historical validation language, documents the scalar schema and terminal polyline exception consistently, resets snapshot metadata for a reused journal, escapes malformed Unicode safely in JSON files, represents nonfinite trace values with an omission marker, and gives the legacy save_result bundle the same finished_turn reason. The legacy helper still writes a minimal summary, not the full instrumented run summary. Batch fallback guidance now explicitly says consecutive failures. These narrow fixes do not alter the canvas geometry contract or introduce new tools or dependencies. The latest hard checkpoint did not prove completion, the last endpoint fix has only offline replay evidence, and no new provider run was performed for this review. A further benchmark is useful but is not a closure prerequisite under the owner's authorization. Phase 06 must provide independent visual feedback; Phase 07 must establish the native multi-agent loop, round artifacts and termination.

## Phase 07 batch follow-up

The scalar operations declaration remains unchanged. The adapter distinguishes empty, oversized, malformed and wrong-shape payloads and accepts a complete JSON fence or unambiguous single-operation/array-wrapper envelope. A later supplied round-2 payload exposed four instances of the exact typo `"width":2,x1":...`: the opening quote before the known `x1` key was missing. The adapter now restores only this unambiguous missing-opening-quote shape for field names derived from the drawing-tool signatures, records the correction, and then performs strict duplicate-key, schema and atomic canvas validation. Unknown field names, missing brackets, duplicate keys and all other malformed JSON remain errors; there is no general JSON reconstruction. This prevents a needless paid retry for the observed typo without partially executing a batch. Empty batches remain errors in the standalone diagnostic; the multi-agent workflow may use an explicit empty batch after net drawing progress to trigger a logged bounded handoff (not approval). See [workflow evidence](WORKFLOW.md#post-closure-low-credit-batch-compatibility) and the regression cases.

## Phase 07 coordinate-scale follow-up

Completed workflow run fcf2eeb6ce85422598959f5f41fdda1c supplied exact invalid calls that had not appeared in the earlier Painter diagnostic. A polyline used y values 400 and 300, then its direct retry retained terminal y=400 and encoded its color as the literal string `"#2E7D32"` including redundant quotes. A later refinement submitted three batches whose first rectangle used x=280..720 and y=500..710. These are not ambiguous one-pixel edge mistakes and remain rejected without mutation; automatically dividing them by five would invent intent. Scalar out-of-range coordinates are now rejected during adapter normalization with the operation field, supplied value and explicit 200x200 scale. Batch remains available for a direct primitive or shorter corrected batch; only the permanent two-failure breaker removes it. A color value matching exactly a quoted valid `#RRGGBB` token is unwrapped and logged; no other string repair is attempted. The Painter prompt and transient workflow context repeat the exact canvas bounds and correct color encoding.

## Phase 07 missing operation-wrapper follow-up

Running mountain workflow 53d7d41bd9c941df86387338449e5570 supplied a five-operation JSON array in which every `arguments` object was closed but its containing operation object was not: valid `...true}}, {"tool":...` became `...true}, {"tool":...`, and the final `}}]` became `}]`. The adapter now adds exactly one outer closing brace only at those operation boundaries, strictly reparses the entire JSON, validates all five tool/argument objects and preserves atomic execution. Exact native-run replay also covers the payload's coordinate-200 corrections. A missing array delimiter, incomplete single operation, duplicate key or arbitrary malformed structure still fails.

The next live request contained a valid corrected batch but ADK rejected it because the previous recovery policy had temporarily removed `draw_batch` from the declaration. Batch now remains declared after the first error; the error asks for a direct primitive or shorter corrected batch and the unchanged two-consecutive-failure breaker still removes batch permanently. This avoids an unavailable-tool request without weakening validation. The old-code run later completed after two rounds and 14 prepared requests with STOP/10 in 356.043 seconds; its bundle passes internal verification but does not match the current source fingerprint. No attempt was made to restart or alter it.

Polyline recovery remains limited to eligible endpoints within 32 pixels. For a farther terminal endpoint, diagnostics now report its value and computed boundary intersection without applying it; outside interior vertices are reported by index and value before the allowance check. This makes a safe correction actionable while retaining strict rollback. The Critic prompt also includes a STOP example with all mandatory arrays because the same run omitted `suggestions` once. The validator still rejects the omission: silently adding review fields could turn malformed output into approval. All follow-up validation is offline; no new provider call was made.

## Phase 07 reversed-box follow-up

Completed garden run 9144a1e90ef34321bded056625ceb4cb exposed a second-round batch whose `draw_arc` used `x1=65, y1=135, x2=135, y2=120`. The reversed y corners describe the same elliptical region unambiguously, but the strict canvas engine rejected the entire rectangle-plus-arc batch. At the ADK adapter boundary, box-region tools now sort each reversed corner pair and record the original and normalized values before normal strict and atomic execution. This applies to rectangle, ellipse, gradient, arc, rounded rectangle and pattern only; lines, polygons, polylines, Bezier curves and point tools retain their direction and ordering. Direct engine calls still reject reversed boxes.

The old-code run completed after five rounds and 32 prepared requests with STOP/9 in 898.242 seconds, and its original bundle passes internal verification while correctly failing current-source comparison. The final garden is readable but remains simple and blocky, so the score appears generous. The exact two-operation payload now succeeds in a native offline runner test without a recovery request. No Lehmus call was made for this fix.

## Explicit coordinate-space recovery (PR #10 follow-up)

Repeated live scalar bounds failures show that direct-tool fallback does not resolve a coordinate-system mismatch. The scalar operations declaration remains unchanged: an ordinary array means 0..199 pixels, or an explicit JSON object `{"coordinate_space":"normalized_1000","operations":[...]}` declares one consistent 0..999 integer position space for the whole batch. Convert positions using nearest pixel to v*199/999; 560 becomes 112 and 260 becomes 52. This applies only to x/y and points, not widths/radii/angles/opacity/seeds. Reject unknown spaces, extra envelope fields, out-of-range normalized coordinates and invalid geometry; do not infer scale for an untagged payload. Normalize before strict preview/engine validation and log conversions. Typed scalar/point coordinate range errors leave the batch breaker unchanged so a corrected explicit batch remains available; other counted failures and all turn safeguards remain intact. Remove pure matched failed coordinate exchanges from transient workflow history only, retaining the actionable error and full journal. The historical coordinate policy above describes untagged calls and remains valid. No new tools or dependencies; live use of the explicit envelope remains unverified.
