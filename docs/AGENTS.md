# Agent design and multimodal contracts

## Pattern
Generator–Critic (Evaluator–Optimizer). Both agents use Google ADK LlmAgent, same Lehmus Gemma model via LiteLlm. The root LoopAgent has ordered sub_agents [Painter, Critic], max_iterations=30. Neither API nor CLI manually loops over agent calls. Runner event iteration is only observation.

```mermaid
sequenceDiagram
  participant A as ADK LoopAgent
  participant P as Painter
  participant X as Canvas and snapshots
  participant C as Critic
  loop Up to 30 rounds
    A->>P: Subject, latest feedback, current PNG
    P->>X: Validated generic drawing calls
    X-->>P: Tool results and current visual context
    P->>X: End-of-turn snapshot callback
    A->>C: Subject and exact saved PNG
    C-->>A: Strengths, issues, suggestions, decision
    alt Critic requests stop
      C->>A: ADK exit_loop
    else Continue
      A->>P: Latest feedback next round
    end
  end
```

## Painter instruction contract
Role: create and refine 200x200 artwork using tools only. Inspect image, respect coordinate system (0..199, origin top-left), apply specific feedback while preserving strengths, choose shapes/colors independently, use multiple-pixel operations, summarize changes after tools. Never stop workflow or impersonate Critic. Never reset during refinement. At most two initial full-canvas bases may precede local drawing in round 1. Phase 05 [Painter factory and instruction](PAINTER.md) implement the reusable LlmAgent with disabled transfers, painter_summary output key, fresh PNG callback, typed FunctionTools and standalone demo; Phase 07 workflow supplies current feedback in session state and transient model context.

## Drawing tool contract
- fill_background(color): uniform RGB fill; workflow permits it only within the initial background allowance.
- draw_line(x1,y1,x2,y2,color,width): line pixels.
- draw_rectangle(x1,y1,x2,y2,color): filled rectangle.
- draw_ellipse(x1,y1,x2,y2,color): filled ellipse.
- draw_polygon(points,color): filled polygon; bounded point list.
- draw_gradient(x1,y1,x2,y2,start_color,end_color,direction): rectangular color transition.
- draw_polyline: connected line segments; draw_bezier_curve: smooth cubic curves; draw_arc: elliptical arc.
- draw_radial_gradient: radial color and alpha interpolation; draw_soft_brush: continuous soft strokes with adjustable hardness; draw_points: multiple dots.
- draw_rounded_rectangle: rounded filled shape; draw_pattern: clipped repeated textures and seeded noise.
- draw_batch: apply up to 20 allowlisted primitives atomically; cannot nest. Phase 05 provides a scalar JSON string declaration and pre-validation FunctionTool adapter that accepts legacy arrays and flattened operations, normalizes unambiguous numeric/boolean strings, unwraps only a redundantly quoted valid hex color, and repairs exactly 200 to 199 only for pixel coordinates, plus bounded geometric clipping for modestly overflowing unrotated, unoutlined convex polygon fills. Narrow transport repair may restore an allowlisted key's missing opening quote or the missing outer closing brace of otherwise complete operation objects; strict JSON reparse, schema validation and atomic canvas execution still follow. The same 32-pixel allowance covers terminal polyline centerline intersections when all interior vertices are in bounds and at least one vertex is inside. Scalar coordinates outside 0..199 are rejected at the adapter with the exact field/value and 200x200 guidance; far or interior polyline diagnostics identify offending vertices and eligible boundary intersections. For box-region tools only, reversed x1/x2 or y1/y2 pairs are sorted and logged before the strict engine; directional lines and point paths are unchanged. Other out-of-bounds geometry remains strict. Strict canvas bounds and atomic rollback remain unchanged. The adapter logs corrections and separate batch statistics. Batch remains offered after one failure because hiding it caused a valid corrected call to fail dispatch; two counted batch failures without success disable batch for the current agent run. Typed coordinate-range errors and workflow policy deferrals are excluded. Explicit normalized-coordinate batch envelopes are described below. The diagnostic can disable batch explicitly with --no-batch. Real scalar batch execution was verified in owner-supplied simple and complex runs; follow-up quality benchmarks remain useful.
- Optional opacity, anti_alias, outline and rotation parameters where supported; see [full signatures and limits](CANVAS.md).
The Phase 03 [canvas implementation](CANVAS.md) validates coordinates, bounding order, RGB hex, widths, list limits and effect parameters; malformed calls do not mutate canvas. Keep tool descriptions concise and avoid excessive batches. The enhanced Painter prompt clarifies center/edge opacity, subject-aware layering, upper/lower arc geometry and focused self-review; dependent layers use ordered batches. The adapter serializes run-local execution. Live tool choice and quality remain manual benchmark checks. Return clear success/error. Tools implement generic primitives only, not whole scenes. Restrict Painter to drawing tools; Critic gets only submit_review (validated feedback and conditional native stop), no drawing.

