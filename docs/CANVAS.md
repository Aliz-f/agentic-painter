# Phase 03 — Canvas engine and drawing tools

Requirements: FR-02, FR-03; T01. Owner-approved extension of Phase 03: fourteen generic primitives and one bounded batch tool, with transparency, smooth edges, outlines, rotation, brush hardness and seeded textures. No AI artwork or subject-specific routines.

## Component design

```mermaid
flowchart TD
  A[Future Painter LlmAgent] --> T[CanvasTools: 15 bound functions]
  T --> B{Batch or primitive}
  B -->|Batch| S[Staged canvas transaction]
  B -->|Primitive| V[Validation]
  S --> V
  V -->|Invalid| E[Structured error and rollback]
  V --> G[Geometry]
  V --> F[Effects]
  G --> R[RGBA overlay and compositing]
  F --> R
  R --> C[Commit RGB canvas and revision]
  C --> P[Immutable 200x200 PNG bytes]
  P --> I[Future vision adapter and round snapshots]
```

Canvas is a run-local concrete infrastructure object with no ADK, UI, filesystem or provider dependency. CanvasTools exposes explicit typed bound functions; ADK schema registration and live tool selection were implemented and verified in [Phase 05](PAINTER.md). No global mutable image. Internal modules: engine.py (state/transaction), validation.py (bounds/types), geometry.py (shape commands), effects.py (gradients/brush/textures), rendering.py (RGBA compositing), tools.py (agent adapter).

The canvas starts white, 200x200 pixels, RGB, revision zero. Origin top-left, x increases rightward and y downward, integer coordinates 0..199. The same canvas persists across future rounds. PNG encoding returns immutable bytes, not a mutable image or an automatically saved round file. Locks serialize mutations and snapshots; copy-on-write prevents partially applied changes on exceptions. Revision counts successful public drawing operations, including no-op opacity zero; a successful batch increments it once, not once per inner primitive.

## Drawing contract

Color values are exactly #RRGGBB, case insensitive. Common optional opacity is numeric 0..1, default 1.0; bool is not a number. For geometry, anti_alias is boolean, default false. Filled rectangles, ellipses, polygons and rounded rectangles also support outline_color (empty string means no outline), outline_width (1..200, default 1), rotation (degrees -180..180 counterclockwise about the bounding box center, default 0). Rotation and wide strokes may be clipped at canvas edges. All boxes use inclusive corners x1,y1,x2,y2, ordered top-left to bottom-right.

| Tool | Required arguments | Extra optional arguments and behavior |
|---|---|---|
| fill_background | color | opacity; fills entire canvas |
| draw_line | x1,y1,x2,y2,color | width=1 (1..200), opacity, anti_alias |
| draw_rectangle | x1,y1,x2,y2,color | opacity, anti_alias, outline_color, outline_width, rotation |
| draw_ellipse | x1,y1,x2,y2,color | same shape options |
| draw_polygon | points,color | same shape options; 3..100 [x,y] pairs, at least 3 distinct |
| draw_gradient | x1,y1,x2,y2,start_color,end_color,direction | opacity; horizontal left to right or vertical top to bottom |
| draw_polyline | points,color | 2..100 points, width=1, opacity, anti_alias |
| draw_bezier_curve | points,color | exactly four cubic control points, width=1, opacity, anti_alias |
| draw_arc | x1,y1,x2,y2,start_angle,end_angle,color | degrees 0..360 clockwise from right, distinct angles; width=1, opacity, anti_alias |
| draw_radial_gradient | x,y,radius,start_color,end_color | radius 1..200; opacity at center, end_opacity=1.0 at edge; outside circle unchanged |
| draw_soft_brush | points,color | 1..100 points; radius=8 (1..50), opacity, hardness=0 (0..1) |
| draw_points | points,color | 1..500 points; radius=0 (0..20), opacity, anti_alias; zero radius is one pixel |
| draw_rounded_rectangle | x1,y1,x2,y2,color | radius=8 (0..half shorter inclusive side), shape options |
| draw_pattern | x1,y1,x2,y2,color,pattern | dots, horizontal, vertical, crosshatch or noise; spacing=8 (2..40), size=1 (1..spacing), seed=0 (0..2^32-1), opacity |
| draw_batch | operations | 1..20 objects, each with tool and arguments; no recursion or arbitrary methods |

## Rendering and effects

```mermaid
flowchart LR
  V[Validated geometry] --> O[Transparent RGBA overlay]
  O --> A{Anti-alias enabled}
  A -->|Yes| H[800x800 supersampled overlay]
  H --> D[Downsample to 200x200]
  A -->|No| N[200x200 overlay]
  D --> C[Apply opacity and composite]
  N --> C
  C --> R[200x200 RGB canvas]
```

