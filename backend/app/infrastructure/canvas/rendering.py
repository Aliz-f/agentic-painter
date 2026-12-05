"""RGBA overlay compositing; persistent images remain 200x200 RGB."""

from collections.abc import Callable

from PIL import Image, ImageDraw

from app.infrastructure.canvas.validation import Box, boolean, number

SUPERSAMPLE = 4
DrawOperation = Callable[[ImageDraw.ImageDraw, int], None]


def scaled_box(bounds: Box, scale: int) -> Box:
    x1, y1, x2, y2 = bounds
    return x1 * scale, y1 * scale, (x2 + 1) * scale - 1, (y2 + 1) * scale - 1


def scaled_points(points, scale: int):
    offset = scale // 2
    return [(x * scale + offset, y * scale + offset) for x, y in points]


def overlay(
    image: Image.Image,
    draw_operation: DrawOperation,
    opacity: float,
    anti_alias: bool = False,
    rotation: float = 0,
    center: tuple[float, float] | None = None,
) -> None:
    """Draw on a transparent overlay, transform, then composite exactly once."""
    opacity = number("opacity", opacity, 0, 1)
    rotation = number("rotation", rotation, -180, 180)
    scale = SUPERSAMPLE if boolean("anti_alias", anti_alias) else 1
    layer = Image.new("RGBA", (image.width * scale, image.height * scale))
    draw_operation(ImageDraw.Draw(layer), scale)
    if rotation:
        pivot = None if center is None else tuple((v + 0.5) * scale for v in center)
        layer = layer.rotate(rotation, resample=Image.Resampling.BICUBIC, center=pivot)
    if scale != 1:
        layer = layer.resize(image.size, Image.Resampling.LANCZOS)
    if opacity != 1:
        layer.putalpha(layer.getchannel("A").point([int(i * opacity + 0.5) for i in range(256)]))
    image.paste(Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB"))


def composite_layer(image: Image.Image, layer: Image.Image) -> None:
    image.paste(Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB"))
