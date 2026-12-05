from io import BytesIO

import pytest
from PIL import Image

from app.infrastructure.canvas import Canvas, CanvasValidationError

WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLUE = (0, 0, 255)


def rendered(canvas):
    with Image.open(BytesIO(canvas.png_bytes())) as image:
        assert image.format == "PNG"
        assert image.mode == "RGB"
        assert image.size == (200, 200)
        return image.copy()


def test_blank_canvas_is_real_rgb_png():
    canvas = Canvas()
    assert canvas.revision == 0
    assert rendered(canvas).getextrema() == ((255, 255), (255, 255), (255, 255))


def test_background_fills_every_pixel():
    canvas = Canvas()
    assert canvas.fill_background("#123aBc") == 1
    assert rendered(canvas).getextrema() == ((18, 18), (58, 58), (188, 188))


def test_line_endpoints_and_width():
    canvas = Canvas()
    canvas.draw_line(10, 10, 20, 10, "#FF0000", width=3)
    image = rendered(canvas)
    assert image.getpixel((10, 10)) == RED
    assert image.getpixel((20, 10)) == RED
    assert image.getpixel((15, 9)) == RED
    assert image.getpixel((15, 8)) == WHITE


def test_rectangle_bounds_are_inclusive():
    canvas = Canvas()
    canvas.draw_rectangle(10, 20, 30, 40, "#FF0000")
    image = rendered(canvas)
    for point in [(10, 20), (30, 40), (15, 25)]:
        assert image.getpixel(point) == RED
    assert image.getpixel((31, 40)) == WHITE


def test_ellipse_inside_box():
    canvas = Canvas()
    canvas.draw_ellipse(10, 10, 30, 30, "#0000FF")
    image = rendered(canvas)
    assert image.getpixel((20, 20)) == BLUE
    assert image.getpixel((10, 10)) == WHITE
    assert image.getpixel((31, 20)) == WHITE


def test_polygon_fill():
    canvas = Canvas()
    canvas.draw_polygon([[10, 10], [50, 10], [10, 50]], "#FF0000")
    image = rendered(canvas)
    assert image.getpixel((15, 15)) == RED
    assert image.getpixel((50, 50)) == WHITE


@pytest.mark.parametrize(
    ("direction", "first", "middle", "last"),
    [
        ("horizontal", (10, 10), (11, 10), (12, 10)),
        ("vertical", (10, 10), (10, 11), (10, 12)),
    ],
)
def test_gradient_exact_endpoints_and_midpoint(direction, first, middle, last):
    canvas = Canvas()
    canvas.draw_gradient(10, 10, 12, 12, "#FF0000", "#0000FF", direction)
    image = rendered(canvas)
    assert image.getpixel(first) == RED
    assert image.getpixel(middle) == (128, 0, 128)
    assert image.getpixel(last) == BLUE
    assert image.getpixel((9, 10)) == WHITE


def test_one_pixel_gradient_uses_start_color():
    canvas = Canvas()
    canvas.draw_gradient(199, 199, 199, 199, "#FF0000", "#0000FF", "horizontal")
    assert rendered(canvas).getpixel((199, 199)) == RED


def test_persistent_canvas_and_immutable_png_snapshots():
    canvas = Canvas()
    assert canvas.draw_rectangle(0, 0, 10, 10, "#FF0000") == 1
    first_png = canvas.png_bytes()
    assert canvas.draw_ellipse(100, 100, 120, 120, "#0000FF") == 2
    image = rendered(canvas)
    assert image.getpixel((0, 0)) == RED
    assert image.getpixel((110, 110)) == BLUE
    with Image.open(BytesIO(first_png)) as original:
        assert original.getpixel((110, 110)) == WHITE
    assert canvas.png_bytes() == canvas.png_bytes()
    assert canvas.revision == 2


def test_canvases_are_isolated():
    first, second = Canvas(), Canvas()
    first.fill_background("#FF0000")
    assert rendered(second).getpixel((0, 0)) == WHITE
    assert second.revision == 0


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("fill_background", ("red",)),
        ("fill_background", ("#123",)),
        ("fill_background", ("#GG0000",)),
        ("fill_background", (None,)),
        ("draw_line", (-1, 0, 10, 10, "#FF0000", 1)),
        ("draw_line", (0, 0, 200, 10, "#FF0000", 1)),
        ("draw_line", (True, 0, 10, 10, "#FF0000", 1)),
        ("draw_line", (0.5, 0, 10, 10, "#FF0000", 1)),
        ("draw_line", (0, 0, 10, 10, "#FF0000", 0)),
        ("draw_line", (0, 0, 10, 10, "#FF0000", 201)),
        ("draw_line", (0, 0, 10, 10, "#FF0000", True)),
        ("draw_rectangle", (20, 0, 10, 10, "#FF0000")),
        ("draw_ellipse", (0, 20, 10, 10, "#FF0000")),
        ("draw_polygon", ([[1, 1], [2, 2]], "#FF0000")),
        ("draw_polygon", ([[1, 1], [2, 2], [1, 1]], "#FF0000")),
        ("draw_polygon", ([[1, 1], [2, 2], [3, 200]], "#FF0000")),
        ("draw_polygon", ([[1, 1], [2, 2], [3]], "#FF0000")),
        ("draw_polygon", ([[1, 1]] * 101, "#FF0000")),
        ("draw_polygon", ("not-a-list", "#FF0000")),
        ("draw_gradient", (0, 0, 10, 10, "#FF0000", "#0000FF", "diagonal")),
        ("draw_gradient", (0, 0, 10, 10, "#FF0000", "blue", "vertical")),
    ],
)
def test_invalid_arguments_are_atomic(method, args):
    canvas = Canvas()
    canvas.draw_rectangle(0, 0, 10, 10, "#0000FF")
    before = canvas.png_bytes()
    with pytest.raises(CanvasValidationError):
        getattr(canvas, method)(*args)
    assert canvas.png_bytes() == before
    assert canvas.revision == 1
