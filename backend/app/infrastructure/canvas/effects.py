"""Bounded deterministic pixel effects and procedural textures."""

import math
import random

from PIL import Image, ImageDraw

from app.infrastructure.canvas.rendering import composite_layer
from app.infrastructure.canvas.validation import CANVAS_HEIGHT, CANVAS_WIDTH


def linear_gradient(image, bounds, start, end, horizontal, opacity):
    left, top, right, bottom = bounds
    span = right - left if horizontal else bottom - top
    layer = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(layer)
    alpha = int(opacity * 255 + 0.5)
    for i in range(span + 1):
        rgb = (
            start
            if span == 0
            else tuple(
                (2 * (a * (span - i) + b * i) + span) // (2 * span)
                for a, b in zip(start, end, strict=True)
            )
        )
        if horizontal:
            draw.line((left + i, top, left + i, bottom), fill=(*rgb, alpha))
        else:
            draw.line((left, top + i, right, top + i), fill=(*rgb, alpha))
    composite_layer(image, layer)


def radial_gradient(image, center, radius, start, end, opacity, end_opacity):
    cx, cy = center
    layer = Image.new("RGBA", image.size)
    for y in range(max(0, cy - radius), min(CANVAS_HEIGHT, cy + radius + 1)):
        for x in range(max(0, cx - radius), min(CANVAS_WIDTH, cx + radius + 1)):
            t = math.hypot(x - cx, y - cy) / radius
            if t <= 1:
                rgb = tuple(int(a + (b - a) * t + 0.5) for a, b in zip(start, end, strict=True))
                alpha = int((opacity + (end_opacity - opacity) * t) * 255 + 0.5)
                layer.putpixel((x, y), (*rgb, alpha))
    composite_layer(image, layer)


def soft_brush(image, vertices, radius, fill, opacity, hardness):
    """Use maximum coverage along a continuous path, avoiding stamp buildup."""
    mask = Image.new("L", image.size)
    pixels = mask.load()
    segments = (
        zip(vertices, vertices[1:], strict=False)
        if len(vertices) > 1
        else [(vertices[0], vertices[0])]
    )
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        for y in range(max(0, min(ay, by) - radius), min(CANVAS_HEIGHT, max(ay, by) + radius + 1)):
            for x in range(
                max(0, min(ax, bx) - radius), min(CANVAS_WIDTH, max(ax, bx) + radius + 1)
            ):
                t = 0 if not length2 else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / length2))
                distance = math.hypot(x - (ax + dx * t), y - (ay + dy * t)) / radius
                if distance > 1:
                    continue
                coverage = 1 if distance <= hardness else (1 - distance) / (1 - hardness)
                pixels[x, y] = max(pixels[x, y], int(255 * opacity * coverage + 0.5))
    layer = Image.new("RGBA", image.size, (*fill, 0))
    layer.putalpha(mask)
    composite_layer(image, layer)


def pattern(image, bounds, fill, kind, spacing, size, seed, opacity):
    """Draw clipped dots, stripes, crosshatch or seeded noise inside a box."""
    left, top, right, bottom = bounds
    patch = Image.new("RGBA", (right - left + 1, bottom - top + 1))
    draw = ImageDraw.Draw(patch)
    rgba = (*fill, int(255 * opacity + 0.5))
    width, height = patch.size
    rng = random.Random(seed)
    if kind in ("dots", "noise"):
        for y in range(0, height, spacing):
            for x in range(0, width, spacing):
                if kind == "noise":
                    px = x + rng.randrange(min(spacing, width - x))
                    py = y + rng.randrange(min(spacing, height - y))
                    draw.rectangle((px, py, px + size - 1, py + size - 1), fill=rgba)
                else:
                    draw.ellipse((x, y, x + size - 1, y + size - 1), fill=rgba)
    if kind in ("horizontal", "crosshatch"):
        for y in range(0, height, spacing):
            draw.rectangle((0, y, width - 1, y + size - 1), fill=rgba)
    if kind in ("vertical", "crosshatch"):
        for x in range(0, width, spacing):
            draw.rectangle((x, 0, x + size - 1, height - 1), fill=rgba)
    layer = Image.new("RGBA", image.size)
    layer.paste(patch, (left, top))
    composite_layer(image, layer)
