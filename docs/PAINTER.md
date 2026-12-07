# Painter agent

The Painter autonomously creates or refines a run-local canvas. Its role instruction, actual PNG input and bound generic tools are shared by the standalone diagnostic and complete native workflow.

## Component and execution design

```mermaid
flowchart TD
  U[Subject, optional style and feedback] --> R[Single ADK Runner invocation]
  R --> P[Painter LlmAgent]
  M[Shared model factory] --> P
  I[Painter instruction file] --> P
  P -->|Function calls| T[ADK FunctionTool registry]
  T --> C[Run-local CanvasTools and Canvas]
  C -->|Exact PNG bytes| V[Vision callback]
  V --> P
  P -->|Visible final summary| R
  R --> O[Validate actual changes and publish demo bundle]
```

build_painter(settings, canvas) returns a fresh LlmAgent with the existing configured LiteLlm model, fourteen typed primitive FunctionTools and a scalar JSON batch adapter, the current-image callback and instruction loaded from backend/prompts/painter.txt. No drawing or provider call occurs during construction. Agent transfers to parent/peers are disabled; the only callable tools are drawing functions. output_key=painter_summary is available in session state. The complete native workflow reuses this factory and the same canvas across rounds; it does not repeatedly invoke the standalone demo.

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

The standalone demo uses exactly one native Runner.run_async invocation. Its event loop observes ADK events, never manually dispatches tools or selects the next model/agent. Explicit RunConfig max_llm_calls defaults to 30 (1..80), demo-scoped before_tool_callback max_tool_calls defaults to 100 (1..300, counts attempts; one batch is one call), and asyncio timeout defaults to 300 seconds (1..900). Native ADK limits and the timeout abort incomplete execution; the pinned ADK also emits limit exceptions as error events, which the demo maps to a safe limit failure instead of treating them as successful output; they are not the complete workflow's 30-round cap. These budgets are demo-level safeguards, not cost guarantees. Use modest subjects to start and do not set a conflicting ADK_MAX_LLM_CALLS environment override. The workflow multi-round budget policy is separate; see [WORKFLOW.md](WORKFLOW.md). A failed/incomplete invocation or no visible pixel change is not a successful demo.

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

painting.png contains exact final 200x200 RGB bytes. conversation.jsonl records user task, visible agent text, tool names, IDs, arguments and results in event order (excluding hidden reasoning, raw model requests and image data). summary.json records run ID, UTC timestamp, configured model ID, PNG hash, revision, tool call counts, successful tool results and visible summary. The configured API key is redacted from JSON data. Do not put unrelated secrets in task text; this is targeted redaction, not a general secret scanner. Local diagnostic errors are summarized without raw provider exceptions. The CLI creates the unique directory and an initial running summary/partial.png before model execution, prints the path immediately, appends each visible event to conversation.jsonl, and checkpoints the PNG and summary after tool results and before model requests. Successful completion writes painting.png and removes partial.png. Interrupted or failed runs retain partial.png, the visible trace and explicit status/reason; exit remains nonzero. summary.json also includes configured limits, elapsed seconds, batch mode and model_requests_prepared (callback count, not a billed provider-call count; it can include a request blocked by ADK). Terminal reason distinguishes model_call_limit, tool_call_limit, timeout and cancellation. The demo gives the model the configured budgets in its instructions. Terminal progress prints sanitized tool error details, and the journal records batch_disabled and batch_available so automatic fallback is observable. Tool responses include argument_corrections and bounded correction_details when normalization occurs. summary.json includes failed_tools, batch_calls, batch_successes, batch_failures, batch_operations_committed and argument_corrections. Batch calls count outer requests; committed operations count inner primitives, not revisions. In-flight calls need not have results at a running checkpoint. Correction count counts transformation steps, including corrections attempted on rejected calls, not successful drawing actions. Existing defaults and hard bounds remain unchanged. A hard process kill or disk failure can leave the last checkpoint and running status; the standalone diagnostic does not automatically recover or resume. The complete workflow separately implements durable run ownership, numbered snapshots and restart reconciliation.

## Argument recovery and batch behavior

- ADK exposes the fourteen explicit primitive tools and one scalar JSON-text batch tool. The adapter accepts canonical nested operations, supported flattened forms and legacy arrays. It normalizes unambiguous scalar numeric/boolean strings and unwraps a redundantly quoted valid hex color.
- Narrow JSON compatibility may restore a missing opening quote on an allowlisted object key or the missing outer operation brace of an otherwise complete canonical tool/arguments pair. Strict reparse, duplicate-key checks and full schema validation follow. Invalid or ambiguous input remains rejected.
- Pixel coordinates are 0..199; exactly 200 may be corrected to 199 at the adapter. An explicitly declared `coordinate_space: normalized_1000` batch envelope maps integer positions 0..999 to nearest pixels 0..199, without rescaling sizes or angles. The common exact edge value 1000 is corrected to 999; larger values and untagged large coordinates are rejected with exact diagnostics.
- Reverse box corners may be sorted for unordered box-region tools (not lines/point paths). Eligible modest convex polygon overflow and terminal polyline segments can be clipped within the 32-pixel allowance. All other invalid geometry is rejected.
- All tool operations run through the strict canvas engine; invalid batches never partially commit. Two counted failures without a successful batch disable it for that run; coordinate-range errors and policy deferrals do not count. After a rejected tool in the production workflow, remaining sibling calls in that response can be deferred to preserve actionable recovery. Separate primitive tools remain available.

See [canvas reference](CANVAS.md) for exact arguments and [workflow](WORKFLOW.md) for production turn guards, feedback and deadlines. The standalone demo has independent call/tool/timeout controls, as shown by `--help`.

## Testing

From `backend/`:

```bash
uv run --locked pytest tests/test_painter.py tests/test_painter_demo.py tests/test_painter_quality.py tests/test_batch_transport.py tests/test_painter_edge_replay.py
```

Offline fixtures cover actual ADK tool schemas, fresh post-tool PNGs, scalar batch behavior, strict correction/rejection and preservation of artifacts. For real model quality experiments use [benchmark prompts](PAINTER_BENCHMARK.md).
