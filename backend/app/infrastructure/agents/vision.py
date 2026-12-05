"""Run-local image context for ADK; no provider requests or session mutation."""

from collections.abc import Callable
from hashlib import sha256
from io import BytesIO

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.genai import types
from PIL import Image, UnidentifiedImageError

CANVAS_CONTEXT_LABEL = "[Agentic Painter: current canvas] Inspect this 200x200 image."
MAX_PNG_BYTES = 200_000
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class VisionError(ValueError):
    """The supplied image is not a valid canvas snapshot."""


def png_part(png: bytes) -> types.Part:
    """Validate actual canvas bytes and keep them intact in an inline PNG Part."""
    if (
        not isinstance(png, bytes)
        or len(png) > MAX_PNG_BYTES
        or not png.startswith(PNG_SIGNATURE)
    ):
        raise VisionError("Expected bounded PNG bytes.")
    try:
        with Image.open(BytesIO(png)) as image:
            if image.format != "PNG" or image.size != (200, 200) or image.mode != "RGB":
                raise VisionError("Expected a 200x200 RGB PNG.")
            if getattr(image, "n_frames", 1) != 1:
                raise VisionError("Expected a single-frame PNG.")
            image.verify()
        with Image.open(BytesIO(png)) as image:
            image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise VisionError("Invalid PNG snapshot.") from exc
    return types.Part.from_bytes(data=png, mime_type="image/png")


def snapshot_sha256(png: bytes) -> str:
    """Hash the exact encoded bytes, not reconstructed pixels."""
    return sha256(png).hexdigest()


def _is_canvas_context(content: types.Content) -> bool:
    parts = content.parts or []
    return (
        content.role == "user"
        and len(parts) == 2
        and parts[0].text == CANVAS_CONTEXT_LABEL
        and parts[1].inline_data is not None
        and parts[1].inline_data.mime_type == "image/png"
    )


def inject_canvas(llm_request: LlmRequest, png: bytes) -> None:
    """Replace only our transient image message; preserve all other history."""
    image = png_part(png)
    current = types.Content(
        role="user",
        parts=[types.Part(text=CANVAS_CONTEXT_LABEL), image],
    )
    llm_request.contents = [
        content for content in llm_request.contents if not _is_canvas_context(content)
    ] + [current]


def make_canvas_callback(png_supplier: Callable[[], bytes]):
    """Read fresh Painter bytes or a frozen Critic snapshot before every model call."""

    def before_model_callback(
        callback_context: CallbackContext, llm_request: LlmRequest
    ) -> None:
        # The supplier is bound to the run; no binary data is written to session state.
        inject_canvas(llm_request, png_supplier())
        return None

    return before_model_callback
