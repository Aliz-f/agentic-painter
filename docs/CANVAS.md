# Phase 03 — Canvas engine and drawing tools

Requirements: FR-02, FR-03; T01. This phase implements deterministic primitives, not an AI-generated painting or the Painter agent itself.

## Component design
```mermaid
flowchart TD
  P[Future Painter LlmAgent] --> T[CanvasTools bound to run]
  T --> V[Canvas argument validation]
  V --> D[Copy-on-write Pillow operations]
  V -->|Invalid| E[Structured error]
  D --> C[200x200 RGB canvas and revision]
  C -->|Immutable PNG bytes| I[Future vision adapter and snapshots]
  D -->|Success and revision| T
```

- Canvas is a run-local concrete infrastructure object with no ADK, UI, filesystem or provider dependency. CanvasTools exposes six typed bound functions; registration with LlmAgent happens in Phase 05. No global mutable image.
- A canvas starts white, 200x200 pixels, RGB, with revision zero. The origin is top-left; x increases rightward and y downward. Integer pixel coordinates range 0..199. A single canvas persists through the rounds of a future run.
- All successful operations increment revision even if the resulting pixels are identical. Validate before mutation. A lock serializes copy-on-write operations and PNG encoding; unexpected drawing exceptions do not commit a partial mutation.
- png_bytes() returns immutable, real PNG bytes. It does not create round files; durable numbering, exact snapshot selection, and orchestration are later phases. The engine does not expose a mutable image.

## Drawing contract

| Tool | Arguments | Behavior |
|---|---|---|
| fill_background | color | Fill entire canvas |
| draw_line | x1,y1,x2,y2,color,width=1 | Line with width 1..200, edge clipping by Pillow |
| draw_rectangle | x1,y1,x2,y2,color | Filled inclusive box |
| draw_ellipse | x1,y1,x2,y2,color | Filled ellipse in inclusive box |
| draw_polygon | points,color | Filled polygon; JSON array of 3..100 [x,y] points, at least 3 distinct |
| draw_gradient | x1,y1,x2,y2,start_color,end_color,direction | Filled box with horizontal (left to right) or vertical (top to bottom) RGB interpolation |

Color is exactly #RRGGBB (case insensitive). Reject floats, booleans, invalid coordinates, reversed box corners, invalid colors, invalid line widths, malformed or oversized polygons and invalid directions. Polygon self-intersections and collinear points are rasterized by Pillow; the engine is not a vector geometry validator. Gradient endpoints are inclusive with integer round-half-up; a one-pixel span uses start color. Tool errors return status=error and a safe message; success returns status=ok and revision. Unexpected errors propagate for later run-level failure handling. No subject-specific drawing functions.

```mermaid
sequenceDiagram
  participant A as Future Painter
  participant T as CanvasTools
  participant C as Canvas
  A->>T: Drawing function arguments
  T->>C: Validate and apply
  alt Valid
    C->>C: Copy, draw, commit, increment revision
    C-->>T: Revision
    T-->>A: status ok + revision
  else Invalid
    C-->>T: CanvasValidationError
    T-->>A: status error + message
  end
```

## Dependency management
Pillow is a direct runtime dependency with range >=11,<14 and version 13.0.0 in the generated lock/export. [GitHub Actions](https://github.com/Aliz-f/agentic-painter/actions/runs/47545736080) regenerated both files using canonical uv 0.10.0 and formatted the new Python files. The temporary write-enabled phase workflow was removed before opening the PR.

## Verification
Tests decode actual PNG bytes with Pillow and assert dimensions, RGB mode, exact pixels, boundary behavior, gradient endpoints and midpoint, layering, snapshot immutability, run isolation, invalid arguments and JSON tool responses. Test registry names and signatures. Run from backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest

No network or API key needed. Phase 04 will verify the actual PNG part and provider vision; Phase 05 will verify ADK schema registration and live tool selection. These tests are not evidence of live model inference.

## Minimal offline example
From backend/:

    from pathlib import Path
    from app.infrastructure.canvas import Canvas, CanvasTools

    canvas = Canvas()
    tools = CanvasTools(canvas)
    tools.draw_rectangle(10, 10, 50, 50, "#FF0000")
    Path("example.png").write_bytes(canvas.png_bytes())

This example illustrates a primitive for testing only; it is not an assignment painting or hardcoded agent behavior.
