"""Deterministic run-local drawing engine backed by Pillow."""

import inspect
from collections.abc import Callable
from io import BytesIO
from threading import RLock
from typing import Any

from PIL import Image

from app.infrastructure.canvas import effects as e
from app.infrastructure.canvas import geometry as g
from app.infrastructure.canvas import validation as v
from app.infrastructure.canvas.rendering import DrawOperation, overlay
from app.infrastructure.canvas.validation import CanvasValidationError

DRAWING_NAMES = (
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
)


class Canvas:
    """A fixed-size 200x200 RGB image owned by a single painting run."""

    def __init__(self) -> None:
        self._image = Image.new("RGB", (v.CANVAS_WIDTH, v.CANVAS_HEIGHT), (255, 255, 255))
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

    def fork(self) -> "Canvas":
        """Return an independent copy for non-mutating previews."""
        with self._lock:
            staged = Canvas()
            staged._image = self._image.copy()
            staged._revision = self._revision
            return staged

    def _apply(self, operation: Callable[[Image.Image], None]) -> int:
        with self._lock:
            candidate = self._image.copy()
            operation(candidate)
            self._image = candidate
            self._revision += 1
            return self._revision

    def _render(
        self,
        draw: DrawOperation,
        opacity: float,
        anti_alias: bool = False,
        rotation: float = 0,
        center: tuple[float, float] | None = None,
    ) -> int:
        return self._apply(
            lambda image: overlay(image, draw, opacity, anti_alias, rotation, center)
        )

    def fill_background(self, color: str, opacity: float = 1.0) -> int:
        """Fill all 200x200 pixels with #RRGGBB; opacity 0..1."""
        rgb = v.color(color)
        return self._render(lambda draw, scale: draw.rectangle((0, 0, 199, 199), fill=rgb), opacity)

    def draw_line(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> int:
        """Draw a line between 0..199 coordinates; width 1..200, optional opacity and anti-aliasing."""
        vertices = [v.point(x1, y1), v.point(x2, y2)]
        return self._render(
            g.line_shape(vertices, v.color(color), v.integer("width", width, 1, 200)),
            opacity,
            anti_alias,
        )

    def draw_rectangle(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str,
        opacity: float = 1.0,
        anti_alias: bool = False,
        outline_color: str = "",
        outline_width: int = 1,
        rotation: float = 0.0,
    ) -> int:
        """Fill an inclusive rectangle box; optional outline, opacity, anti-aliasing and counterclockwise rotation."""
        bounds = v.box(x1, y1, x2, y2)
        draw = g.filled_shape(
            "rectangle",
            bounds,
            v.color(color),
            v.outline(outline_color, outline_width),
            outline_width,
        )
        return self._render(draw, opacity, anti_alias, rotation, g.box_center(bounds))

    def draw_ellipse(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str,
        opacity: float = 1.0,
        anti_alias: bool = False,
        outline_color: str = "",
        outline_width: int = 1,
        rotation: float = 0.0,
    ) -> int:
        """Fill an inclusive ellipse box; optional outline, opacity, anti-aliasing and counterclockwise rotation."""
        bounds = v.box(x1, y1, x2, y2)
        draw = g.filled_shape(
            "ellipse",
            bounds,
            v.color(color),
            v.outline(outline_color, outline_width),
            outline_width,
        )
        return self._render(draw, opacity, anti_alias, rotation, g.box_center(bounds))

    def draw_polygon(
        self,
        points: list[list[int]],
        color: str,
        opacity: float = 1.0,
        anti_alias: bool = False,
        outline_color: str = "",
        outline_width: int = 1,
        rotation: float = 0.0,
    ) -> int:
        """Fill a polygon with 3..100 [x,y] points, at least three distinct; optional outline and rotation."""
        vertices = v.points(points, 3)
        if len(set(vertices)) < 3:
            raise CanvasValidationError("Polygon requires at least three distinct points.")
        draw = g.polygon_shape(
            vertices, v.color(color), v.outline(outline_color, outline_width), outline_width
        )
        return self._render(draw, opacity, anti_alias, rotation, g.vertices_center(vertices))

    def draw_gradient(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        start_color: str,
        end_color: str,
        direction: str,
        opacity: float = 1.0,
    ) -> int:
        """Fill an inclusive box with a horizontal or vertical RGB gradient."""
        bounds = v.box(x1, y1, x2, y2)
        start, end = v.color(start_color), v.color(end_color)
        if direction not in ("horizontal", "vertical"):
            raise CanvasValidationError("Direction must be horizontal or vertical.")
        alpha = v.number("opacity", opacity, 0, 1)
        return self._apply(
            lambda image: e.linear_gradient(
                image, bounds, start, end, direction == "horizontal", alpha
            )
        )

    def draw_polyline(
        self,
        points: list[list[int]],
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> int:
        """Draw connected line segments through 2..100 [x,y] points."""
        vertices = v.points(points, 2)
        return self._render(
            g.line_shape(vertices, v.color(color), v.integer("width", width, 1, 200)),
            opacity,
            anti_alias,
        )

    def draw_bezier_curve(
        self,
        points: list[list[int]],
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> int:
        """Draw a cubic Bezier curve with exactly four [x,y] control points."""
        vertices = g.bezier_points(v.points(points, 4, 4))
        return self._render(
            g.line_shape(vertices, v.color(color), v.integer("width", width, 1, 200)),
            opacity,
            anti_alias,
        )

    def draw_arc(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        start_angle: float,
        end_angle: float,
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> int:
        """Draw an elliptical arc clockwise from the right; 0..180 is U-shaped, 180..360 is ∩-shaped."""
        bounds = v.box(x1, y1, x2, y2)
        start, end = (
            v.number("start_angle", start_angle, 0, 360),
            v.number("end_angle", end_angle, 0, 360),
        )
        if start == end:
            raise CanvasValidationError("Arc angles must differ.")
        return self._render(
            g.arc_shape(bounds, start, end, v.color(color), v.integer("width", width, 1, 200)),
            opacity,
            anti_alias,
        )

    def draw_radial_gradient(
        self,
        x: int,
        y: int,
        radius: int,
        start_color: str,
        end_color: str,
        opacity: float = 1.0,
        end_opacity: float = 1.0,
    ) -> int:
        """Draw a circular gradient radius 1..200, with center and edge opacity 0..1; outside unchanged."""
        center = v.point(x, y)
        radius = v.integer("radius", radius, 1, 200)
        start, end = v.color(start_color), v.color(end_color)
        alpha, edge = v.number("opacity", opacity, 0, 1), v.number("end_opacity", end_opacity, 0, 1)
        return self._apply(
            lambda image: e.radial_gradient(image, center, radius, start, end, alpha, edge)
        )

    def draw_soft_brush(
        self,
        points: list[list[int]],
        color: str,
        radius: int = 8,
        opacity: float = 1.0,
        hardness: float = 0.0,
    ) -> int:
        """Paint a continuous soft path through 1..100 points; radius 1..50, hardness/opacity 0..1."""
        vertices, fill = v.points(points, 1), v.color(color)
        radius = v.integer("radius", radius, 1, 50)
        alpha, hardness = v.number("opacity", opacity, 0, 1), v.number("hardness", hardness, 0, 1)
        return self._apply(
            lambda image: e.soft_brush(image, vertices, radius, fill, alpha, hardness)
        )

    def draw_points(
        self,
        points: list[list[int]],
        color: str,
        radius: int = 0,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> int:
        """Draw 1..500 dots; radius 0..20 (zero is one pixel)."""
        vertices = v.points(points, 1, 500)
        return self._render(
            g.point_shape(vertices, v.color(color), v.integer("radius", radius, 0, 20)),
            opacity,
            anti_alias,
        )

    def draw_rounded_rectangle(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str,
        radius: int = 8,
        opacity: float = 1.0,
        anti_alias: bool = False,
        outline_color: str = "",
        outline_width: int = 1,
        rotation: float = 0.0,
    ) -> int:
        """Fill a rounded rectangle; radius up to half shorter side, optional outline and rotation."""
        bounds = v.box(x1, y1, x2, y2)
        radius = v.integer("radius", radius, 0, min(x2 - x1 + 1, y2 - y1 + 1) // 2)
        draw = g.filled_shape(
            "rounded_rectangle",
            bounds,
            v.color(color),
            v.outline(outline_color, outline_width),
            outline_width,
            radius,
        )
        return self._render(draw, opacity, anti_alias, rotation, g.box_center(bounds))

    def draw_pattern(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str,
        pattern: str,
        spacing: int = 8,
        size: int = 1,
        seed: int = 0,
        opacity: float = 1.0,
    ) -> int:
        """Fill a box with dots, horizontal, vertical, crosshatch or noise; spacing 2..40, size 1..spacing, seed 0..2^32-1."""
        bounds, fill = v.box(x1, y1, x2, y2), v.color(color)
        if pattern not in ("dots", "horizontal", "vertical", "crosshatch", "noise"):
            raise CanvasValidationError(
                "Pattern must be dots, horizontal, vertical, crosshatch or noise."
            )
        spacing = v.integer("spacing", spacing, 2, 40)
        size = v.integer("size", size, 1, spacing)
        seed = v.integer("seed", seed, 0, 2**32 - 1)
        alpha = v.number("opacity", opacity, 0, 1)
        return self._apply(
            lambda image: e.pattern(image, bounds, fill, pattern, spacing, size, seed, alpha)
        )

    def draw_batch(self, operations: list[dict[str, Any]]) -> int:
        """Apply 1..20 allowlisted primitives atomically, in order, as one revision."""
        if not isinstance(operations, list) or not 1 <= len(operations) <= v.MAX_BATCH_OPERATIONS:
            raise CanvasValidationError("Batch requires 1..20 operations.")
        with self._lock:
            staged = Canvas()
            staged._image = self._image.copy()
            for index, operation in enumerate(operations, start=1):
                if not isinstance(operation, dict) or set(operation) != {"tool", "arguments"}:
                    raise CanvasValidationError(f"Operation {index}: expected tool and arguments.")
                name, arguments = operation["tool"], operation["arguments"]
                if not isinstance(name, str) or name not in DRAWING_NAMES:
                    raise CanvasValidationError(f"Operation {index}: unknown or disallowed tool.")
                if not isinstance(arguments, dict) or not all(
                    isinstance(k, str) for k in arguments
                ):
                    raise CanvasValidationError(f"Operation {index}: arguments must be an object.")
                method = getattr(staged, name)
                try:
                    inspect.signature(method).bind(**arguments)
                except TypeError as exc:
                    raise CanvasValidationError(
                        f"Operation {index}: invalid argument names or count."
                    ) from exc
                try:
                    method(**arguments)
                except CanvasValidationError as exc:
                    raise CanvasValidationError(f"Operation {index}: {exc}") from exc
            self._image = staged._image
            self._revision += 1
            return self._revision