## Vision and state
Each model call that needs vision receives current PNG bytes as google.genai.types.Part with inline_data (image/png); use the Phase 04 [run-local callback](VISION.md) with a fresh Painter supplier and frozen Critic snapshot supplier. The callback replaces only its own reserved image message and preserves the tool response sequence. No session-state binary storage. In the production workflow Critic sees exactly the same single PNG as the saved round snapshot; prior review is textual because live two-image requests caused previous/current confusion. Painter sees blank canvas first, then current canvas, including updates during tool calls as feasible. Validate image payload through adapter test and actual Lehmus probe; no text-only/base64-text surrogate. Preserve latest feedback in ADK session state; initialize before first turn. Keep images out of textual prompts and logs. Verify exact callbacks and LiteLLM conversion against pinned versions; avoid stale images/context growth.

## Critic instruction contract
Assess actual image against subject, completeness, composition, colors, clarity, detail and prior feedback. Give prioritized, specific location/color/action suggestions, identify strengths to preserve, and avoid arbitrary perfectionism. At most five issues and five suggestions; fewer when sufficient, no duplicates. Compare prior issues with current pixels and do not repeat resolved repairs. Decide CONTINUE or STOP independently; if satisfactory, record final assessment then call exit_loop. Phase 06 implements this atomically within the Critic-only submit_review tool: validate the six required typed fields and optional score (legacy JSON supported), store critic_review with exact image hash, then call native ADK exit_loop for STOP. CONTINUE skips summarization but does not escalate. Invalid feedback stays recoverable; ending without a valid submitted assessment raises an error. No forced minimum rounds or predetermined approval. At cap, retain final Critic assessment even if CONTINUE. Ensure stop tool does not discard final feedback; validate with integration test.

Feedback fields: round_number, strengths (list), issues (list), suggestions (list), decision (CONTINUE/STOP), optional score 0..10, rationale. Use schema validation or structured tool arguments compatible with pinned ADK; malformed feedback is explicit and must not silently count as STOP. Store raw visible response as evidence. Optional score uses documented subjective calibration bands and never determines stopping by threshold. See [Critic implementation](CRITIC.md) for the frozen round supplier, feedback schema and standalone diagnostic. Phase 07 supplies saved round bytes and retrieves validated critic_review for refinement; keep the full review in artifacts/state and explicitly format prior-feedback context within its documented 4000-character input bound; the actual two-agent loop and cap are implemented in Phase 07.

## Phase 07 integration
See [workflow implementation](WORKFLOW.md) for native callbacks, exact saved-image binding, full review preservation and run limits. Phase 07 was merged in PR #8; readiness follow-up is PR #9. Production Critic receives only the current saved PNG plus textual prior feedback; current status and remaining evidence are in [project state](PROJECT_STATE.md).

Post-readiness coordinate transport: ordinary arrays and direct primitives use 0..199 pixels. An explicitly declared JSON batch envelope with `coordinate_space: normalized_1000` and `operations: [...]` maps all positional x/y values and points from integer 0..999 to nearest pixels 0..199. Sizes, radii, angles and other parameters are unchanged. Untagged out-of-range positions remain rejected; no automatic inference. Coordinate-range errors do not advance the batch transport breaker; other counted failures still disable batch after two attempts. Full validation and pixel-change limits apply after conversion. See [PAINTER.md](PAINTER.md).
