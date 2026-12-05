import inspect
import json

import pytest

from app.infrastructure.canvas import Canvas, CanvasTools

TOOL_NAMES = [
    "fill_background",
    "draw_line",
    "draw_rectangle",
    "draw_ellipse",
    "draw_polygon",
    "draw_gradient",
    "draw_polyline",
    "draw_bezier_curve",
    "draw_arc",
    "draw_radial_gradient",
    "draw_soft_brush",
    "draw_points",
    "draw_rounded_rectangle",
    "draw_pattern",
    "draw_batch",
]


def test_tool_registry_is_explicit_and_typed():
    tools = CanvasTools(Canvas()).functions()
    assert [tool.__name__ for tool in tools] == TOOL_NAMES
    for tool in tools:
        assert tool.__doc__
        for parameter in inspect.signature(tool).parameters.values():
            assert parameter.annotation is not inspect.Parameter.empty


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("fill_background", ("#000000",)),
        ("draw_line", (0, 0, 20, 20, "#000000", 2)),
        ("draw_rectangle", (0, 0, 20, 20, "#000000")),
        ("draw_ellipse", (0, 0, 20, 20, "#000000")),
        ("draw_polygon", ([[0, 0], [20, 0], [0, 20]], "#000000")),
        ("draw_gradient", (0, 0, 20, 20, "#000000", "#FF0000", "vertical")),
    ],
)
def test_each_tool_returns_serializable_success(name, args):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = getattr(CanvasTools(canvas), name)(*args)
    assert json.loads(json.dumps(result)) == {"status": "ok", "revision": 1}
    assert canvas.png_bytes() != before


def test_tool_error_is_recoverable_and_nonmutating():
    canvas = Canvas()
    tools = CanvasTools(canvas)
    before = canvas.png_bytes()
    result = tools.draw_rectangle(20, 0, 10, 20, "#000000")
    assert result["status"] == "error"
    assert "Bounding box" in result["message"]
    assert canvas.revision == 0
    assert canvas.png_bytes() == before
    assert tools.fill_background("#000000") == {"status": "ok", "revision": 1}


def test_bound_tools_never_share_canvas():
    first, second = Canvas(), Canvas()
    first_tools, second_tools = CanvasTools(first), CanvasTools(second)
    first_tools.fill_background("#000000")
    assert second.revision == 0
    assert second_tools.draw_line(0, 0, 1, 1, "#FF0000")["revision"] == 1
    assert first.png_bytes() != second.png_bytes()
