# Canvas infrastructure

**A small, deterministic drawing engine built with Pillow.** Each run starts with a white 200×200 RGB canvas and keeps it across rounds. The canvas is independent of the model, filesystem and web services.

## Contents

[1. Drawing rules](#1-drawing-rules) · [2. Source files](#2-source-files) · [3. Offline example](#3-offline-example)

---

<a name="drawing-rules"></a>

## 1. Drawing rules

Pixel coordinates range from 0 to 199, including both endpoints. The origin is at the top left.

The 14 primitives draw groups of pixels. `draw_batch` accepts up to 20 allowed operations and applies them together only when every operation succeeds. The ADK adapter handles limited input and geometry corrections; the engine itself validates strictly.

See the [complete tool reference](../../../../docs/CANVAS.md).

---

<a name="source-files"></a>

## 2. Source files

| File | Responsibility |
|---|---|
| `engine.py` | Canvas state, locks, revisions, copy-on-write transaction and PNG snapshot |
| `validation.py` | Strict coordinate, shape, color, option and operation validation |
| `geometry.py` | Lines, shapes, polygons, paths, arcs and curves |
| `effects.py` | Gradients, brush falloff, point groups and patterns |
| `rendering.py` | RGBA overlay, opacity, optional anti-aliasing and rotation |
| `tools.py` | Typed CanvasTools wrappers and structured success/error results |

---

<a name="offline-example"></a>

## 3. Offline example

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

This is direct tool usage, not an agent-generated painting. Real agents select tools autonomously. Canvas tests require no network or model.
