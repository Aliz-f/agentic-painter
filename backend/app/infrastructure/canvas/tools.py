"""Typed, JSON-friendly drawing functions bound to one canvas instance."""

from collections.abc import Callable

from app.infrastructure.canvas.engine import Canvas, CanvasValidationError

ToolResult = dict[str, str | int]


class CanvasTools:
    """Expose only drawing primitives to the future Painter agent."""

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
        """Return the six bound functions suitable for ADK tool registration."""
        return [
            self.fill_background,
            self.draw_line,
            self.draw_rectangle,
            self.draw_ellipse,
            self.draw_polygon,
            self.draw_gradient,
        ]

    def fill_background(self, color: str) -> ToolResult:
        """Fill all 200x200 pixels with a #RRGGBB color."""
        return self._invoke(self._canvas.fill_background, color)

    def draw_line(
        self, x1: int, y1: int, x2: int, y2: int, color: str, width: int = 1
    ) -> ToolResult:
        """Draw a line between two 0..199 coordinates; width is 1..200 pixels."""
        return self._invoke(self._canvas.draw_line, x1, y1, x2, y2, color, width)

    def draw_rectangle(self, x1: int, y1: int, x2: int, y2: int, color: str) -> ToolResult:
        """Fill an inclusive rectangle from top-left to bottom-right using #RRGGBB."""
        return self._invoke(self._canvas.draw_rectangle, x1, y1, x2, y2, color)

    def draw_ellipse(self, x1: int, y1: int, x2: int, y2: int, color: str) -> ToolResult:
        """Fill an ellipse inside an inclusive bounding box using #RRGGBB."""
        return self._invoke(self._canvas.draw_ellipse, x1, y1, x2, y2, color)

    def draw_polygon(self, points: list[list[int]], color: str) -> ToolResult:
        """Fill a polygon with 3..100 [x,y] points in 0..199 and a #RRGGBB color."""
        return self._invoke(self._canvas.draw_polygon, points, color)

    def draw_gradient(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        start_color: str,
        end_color: str,
        direction: str,
    ) -> ToolResult:
        """Fill an inclusive rectangle with a horizontal or vertical RGB gradient."""
        return self._invoke(
            self._canvas.draw_gradient, x1, y1, x2, y2, start_color, end_color, direction
        )
