import pytest

from app.infrastructure.agents.batch import BatchGuard, normalize_batch
from app.infrastructure.agents.painter import drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools


def op(tool, **arguments):
    return {"tool": tool, "arguments": arguments}


def batch(canvas):
    return drawing_tools(canvas)[-1].func


def test_normalization_matches_all_current_primitive_annotations():
    operations = [
        op("fill_background", color="#000000", opacity="1"),
        op("draw_line", x1="0", y1="0", x2="199", y2="199", color="#FFFFFF", width="2"),
        op("draw_rectangle", x1="1", y1="2", x2="10", y2="20", color="#FFFFFF", rotation="-2.5"),
        op("draw_ellipse", x1="1", y1="2", x2="10", y2="20", color="#FFFFFF", anti_alias="true"),
        op("draw_polygon", points=[["1", "2"], ["10", "20"], ["30", "1"]], color="#FFFFFF"),
        op(
            "draw_gradient",
            x1="0",
            y1="0",
            x2="199",
            y2="199",
            start_color="#000000",
            end_color="#FFFFFF",
            direction="vertical",
        ),
        op("draw_polyline", points=[["0", "120"], ["199", "90"]], color="#FFFFFF"),
        op(
            "draw_bezier_curve",
            points=[["0", "0"], ["1", "2"], ["3", "4"], ["5", "6"]],
            color="#FFFFFF",
        ),
        op(
            "draw_arc",
            x1="0",
            y1="0",
            x2="10",
            y2="10",
            start_angle="0",
            end_angle="90.5",
            color="#FFFFFF",
        ),
        op(
            "draw_radial_gradient",
            x="10",
            y="10",
            radius="3",
            start_color="#FFFFFF",
            end_color="#000000",
            end_opacity="0",
        ),
        op(
            "draw_soft_brush",
            points=[["20", "80"], ["50", "40"]],
            color="#00ffaa",
            hardness="0",
            opacity="0.4",
        ),
        op("draw_points", points=[["1", "2"]], color="#FFFFFF", radius="0"),
        op("draw_rounded_rectangle", x1="1", y1="1", x2="20", y2="20", color="#FFFFFF", radius="4"),
        op(
            "draw_pattern",
            x1="0",
            y1="0",
            x2="10",
            y2="10",
            color="#FFFFFF",
            pattern="noise",
            seed="42",
        ),
    ]
    canvas = Canvas()
    converted = normalize_batch(operations, CanvasTools(canvas))
    assert converted[6]["arguments"]["points"] == [[0, 120], [199, 90]]
    assert converted[3]["arguments"]["anti_alias"] is True
    assert converted[13]["arguments"]["seed"] == 42
    assert canvas.revision == 0
    assert batch(canvas)(operations)["status"] == "ok"
    assert canvas.revision == 1
    assert operations[6]["arguments"]["points"][0][0] == "0"


@pytest.mark.parametrize("value", ["201", "-1", "1.2", "NaN", "1e2", True, None, "x", 1.5])
def test_bad_coordinate_never_clamps_or_rounds(value):
    canvas = Canvas()
    initial = canvas.png_bytes()
    result = batch(canvas)(
        [
            op("fill_background", color="#000000"),
            op("draw_points", points=[[value, "10"]], color="#FFFFFF"),
        ]
    )
    assert result["status"] == "error"
    assert "Operation 2" in result["message"]
    assert canvas.revision == 0
    assert canvas.png_bytes() == initial


def test_scalar_coordinate_error_reports_exact_field_value_and_canvas_scale():
    canvas = Canvas()
    initial = canvas.png_bytes()
    result = batch(canvas)(
        [
            op(
                "draw_rectangle",
                color="#40E0D0",
                x1=280,
                y1=500,
                x2=720,
                y2=710,
            )
        ]
    )
    assert result["status"] == "error"
    assert "Operation 1: operations[0].arguments.x1 must be in 0..199" in result["message"]
    assert "received 280" in result["message"]
    assert "canvas is 200x200" in result["message"]
    assert canvas.revision == 0
    assert canvas.png_bytes() == initial


def test_redundantly_quoted_hex_color_is_repaired_narrowly():
    canvas = Canvas()
    corrections = []
    operations = normalize_batch(
        [op("draw_line", x1=10, y1=10, x2=20, y2=20, color='"#2E7D32"')],
        CanvasTools(canvas),
        corrections=corrections,
    )
    assert operations[0]["arguments"]["color"] == "#2E7D32"
    assert corrections == ["operations[0].arguments.color: removed redundant color quotes"]
    assert CanvasTools(canvas).draw_batch(operations)["status"] == "ok"


@pytest.mark.parametrize("opacity", ["NaN", "Infinity", "1e999", "1.1", True, "-0.1"])
def test_invalid_opacity_is_rejected(opacity):
    canvas = Canvas()
    assert (
        batch(canvas)([op("fill_background", color="#000000", opacity=opacity)])["status"]
        == "error"
    )
    assert canvas.revision == 0


def test_unknown_arguments_and_recursive_batch_are_rejected():
    canvas = Canvas()
    for operation in [
        op("draw_batch", operations=[]),
        op("fill_background", color="#000000", extra="1"),
        op("fill_background"),
    ]:
        assert batch(canvas)([operation])["status"] == "error"
    assert canvas.revision == 0


def test_batch_guard_resets_on_success_and_is_run_local():
    guard, other = BatchGuard(), BatchGuard()
    error = {"status": "error", "message": "bad"}
    assert guard.observe(error) is None
    assert guard.observe({"status": "ok"}) is None
    assert guard.observe(error) is None
    assert not guard.disabled
    assert guard.observe(error)["status"] == "error"
    assert guard.disabled
    assert guard.reject_if_disabled()["status"] == "error"
    assert guard.observe({"status": "ok"}) is None
    assert guard.disabled
    assert not other.disabled


def test_engine_remains_strict():
    canvas = Canvas()
    result = CanvasTools(canvas).draw_batch(
        [op("draw_points", points=[["10", "20"]], color="#000000")]
    )
    assert result["status"] == "error"
    assert canvas.revision == 0
