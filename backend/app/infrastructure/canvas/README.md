# Canvas infrastructure

Run-local, deterministic Pillow raster engine. A white 200×200 RGB canvas is retained across the Painter–Critic rounds. Coordinates use an inclusive 0–199 pixel range with the origin at top left. The engine is independent of model, filesystem and web services.

| File | Responsibility |
|---|---|
| `engine.py` | Canvas state, locks, revisions, copy-on-write transaction and PNG snapshot |
| `validation.py` | Strict coordinate, shape, color, option and operation validation |
| `geometry.py` | Lines, shapes, polygons, paths, arcs and curves |
| `effects.py` | Gradients, brush falloff, point groups and patterns |
| `rendering.py` | RGBA overlay, opacity, optional anti-aliasing and rotation |
| `tools.py` | Typed CanvasTools wrappers and structured success/error results |

The 14 primitives draw groups of pixels; `draw_batch` accepts up to 20 allowlisted operations and commits once only if all operations validate and succeed. The ADK agent adapter handles limited transport/geometric corrections; the engine itself remains strict. See the [complete tool reference](../../../../docs/CANVAS.md) for every argument and rendering behavior.

### Offline example

From `backend/` after installing runtime dependencies:

```python
from pathlib import Path
from app.infrastructure.canvas import Canvas, CanvasTools

canvas = Canvas()
tools = CanvasTools(canvas)
tools.fill_background("#101C33")
tools.draw_ellipse(60, 60, 140, 140, "#FBBF24", anti_alias=True)
Path("example.png").write_bytes(canvas.png_bytes())
```

This illustrates direct tool usage; actual agent paintings choose the tools autonomously. Canvas tests require no network or model.
