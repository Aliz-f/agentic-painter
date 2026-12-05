from io import BytesIO

import pytest
from PIL import Image

from app.infrastructure.canvas import Canvas, CanvasTools

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)


def rendered(canvas):
    with Image.open(BytesIO(canvas.png_bytes())) as image:
        assert image.size == (200, 200)
        assert image.mode == "RGB"
        return image.copy()


def test_opacity_blends_once_and_zero_preserves_pixels():
    canvas = Canvas()
    canvas.fill_background("#000000")
    canvas.draw_rectangle(10, 10, 50, 50, "#FF0000", opacity=0.5)
    assert rendered(canvas).getpixel((20, 20)) == (128, 0, 0)
    before = canvas.png_bytes()
    canvas.draw_ellipse(0, 0, 100, 100, "#FFFFFF", opacity=0)
    assert canvas.png_bytes() == before


@pytest.mark.parametrize("name", ["draw_rectangle", "draw_ellipse", "draw_rounded_rectangle"])
def test_outline_and_fill(name):
    canvas = Canvas()
    getattr(canvas, name)(20, 20, 80, 80, "#FF0000", outline_color="#0000FF", outline_width=3)
    image = rendered(canvas)
    assert image.getpixel((50, 20)) == BLUE
    assert image.getpixel((50, 50)) == RED


def test_polygon_outline():
    canvas = Canvas()
    canvas.draw_polygon(
        [[10, 10], [50, 10], [10, 50]], "#FF0000", outline_color="#0000FF", outline_width=2
    )
    image = rendered(canvas)
    assert image.getpixel((20, 10)) == BLUE
    assert image.getpixel((20, 20)) == RED


def test_antialias_adds_intermediate_edge_colors():
    canvas = Canvas()
    canvas.draw_ellipse(20, 20, 80, 80, "#000000", anti_alias=True)
    image = rendered(canvas)
    assert image.getpixel((50, 50)) == BLACK
    assert any(0 < value < 255 for value in image.getchannel("R").tobytes())
    assert image.getpixel((0, 0)) == WHITE


def test_rotation_changes_orientation_around_center():
    canvas = Canvas()
    canvas.draw_rectangle(30, 45, 70, 55, "#000000", rotation=90)
    image = rendered(canvas)
    assert image.getpixel((50, 35)) == BLACK
    assert image.getpixel((35, 50)) == WHITE
    assert image.getpixel((50, 50)) == BLACK


def test_polyline_connects_vertices():
    canvas = Canvas()
    canvas.draw_polyline([[10, 10], [30, 10], [30, 30]], "#000000")
    image = rendered(canvas)
    assert image.getpixel((20, 10)) == BLACK
    assert image.getpixel((30, 20)) == BLACK
    assert image.getpixel((20, 20)) == WHITE


def test_bezier_uses_start_end_and_curved_midpoint():
    canvas = Canvas()
    canvas.draw_bezier_curve([[10, 10], [10, 50], [50, 50], [50, 10]], "#000000", width=3)
    image = rendered(canvas)
    for point in [(10, 10), (50, 10), (30, 40)]:
        assert image.getpixel(point) == BLACK
    assert image.getpixel((30, 10)) == WHITE


def test_arc_clockwise_quarter():
    canvas = Canvas()
    canvas.draw_arc(20, 20, 60, 60, 0, 90, "#000000", width=2)
    image = rendered(canvas)
    assert image.getpixel((60, 40)) == BLACK
    assert image.getpixel((40, 60)) == BLACK
    assert image.getpixel((20, 40)) == WHITE


def test_radial_gradient_center_midpoint_edge_and_outside():
    canvas = Canvas()
    canvas.draw_radial_gradient(50, 50, 10, "#FF0000", "#0000FF")
    image = rendered(canvas)
    assert image.getpixel((50, 50)) == RED
    assert image.getpixel((55, 50)) == (128, 0, 128)
    assert image.getpixel((60, 50)) == BLUE
    assert image.getpixel((61, 50)) == WHITE


def test_radial_gradient_fades_into_existing_background():
    canvas = Canvas()
    canvas.fill_background("#000000")
    canvas.draw_radial_gradient(50, 50, 10, "#FFFFFF", "#FFFFFF", end_opacity=0)
    image = rendered(canvas)
    assert image.getpixel((50, 50)) == WHITE
    assert image.getpixel((55, 50)) == (128, 128, 128)
    assert image.getpixel((60, 50)) == BLACK


def test_soft_brush_continuous_path_and_falloff():
    canvas = Canvas()
    canvas.fill_background("#000000")
    canvas.draw_soft_brush([[20, 20], [40, 20], [60, 20]], "#FFFFFF", radius=10, opacity=0.5)
    image = rendered(canvas)
    assert image.getpixel((30, 20)) == (128, 128, 128)
    assert image.getpixel((40, 20)) == (128, 128, 128)
    assert image.getpixel((40, 25)) == (64, 64, 64)
    assert image.getpixel((40, 30)) == BLACK


def test_hard_brush_and_edge_clipping():
    canvas = Canvas()
    canvas.draw_soft_brush([[0, 0]], "#000000", radius=5, hardness=1)
    image = rendered(canvas)
    assert image.getpixel((0, 0)) == BLACK
    assert image.getpixel((3, 0)) == BLACK
    assert image.getpixel((6, 0)) == WHITE


def test_points_zero_radius_and_canvas_edges():
    canvas = Canvas()
    canvas.draw_points([[0, 0], [199, 199]], "#000000")
    image = rendered(canvas)
    assert image.getpixel((0, 0)) == BLACK
    assert image.getpixel((199, 199)) == BLACK
    assert image.getpixel((1, 0)) == WHITE


