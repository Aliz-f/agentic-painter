"""Generic geometry helpers; no subject-specific drawing."""

from app.infrastructure.canvas.rendering import scaled_box, scaled_points


def box_center(bounds):
    x1, y1, x2, y2 = bounds
    return (x1 + x2) / 2, (y1 + y2) / 2


def vertices_center(vertices):
    xs, ys = zip(*vertices, strict=True)
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def filled_shape(kind, bounds, fill, border, outline_width, radius=0):
    def draw(drawer, scale):
        args = {
            "fill": fill,
            "outline": border,
            "width": outline_width * scale,
        }
        if kind == "rounded_rectangle":
            args["radius"] = radius * scale
        getattr(drawer, kind)(scaled_box(bounds, scale), **args)

    return draw


def polygon_shape(vertices, fill, border, outline_width):
    def draw(drawer, scale):
        drawer.polygon(
            scaled_points(vertices, scale), fill=fill, outline=border, width=outline_width * scale
        )

    return draw


def line_shape(vertices, fill, width):
    def draw(drawer, scale):
        drawer.line(scaled_points(vertices, scale), fill=fill, width=width * scale, joint="curve")

    return draw


def bezier_points(vertices):
    """Sample a cubic Bezier using exactly four control points."""
    p0, p1, p2, p3 = vertices
    result = []
    for i in range(201):
        t = i / 200
        u = 1 - t
        result.append(
            tuple(
                u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                for a, b, c, d in zip(p0, p1, p2, p3, strict=True)
            )
        )
    return result


def arc_shape(bounds, start, end, fill, width):
    def draw(drawer, scale):
        drawer.arc(scaled_box(bounds, scale), start, end, fill=fill, width=width * scale)

    return draw


def point_shape(vertices, fill, radius):
    def draw(drawer, scale):
        for x, y in vertices:
            if radius == 0:
                drawer.rectangle(scaled_box((x, y, x, y), scale), fill=fill)
            else:
                drawer.ellipse(
                    scaled_box((x - radius, y - radius, x + radius, y + radius), scale),
                    fill=fill,
                )

    return draw
