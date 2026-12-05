import asyncio
import base64
from io import BytesIO

import pytest
from google.adk.models.lite_llm import _get_completion_inputs
from google.adk.models.llm_request import LlmRequest
from google.genai import types
from PIL import Image

from app.infrastructure.agents.vision import (
    CANVAS_CONTEXT_LABEL,
    VisionError,
    inject_canvas,
    make_canvas_callback,
    png_part,
    snapshot_sha256,
)
from app.infrastructure.canvas import Canvas


def image_bytes(mode, size, format="PNG"):
    with BytesIO() as buffer:
        Image.new(mode, size).save(buffer, format=format)
        return buffer.getvalue()


def test_png_part_contains_exact_bytes_and_mime():
    png = Canvas().png_bytes()
    part = png_part(png)
    assert part.inline_data.mime_type == "image/png"
    assert part.inline_data.data == png
    assert part.text is None
    assert len(snapshot_sha256(png)) == 64


@pytest.mark.parametrize(
    "png",
    [
        b"not an image",
        image_bytes("RGB", (200, 200), "JPEG"),
        image_bytes("RGBA", (200, 200)),
        image_bytes("RGB", (199, 200)),
        Canvas().png_bytes()[:25],
        b"\x89PNG\r\n\x1a\n" + b"x" * 200_000,
        "image.png",
    ],
)
def test_invalid_png_is_rejected(png):
    with pytest.raises(VisionError):
        png_part(png)


def test_failed_injection_does_not_change_request():
    request = LlmRequest(contents=[types.Content(role="user", parts=[types.Part(text="Subject")])])
    before = request.model_copy(deep=True)
    with pytest.raises(VisionError):
        inject_canvas(request, b"bad")
    assert request == before


def test_repeated_callback_replaces_only_its_own_image():
    canvas = Canvas()
    subject = types.Content(role="user", parts=[types.Part(text="Subject")])
    other_image = types.Content(role="user", parts=[png_part(canvas.png_bytes())])
    feedback = types.Content(role="model", parts=[types.Part(text="Improve the composition.")])
    request = LlmRequest(contents=[subject, other_image, feedback])
    callback = make_canvas_callback(canvas.png_bytes)
    assert callback(callback_context=None, llm_request=request) is None
    first = request.contents[-1].parts[1].inline_data.data
    canvas.fill_background("#123456")
    callback(callback_context=None, llm_request=request)
    assert request.contents[:-1] == [subject, other_image, feedback]
    assert request.contents[-1].parts[0].text == CANVAS_CONTEXT_LABEL
    assert request.contents[-1].parts[1].inline_data.data == canvas.png_bytes()
    assert first != canvas.png_bytes()


def test_critic_supplier_can_use_exact_frozen_snapshot():
    canvas = Canvas()
    canvas.fill_background("#FF0000")
    saved_png = canvas.png_bytes()
    callback = make_canvas_callback(lambda: saved_png)
    canvas.fill_background("#0000FF")
    request = LlmRequest()
    callback(callback_context=None, llm_request=request)
    actual = request.contents[-1].parts[1].inline_data.data
    assert actual == saved_png
    assert snapshot_sha256(actual) == snapshot_sha256(saved_png)
    assert actual != canvas.png_bytes()


def test_separate_run_callbacks_are_isolated():
    first, second = Canvas(), Canvas()
    first.fill_background("#000000")
    a, b = LlmRequest(), LlmRequest()
    make_canvas_callback(first.png_bytes)(None, a)
    make_canvas_callback(second.png_bytes)(None, b)
    assert a.contents[-1].parts[1].inline_data.data != b.contents[-1].parts[1].inline_data.data


def test_pinned_litellm_converter_preserves_tool_sequence_and_image():
    canvas = Canvas()
    request = LlmRequest(
        contents=[
            types.Content(role="user", parts=[types.Part(text="Draw a shape.")]),
            types.Content(
                role="model",
                parts=[
                    types.Part(
                        function_call=types.FunctionCall(
                            id="draw1", name="draw_rectangle", args={"color": "#FF0000"}
                        )
                    )
                ],
            ),
            types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id="draw1", name="draw_rectangle", response={"status": "ok"}
                        )
                    )
                ],
            ),
        ]
    )
    inject_canvas(request, canvas.png_bytes())
    # This private converter is deliberately tested against the exact course ADK pin.
    messages, *_ = asyncio.run(_get_completion_inputs(request, "openai/test-model"))
    normalized = [m if isinstance(m, dict) else m.model_dump() for m in messages]
    assert [m["role"] for m in normalized] == ["user", "assistant", "tool", "user"]
    assert normalized[2]["tool_call_id"] == "draw1"
    blocks = normalized[-1]["content"]
    images = [b for b in blocks if b["type"] == "image_url"]
    assert len(images) == 1
    url = images[0]["image_url"]["url"]
    prefix, encoded = url.split(",", 1)
    assert prefix == "data:image/png;base64"
    assert base64.b64decode(encoded, validate=True) == canvas.png_bytes()