The optional anti-aliasing path draws on a 4x overlay, rotates when requested, downsamples using Lanczos, then composites opacity once. The existing RGB canvas is never enlarged or repeatedly resampled. With anti_alias=false and rotation=0 the original opaque primitive behavior is preserved. Opacity blends against existing artwork, not a white replacement. Outline and fill share the same operation opacity. Linear gradients interpolate channels with integer round-half-up and exact inclusive endpoints; a single-pixel span uses start_color. Radial gradients interpolate color and alpha inside a circle; end_opacity=0 is useful for glow. Soft brushes use maximum coverage along continuous line segments with radial falloff rather than repeatedly accumulating stamp opacity; hardness=1 is a hard edge. Seeded noise uses a local deterministic random generator; patterns clip to their box. Polygon self-intersections and collinear points are rasterized by Pillow, not a vector geometry validator.

## Atomic batch contract

```mermaid
sequenceDiagram
  participant A as Painter
  participant T as CanvasTools
  participant C as Canvas
  participant S as Staged canvas
  A->>T: draw_batch operations
  T->>C: Validate bounded list and acquire lock
  C->>S: Copy current pixels
  loop Ordered allowlisted operations
    C->>S: Validate and apply primitive
  end
  alt All operations succeed
    S-->>C: Commit staged image once
    C-->>A: status ok and revision
  else Invalid operation
    C->>C: Discard staged image
    C-->>A: status error and operation index
  end
```

Example JSON arguments:
```json
{
  "operations": [
    {"tool": "draw_rectangle", "arguments": {"x1": 10, "y1": 10, "x2": 50, "y2": 50, "color": "#FF0000"}},
    {"tool": "draw_ellipse", "arguments": {"x1": 60, "y1": 60, "x2": 100, "y2": 100, "color": "#0000FF", "opacity": 0.6}}
  ]
}
```

The batch accepts only the fourteen explicit primitive names; no nested batch, private method, snapshot access, arbitrary code or filesystem operation. Missing/extra argument keys or invalid primitive arguments return a recoverable error with a one-based operation index. The engine does not mutate live pixels or revision on any failure. A successful tool returns status=ok and revision; expected validation errors return status=error and a safe message; unexpected exceptions propagate for run-level failure handling. The Phase 05 agent boundary advertises a scalar JSON-text parameter and normalizes it into this engine's operation list; actual Lehmus batch execution has been observed. Bounded transport/geometry corrections and precise scalar-coordinate diagnostics happen only in the agent adapter, not in this strict engine. The adapter does not rescale 1000-style coordinates: it rejects them with the exact field/value and retains atomic rollback. It sorts reversed corner pairs only for tools that consume an unordered box region (rectangle, ellipse, gradient, arc, rounded rectangle and pattern), records the exact correction, and leaves lines and point paths directional. Direct CanvasTools calls still require ordered top-left/bottom-right corners. Batch remains callable for one corrected retry and is removed only after the existing two-consecutive-failure breaker opens. Batching may reduce tool interactions but does not guarantee fewer model calls or tokens. Do not silently drop separate primitive tools.

## Dependency management and verification

Pillow is a direct runtime dependency (>=11,<14, lock 13.0.0). [Initial lock generation](https://github.com/Aliz-f/agentic-painter/actions/runs/47545736080) used canonical uv 0.10.0. The expanded toolset needs no new dependency. Original six-tool [CI passed 59 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47545858999); expanded tests cover geometry, gradients, opacity, outlines, rotation, brush falloff, seeded patterns, batch equivalence/rollback/allowlist/limits and the original pixel contracts. [Expanded CI passed 108 tests](https://github.com/Aliz-f/agentic-painter/actions/runs/47547668985) on both uv versions. A deprecated Pillow test-only pixel iterator was replaced; see current PR CI for the final result.

From backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest

No model or API key needed. Phase 04 verified actual PNG input and Phase 05 verified ADK function declarations and live tool selection (see [VISION.md](VISION.md) and [PAINTER.md](PAINTER.md)). Pixel tests establish rendering behavior, not artistic quality or LLM usage savings.

## Minimal offline example

From backend/, in Python:

    from pathlib import Path
    from app.infrastructure.canvas import Canvas, CanvasTools

    canvas = Canvas()
    tools = CanvasTools(canvas)
    tools.fill_background("#101C33")
    tools.draw_radial_gradient(100, 100, 60, "#FBBF24", "#FBBF24", end_opacity=0)
    tools.draw_bezier_curve([[10, 160], [50, 20], [150, 180], [190, 40]], "#60A5FA", width=4, anti_alias=True)
    Path("example.png").write_bytes(canvas.png_bytes())

This example illustrates generic primitives for testing only; it is not an assignment painting or hardcoded agent behavior.
