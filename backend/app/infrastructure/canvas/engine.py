"""Deterministic, run-local drawing engine backed by Pillow."""

import re
from collections.abc import Callable
from io import BytesIO
from threading import RLock

from PIL import Image, ImageDraw

CANVAS_WIDTH = 200
CANVAS_HEIGHT = 200
MAX_LINE_WIDTH = 200
MAX_POLYGON_POINTS = 100
RGB = tuple[int, int, int]
Box = tuple[int, int, int, int]
Point = tuple[int, int]


class CanvasValidationError(ValueError):
    """Invalid drawing arguments; the canvas remains unchanged."""


def _integer(name: str, value: int, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise CanvasValidationError(f"{name} must be an integer in {minimum}..{maximum}.")
    return value


def _color(value: str) -> RGB:
    if not isinstance(value, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
        raise CanvasValidationError("Color must be a #RRGGBB hex string.")
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def _point(x: int, y: int) -> Point:
    return _integer("x", x, 0, CANVAS_WIDTH - 1), _integer("y", y, 0, CANVAS_HEIGHT - 1)


def _box(x1: int, y1: int, x2: int, y2: int) -> Box:
    left, top = _point(x1, y1)
    right, bottom = _point(x2, y2)
    if left > right or top > bottom:
        raise CanvasValidationError("Bounding box requires x1 <= x2 and y1 <= y2.")
    return left, top, right, bottom


class Canvas:
    """A fixed-size 200x200 RGB image owned by a single painting run.

    Successful operations increment a revision. Readers get immutable PNG bytes,
    not a mutable Pillow image. Copy-on-write makes failed operations atomic.
    """

    def __init__(self) -> None:
        self._image = Image.new("RGB", (CANVAS_WIDTH, CANVAS_HEIGHT), (255, 255, 255))
        self._revision = 0
        self._lock = RLock()

    @property
    def revision(self) -> int:
        with self._lock:
            return self._revision

    def png_bytes(self) -> bytes:
        """Encode a consistent RGB PNG snapshot without changing the canvas."""
        with self._lock, BytesIO() as buffer:
            self._image.save(buffer, format="PNG")
            return buffer.getvalue()

    def _apply(self, operation: Callable[[Image.Image], None]) -> int:
        with self._lock:
            candidate = self._image.copy()
            operation(candidate)
            self._image = candidate
            self._revision += 1
            return self._revision

    def fill_background(self, color: str) -> int:
        rgb = _color(color)
        return self._apply(lambda image: image.paste(rgb, (0, 0, CANVAS_WIDTH, CANVAS_HEIGHT)))

    def draw_line(self, x1: int, y1: int, x2: int, y2: int, color: str, width: int = 1) -> int:
        start, end = _point(x1, y1), _point(x2, y2)
        rgb = _color(color)
        _integer("width", width, 1, MAX_LINE_WIDTH)
        return self._apply(lambda image: ImageDraw.Draw(image).line((start, end), rgb, width))

    def draw_rectangle(self, x1: int, y1: int, x2: int, y2: int, color: str) -> int:
        bounds, rgb = _box(x1, y1, x2, y2), _color(color)
        return self._apply(lambda image: ImageDraw.Draw(image).rectangle(bounds, fill=rgb))

    def draw_ellipse(self, x1: int, y1: int, x2: int, y2: int, color: str) -> int:
        bounds, rgb = _box(x1, y1, x2, y2), _color(color)
        return self._apply(lambda image: ImageDraw.Draw(image).ellipse(bounds, fill=rgb))

    def draw_polygon(self, points: list[list[int]], color: str) -> int:
        if not isinstance(points, list) or not 3 <= len(points) <= MAX_POLYGON_POINTS:
            raise CanvasValidationError("Polygon requires 3..100 points.")
        vertices = []
        for point in points:
            if not isinstance(point, list) or len(point) != 2:
                raise CanvasValidationError("Each polygon point must be [x, y].")
            vertices.append(_point(point[0], point[1]))
        if len(set(vertices)) < 3:
            raise CanvasValidationError("Polygon requires at least three distinct points.")
        rgb = _color(color)
        return self._apply(lambda image: ImageDraw.Draw(image).polygon(vertices, fill=rgb))

    def draw_gradient(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        start_color: str,
        end_color: str,
        direction: str,
    ) -> int:
        left, top, right, bottom = _box(x1, y1, x2, y2)
        start, end = _color(start_color), _color(end_color)
        if direction not in ("horizontal", "vertical"):
            raise CanvasValidationError("Direction must be horizontal or vertical.")
        horizontal = direction == "horizontal"
        span = right - left if horizontal else bottom - top

        def paint(image: Image.Image) -> None:
            draw = ImageDraw.Draw(image)
            for i in range(span + 1):
                # Exact endpoints; round halves up with integer arithmetic.
                rgb = (
                    start
                    if span == 0
                    else tuple(
                        (2 * (a * (span - i) + b * i) + span) // (2 * span)
                        for a, b in zip(start, end, strict=True)
                    )
                )
                if horizontal:
                    draw.line((left + i, top, left + i, bottom), fill=rgb)
                else:
                    draw.line((left, top + i, right, top + i), fill=rgb)

        return self._apply(paint)
