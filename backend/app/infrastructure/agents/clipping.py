"""Bounded geometric recovery for model-generated edge-crossing shapes."""

from fractions import Fraction

from app.infrastructure.canvas.validation import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    MAX_POLYGON_POINTS,
)

# A narrow allowance for shapes intentionally crossing an image edge, not general clamping.
MAX_EDGE_OVERRUN = 32


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _area2(points):
    return sum(
        a[0] * b[1] - a[1] * b[0] for a, b in zip(points, points[1:] + points[:1], strict=True)
    )


def _convex(points):
    area = _area2(points)
    if not area or len(set(map(tuple, points))) != len(points):
        return False
    # All vertices must lie on the interior side of every directed edge.
    return all(
        _cross(a, b, p) * area >= 0
        for a, b in zip(points, points[1:] + points[:1], strict=True)
        for p in points
    )


def _clip_edge(points, axis, bound, keep_greater):
    def inside(p):
        return p[axis] >= bound if keep_greater else p[axis] <= bound

    output = []
    if not points:
        return output
    previous = points[-1]
    for current in points:
        if inside(previous) != inside(current):
            t = (bound - previous[axis]) / (current[axis] - previous[axis])
            output.append(tuple(previous[i] + t * (current[i] - previous[i]) for i in range(2)))
        if inside(current):
            output.append(current)
        previous = current
    return output


def clip_polygon(arguments, *, prefix="", corrections=None):
    """Clip a modestly overflowing, unrotated, unoutlined convex fill at image edges.

    Preserve strict engine coordinates. Never guess malformed vertices or clip an
    outlined/rotated/concave polygon, whose intended geometry may be ambiguous.
    """
    points = arguments["points"]
    if not 3 <= len(points) <= MAX_POLYGON_POINTS or any(len(p) != 2 for p in points):
        raise ValueError(f"{prefix}points requires 3..100 [x,y] pairs.")
    xmax, ymax = CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1
    if all(0 <= x <= xmax and 0 <= y <= ymax for x, y in points):
        return arguments
    if any(
        not -MAX_EDGE_OVERRUN <= x <= xmax + MAX_EDGE_OVERRUN
        or not -MAX_EDGE_OVERRUN <= y <= ymax + MAX_EDGE_OVERRUN
        for x, y in points
    ):
        raise ValueError(f"{prefix}points exceeds the 32-pixel polygon clipping allowance.")
    if arguments.get("rotation", 0) != 0 or arguments.get("outline_color", ""):
        raise ValueError(f"{prefix}points: keep outlined or rotated polygons inside 0..199.")
    vertices = points[:-1] if points[0] == points[-1] else points
    if len(vertices) < 3 or not _convex(vertices):
        raise ValueError(f"{prefix}points: only convex filled polygons can be edge-clipped.")
    clipped = [tuple(Fraction(value) for value in p) for p in vertices]
    for axis, bound, keep_greater in (
        (0, 0, True),
        (0, xmax, False),
        (1, 0, True),
        (1, ymax, False),
    ):
        clipped = _clip_edge(clipped, axis, bound, keep_greater)
    rounded = []
    for p in clipped:
        vertex = [round(value) for value in p]
        if not rounded or rounded[-1] != vertex:
            rounded.append(vertex)
    if rounded and rounded[0] == rounded[-1]:
        rounded.pop()
    if not 3 <= len(rounded) <= MAX_POLYGON_POINTS or not _area2(rounded):
        raise ValueError(f"{prefix}points: polygon has no drawable clipped area.")
    if corrections is not None:
        corrections.append(f"{prefix}points: geometrically clipped polygon to canvas")
    return {**arguments, "points": rounded}


def _inside(point):
    return 0 <= point[0] < CANVAS_WIDTH and 0 <= point[1] < CANVAS_HEIGHT


def _terminal_intersection(inside, outside):
    """First rectangle intersection along the ray from an inside vertex."""
    bounds = (CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1)
    t = Fraction(1)
    for axis, bound in enumerate(bounds):
        if outside[axis] < 0:
            t = min(t, Fraction(-inside[axis], outside[axis] - inside[axis]))
        elif outside[axis] > bound:
            t = min(t, Fraction(bound - inside[axis], outside[axis] - inside[axis]))
    return [round(inside[axis] + t * (outside[axis] - inside[axis])) for axis in range(2)]


def clip_polyline(arguments, *, prefix="", corrections=None):
    """Clip terminal centerline segments only; never join separated visible runs.

    Keep original interior vertices. A thick stroke's clipped end cap can differ
    from rendering an unrestricted stroke; this is bounded centerline recovery.
    """
    points = arguments["points"]
    if not 2 <= len(points) <= MAX_POLYGON_POINTS or any(len(p) != 2 for p in points):
        raise ValueError(f"{prefix}points requires 2..100 [x,y] pairs.")
    if all(_inside(p) for p in points):
        return arguments
    outside = [i for i in range(1, len(points) - 1) if not _inside(points[i])]
    if outside:
        indices = ", ".join(str(i) for i in outside[:8])
        values = ", ".join(f"{i}={points[i]}" for i in outside[:4])
        raise ValueError(
            f"{prefix}points: only outside endpoints of a polyline can be clipped. "
            f"Outside interior vertex indices (zero-based): {indices}. "
            f"Offending vertices: {values}. "
            "Keep every vertex in 0..199; split re-entering paths into separate visible "
            "strokes with in-bounds boundary intersections."
        )
    far_outside = [
        i
        for i, (x, y) in enumerate(points)
        if not -MAX_EDGE_OVERRUN <= x <= CANVAS_WIDTH - 1 + MAX_EDGE_OVERRUN
        or not -MAX_EDGE_OVERRUN <= y <= CANVAS_HEIGHT - 1 + MAX_EDGE_OVERRUN
    ]
    if far_outside:
        values = ", ".join(f"{i}={points[i]}" for i in far_outside[:4])
        intersections = []
        if 0 in far_outside and len(points) > 1 and _inside(points[1]):
            intersections.append(f"0={_terminal_intersection(points[1], points[0])}")
        last = len(points) - 1
        if last in far_outside and len(points) > 1 and _inside(points[-2]):
            intersections.append(f"{last}={_terminal_intersection(points[-2], points[-1])}")
        suggestion = (
            f" Use the actual boundary intersection instead: {', '.join(intersections)}."
            if intersections
            else ""
        )
        raise ValueError(
            f"{prefix}points exceeds the 32-pixel polyline clipping allowance. "
            f"Offending vertices: {values}.{suggestion} Keep every coordinate in 0..199."
        )
    if not any(_inside(p) for p in points):
        raise ValueError(
            f"{prefix}points: only outside endpoints of a polyline can be clipped "
            "when at least one vertex is inside. Supply visible in-bounds endpoints."
        )
    clipped = [p.copy() for p in points]
    if not _inside(points[0]):
        clipped[0] = _terminal_intersection(points[1], points[0])
    if not _inside(points[-1]):
        clipped[-1] = _terminal_intersection(points[-2], points[-1])
    if len(set(map(tuple, clipped))) < 2:
        raise ValueError(f"{prefix}points: polyline has no drawable clipped segment.")
    if corrections is not None:
        corrections.append(f"{prefix}points: geometrically clipped polyline endpoints to canvas")
    return {**arguments, "points": clipped}