def test_rounded_rectangle_corner_is_clear():
    canvas = Canvas()
    canvas.draw_rounded_rectangle(20, 20, 80, 80, "#000000", radius=12)
    image = rendered(canvas)
    assert image.getpixel((20, 20)) == WHITE
    assert image.getpixel((50, 50)) == BLACK


@pytest.mark.parametrize("pattern", ["dots", "horizontal", "vertical", "crosshatch", "noise"])
def test_pattern_is_clipped_and_nonempty(pattern):
    canvas = Canvas()
    canvas.draw_pattern(10, 10, 30, 30, "#000000", pattern, spacing=4, size=2, seed=7)
    image = rendered(canvas)
    assert image.crop((10, 10, 31, 31)).getextrema()[0] == (0, 255)
    assert image.getpixel((9, 10)) == WHITE
    assert image.getpixel((31, 30)) == WHITE


def test_seeded_noise_is_reproducible():
    first, second, third = Canvas(), Canvas(), Canvas()
    for canvas, seed in [(first, 7), (second, 7), (third, 8)]:
        canvas.draw_pattern(0, 0, 199, 199, "#000000", "noise", seed=seed)
    assert first.png_bytes() == second.png_bytes()
    assert first.png_bytes() != third.png_bytes()


def operation(tool, **arguments):
    return {"tool": tool, "arguments": arguments}


def test_batch_matches_individual_operations_and_one_revision():
    canvas, reference = Canvas(), Canvas()
    operations = [
        operation("fill_background", color="#000000"),
        operation("draw_rectangle", x1=5, y1=5, x2=30, y2=30, color="#FF0000"),
        operation("draw_points", points=[[10, 10]], color="#0000FF"),
    ]
    assert CanvasTools(canvas).draw_batch(operations) == {"status": "ok", "revision": 1}
    reference.fill_background("#000000")
    reference.draw_rectangle(5, 5, 30, 30, "#FF0000")
    reference.draw_points([[10, 10]], "#0000FF")
    assert canvas.png_bytes() == reference.png_bytes()
    assert rendered(canvas).getpixel((10, 10)) == BLUE


@pytest.mark.parametrize(
    "bad",
    [
        operation("draw_batch", operations=[]),
        operation("png_bytes"),
        operation("_apply"),
        operation("draw_points", points=[[200, 0]], color="#000000"),
        operation("draw_rectangle", color="#000000"),
        operation("fill_background", color="#000000", extra=3),
        {"tool": "fill_background", "arguments": []},
        {"tool": [], "arguments": {}},
        {"tool": "fill_background"},
    ],
)
def test_batch_rolls_back_even_after_valid_operation(bad):
    canvas = Canvas()
    canvas.fill_background("#FF0000")
    before = canvas.png_bytes()
    result = CanvasTools(canvas).draw_batch([operation("fill_background", color="#000000"), bad])
    assert result["status"] == "error"
    assert "Operation 2" in result["message"]
    assert canvas.png_bytes() == before
    assert canvas.revision == 1


@pytest.mark.parametrize(
    "operations", [[], [operation("fill_background", color="#000000")] * 21, None]
)
def test_batch_limit_and_malformed_payload(operations):
    canvas = Canvas()
    assert CanvasTools(canvas).draw_batch(operations)["status"] == "error"
    assert canvas.revision == 0


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("fill_background", {"color": "#000000", "opacity": float("nan")}),
        ("fill_background", {"color": "#000000", "opacity": True}),
        ("draw_line", {"x1": 0, "y1": 0, "x2": 1, "y2": 1, "color": "#000000", "anti_alias": 1}),
        (
            "draw_rectangle",
            {"x1": 0, "y1": 0, "x2": 10, "y2": 10, "color": "#000000", "rotation": 181},
        ),
        (
            "draw_ellipse",
            {"x1": 0, "y1": 0, "x2": 10, "y2": 10, "color": "#000000", "outline_color": "bad"},
        ),
        ("draw_polyline", {"points": [[0, 0]], "color": "#000000"}),
        ("draw_bezier_curve", {"points": [[0, 0]] * 3, "color": "#000000"}),
        (
            "draw_arc",
            {
                "x1": 0,
                "y1": 0,
                "x2": 10,
                "y2": 10,
                "start_angle": 45,
                "end_angle": 45,
                "color": "#000000",
            },
        ),
        (
            "draw_radial_gradient",
            {"x": 0, "y": 0, "radius": 0, "start_color": "#000000", "end_color": "#FFFFFF"},
        ),
        ("draw_soft_brush", {"points": [[0, 0]], "color": "#000000", "hardness": 2}),
        ("draw_points", {"points": [[0, 0]] * 501, "color": "#000000"}),
        (
            "draw_rounded_rectangle",
            {"x1": 0, "y1": 0, "x2": 10, "y2": 10, "color": "#000000", "radius": 20},
        ),
        (
            "draw_pattern",
            {"x1": 0, "y1": 0, "x2": 10, "y2": 10, "color": "#000000", "pattern": "invalid"},
        ),
        (
            "draw_pattern",
            {
                "x1": 0,
                "y1": 0,
                "x2": 10,
                "y2": 10,
                "color": "#000000",
                "pattern": "dots",
                "spacing": 2,
                "size": 3,
            },
        ),
    ],
)
def test_advanced_errors_leave_canvas_unchanged(name, arguments):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = getattr(CanvasTools(canvas), name)(**arguments)
    assert result["status"] == "error"
    assert canvas.png_bytes() == before
    assert canvas.revision == 0
