"""Shared bounded validation for canvas operations."""

import math
import re

CANVAS_WIDTH = 200
CANVAS_HEIGHT = 200
MAX_LINE_WIDTH = 200
MAX_POLYGON_POINTS = 100
MAX_BATCH_OPERATIONS = 20
RGB = tuple[int, int, int]
Box = tuple[int, int, int, int]
Point = tuple[int, int]


class CanvasValidationError(ValueError):
    """Invalid drawing arguments; the canvas remains unchanged."""


def integer(name: str, value: int, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise CanvasValidationError(f"{name} must be an integer in {minimum}..{maximum}.")
    return value


def number(name: str, value: float, minimum: float, maximum: float) -> float:
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise CanvasValidationError(f"{name} must be a finite number in {minimum}..{maximum}.")
    if not math.isfinite(value):
        raise CanvasValidationError(f"{name} must be finite.")
    return float(value)


def boolean(name: str, value: bool) -> bool:
    if type(value) is not bool:
        raise CanvasValidationError(f"{name} must be a boolean.")
    return value


def color(value: str) -> RGB:
    if not isinstance(value, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
        raise CanvasValidationError("Color must be a #RRGGBB hex string.")
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def point(x: int, y: int) -> Point:
    return integer("x", x, 0, CANVAS_WIDTH - 1), integer("y", y, 0, CANVAS_HEIGHT - 1)


def box(x1: int, y1: int, x2: int, y2: int) -> Box:
    left, top = point(x1, y1)
    right, bottom = point(x2, y2)
    if left > right or top > bottom:
        raise CanvasValidationError("Bounding box requires x1 <= x2 and y1 <= y2.")
    return left, top, right, bottom


def points(values: list[list[int]], minimum: int, maximum: int = MAX_POLYGON_POINTS) -> list[Point]:
    if not isinstance(values, list) or not minimum <= len(values) <= maximum:
        raise CanvasValidationError(f"Expected {minimum}..{maximum} points.")
    result = []
    for value in values:
        if not isinstance(value, list) or len(value) != 2:
            raise CanvasValidationError("Each point must be [x, y].")
        result.append(point(value[0], value[1]))
    return result


def outline(value: str, width: int) -> RGB | None:
    integer("outline_width", width, 1, MAX_LINE_WIDTH)
    return None if value == "" else color(value)
