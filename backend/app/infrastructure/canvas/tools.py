"""Typed, JSON-friendly drawing functions bound to one canvas instance."""

from collections.abc import Callable
from typing import Any

from app.infrastructure.canvas.engine import DRAWING_NAMES, Canvas
from app.infrastructure.canvas.validation import CanvasValidationError

ToolResult = dict[str, str | int]


class CanvasTools:
    """Expose only allowlisted drawing primitives to the future Painter agent."""

    def __init__(self, canvas: Canvas) -> None:
        self._canvas = canvas

    @staticmethod
    def _invoke(operation: Callable[..., int], *args: object) -> ToolResult:
        try:
            revision = operation(*args)
        except CanvasValidationError as exc:
            return {"status": "error", "message": str(exc)}
        return {"status": "ok", "revision": revision}

    def functions(self) -> list[Callable[..., ToolResult]]:
        """Return fourteen primitives and one atomic batch function."""
        return [getattr(self, name) for name in (*DRAWING_NAMES, "draw_batch")]

    def fill_background(self, color: str, opacity: float = 1.0) -> ToolResult:
        """Fill all 200x200 pixels with #RRGGBB; opacity 0..1."""
        return self._invoke(self._canvas.fill_background, color, opacity)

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
    ) -> ToolResult:
        """Draw a line between 0..199 coordinates; width 1..200, optional opacity and anti-aliasing."""
        return self._invoke(
            self._canvas.draw_line, x1, y1, x2, y2, color, width, opacity, anti_alias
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
    ) -> ToolResult:
        """Fill an inclusive rectangle box; optional outline, opacity, anti-aliasing and counterclockwise rotation."""
        return self._invoke(
            self._canvas.draw_rectangle,
            x1,
            y1,
            x2,
            y2,
            color,
            opacity,
            anti_alias,
            outline_color,
            outline_width,
            rotation,
        )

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
    ) -> ToolResult:
        """Fill an inclusive ellipse box; optional outline, opacity, anti-aliasing and counterclockwise rotation."""
        return self._invoke(
            self._canvas.draw_ellipse,
            x1,
            y1,
            x2,
            y2,
            color,
            opacity,
            anti_alias,
            outline_color,
            outline_width,
            rotation,
        )

    def draw_polygon(
        self,
        points: list[list[int]],
        color: str,
        opacity: float = 1.0,
        anti_alias: bool = False,
        outline_color: str = "",
        outline_width: int = 1,
        rotation: float = 0.0,
    ) -> ToolResult:
        """Fill a polygon with 3..100 [x,y] points in 0..199; optional outline and rotation."""
        return self._invoke(
            self._canvas.draw_polygon,
            points,
            color,
            opacity,
            anti_alias,
            outline_color,
            outline_width,
            rotation,
        )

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
    ) -> ToolResult:
        """Fill an inclusive box with a horizontal or vertical RGB gradient."""
        return self._invoke(
            self._canvas.draw_gradient, x1, y1, x2, y2, start_color, end_color, direction, opacity
        )

    def draw_polyline(
        self,
        points: list[list[int]],
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> ToolResult:
        """Draw connected line segments through 2..100 [x,y] points inside 0..199."""
        return self._invoke(self._canvas.draw_polyline, points, color, width, opacity, anti_alias)

    def draw_bezier_curve(
        self,
        points: list[list[int]],
        color: str,
        width: int = 1,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> ToolResult:
        """Draw a cubic Bezier curve with exactly four [x,y] control points."""
        return self._invoke(
            self._canvas.draw_bezier_curve, points, color, width, opacity, anti_alias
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
    ) -> ToolResult:
        """Elliptical arc clockwise from right; 0..180 is lower/U-shaped.

        Use 180..360 for the upper/∩-shaped half. The interior stays unfilled.
        """
        return self._invoke(
            self._canvas.draw_arc,
            x1,
            y1,
            x2,
            y2,
            start_angle,
            end_angle,
            color,
            width,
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
    ) -> ToolResult:
        """Circular gradient radius 1..200; opacity is center alpha.

        end_opacity defaults to 1.0. For fading light, explicitly use end_opacity=0.0
        and low center opacity. A default opaque edge can hide earlier layers.
        Outside unchanged.
        """
        return self._invoke(
            self._canvas.draw_radial_gradient,
            x,
            y,
            radius,
            start_color,
            end_color,
            opacity,
            end_opacity,
        )

    def draw_soft_brush(
        self,
        points: list[list[int]],
        color: str,
        radius: int = 8,
        opacity: float = 1.0,
        hardness: float = 0.0,
    ) -> ToolResult:
        """Paint a continuous soft path through 1..100 points; radius 1..50, hardness/opacity 0..1."""
        return self._invoke(self._canvas.draw_soft_brush, points, color, radius, opacity, hardness)

    def draw_points(
        self,
        points: list[list[int]],
        color: str,
        radius: int = 0,
        opacity: float = 1.0,
        anti_alias: bool = False,
    ) -> ToolResult:
        """Draw 1..500 dots; radius 0..20 (zero is one pixel)."""
        return self._invoke(self._canvas.draw_points, points, color, radius, opacity, anti_alias)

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
    ) -> ToolResult:
        """Fill a rounded rectangle; radius up to half shorter side, optional outline and rotation."""
        return self._invoke(
            self._canvas.draw_rounded_rectangle,
            x1,
            y1,
            x2,
            y2,
            color,
            radius,
            opacity,
            anti_alias,
            outline_color,
            outline_width,
            rotation,
        )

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
    ) -> ToolResult:
        """Fill a box with dots, horizontal, vertical, crosshatch or noise; spacing 2..40, size 1..spacing, seed 0..2^32-1."""
        return self._invoke(
            self._canvas.draw_pattern, x1, y1, x2, y2, color, pattern, spacing, size, seed, opacity
        )

    def draw_batch(self, operations: list[dict[str, Any]]) -> ToolResult:
        """Apply 1..20 operations atomically: each has tool and arguments; no nested batches."""
        return self._invoke(self._canvas.draw_batch, operations)
