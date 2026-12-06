import asyncio
import base64
import json
from io import BytesIO

import pytest
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLLMClient
from litellm import ModelResponse
from PIL import Image

from app.infrastructure.agents.painter import (
    PainterError,
    PainterLimitError,
    PainterRequest,
    build_painter,
    drawing_tools,
    tool_budget,
)
from app.infrastructure.canvas import Canvas
from app.infrastructure.canvas.engine import DRAWING_NAMES
from app.painter_demo import DemoJournal, run_painter

BATCH = [
    {"tool": "fill_background", "arguments": {"color": "#0000FF"}},
    {
        "tool": "draw_ellipse",
        "arguments": {"x1": 50, "y1": 50, "x2": 150, "y2": 150, "color": "#FF0000"},
    },
]


def response(content=None, *, tool=None, arguments=None, call_id="draw1"):
    message = {"role": "assistant", "content": content}
    if tool:
        message["tool_calls"] = [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": tool, "arguments": json.dumps(arguments)},
            }
        ]
    return ModelResponse(
        choices=[
            {
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if tool else "stop",
            }
        ]
    )


def fake_provider(monkeypatch, replies):
    captured = []
    remaining = iter(replies)

    async def complete(self, model, messages, tools, **kwargs):
        captured.append(
            {
                "messages": [m if isinstance(m, dict) else m.model_dump() for m in messages],
                "tools": tools,
            }
        )
        return next(remaining)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    return captured


def images_in(call):
    blocks = [
        block
        for message in call["messages"]
        if isinstance(message.get("content"), list)
        for block in message["content"]
        if block.get("type") == "image_url"
    ]
    images = []
    for block in blocks:
        uri = block["image_url"]["url"]
        assert uri.startswith("data:image/png;base64,")
        images.append(base64.b64decode(uri.split(",", 1)[1]))
    return images


def image_in(call):
    images = images_in(call)
    assert len(images) == 1
    return images[0]


def pixel(png, xy):
    with Image.open(BytesIO(png)) as image:
        assert image.size == (200, 200)
        assert image.mode == "RGB"
        return image.getpixel(xy)


def test_painter_factory(settings):
    canvas = Canvas()
    agent = build_painter(settings, canvas)
    assert isinstance(agent, LlmAgent)
    assert agent.name == "painter"
    assert agent.model.model == settings.model_id
    assert agent.disallow_transfer_to_parent and agent.disallow_transfer_to_peers
    assert agent.output_key == "painter_summary"
    assert agent.before_model_callback
    assert [tool.name for tool in agent.tools] == [*DRAWING_NAMES, "draw_batch"]
    assert canvas.revision == 0
    assert "persistent" in agent.instruction


def test_batch_can_be_disabled(settings):
    agent = build_painter(settings, Canvas(), enable_batch=False)
    assert [tool.name for tool in agent.tools] == list(DRAWING_NAMES)


@pytest.mark.parametrize("subject", ["", "   ", "a" * 2001, None])
def test_subject_validation(subject):
    with pytest.raises(ValueError):
        PainterRequest(subject)


def test_request_carries_optional_guidance():
    request = PainterRequest("A landscape", "Ink", "Add contrast")
    message = request.message()
    assert message.role == "user"
    assert json.loads(message.parts[0].text) == {
        "subject": "A landscape",
        "style": "Ink",
        "feedback": "Add contrast",
    }


def test_demo_tool_budget():
    callback = tool_budget(1)
    assert callback(None, {}, None) is None
    with pytest.raises(PainterLimitError):
        callback(None, {}, None)


def test_run_local_tool_isolation():
    first, second = Canvas(), Canvas()
    first_tools, second_tools = drawing_tools(first), drawing_tools(second)
    first_tools[0].func("#000000")
    assert first.revision == 1
    assert second.revision == 0
    assert second_tools[0].func("#FF0000")["status"] == "ok"
    assert first.png_bytes() != second.png_bytes()


def test_actual_adk_tool_and_updated_image(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="fill_background", arguments={"color": "#0000FF"}),
            response("Painted the background."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Blue canvas")))
    assert len(captured) == 2
    assert result.revision == result.tool_calls == result.successful_tools == 1
    assert pixel(image_in(captured[0]), (0, 0)) == (255, 255, 255)
    assert pixel(image_in(captured[1]), (0, 0)) == (0, 0, 255)
    assert image_in(captured[1]) == result.png
    assert result.summary == "Painted the background."
    names = [tool["function"]["name"] for tool in captured[0]["tools"]]
    assert set(names) == {*DRAWING_NAMES, "draw_batch"}
    assert len(names) == 15
    assert any(m["role"] == "tool" for m in captured[1]["messages"])
    assert [item["kind"] for item in result.trace] == [
        "message",
        "tool_call",
        "tool_result",
        "message",
    ]


def test_actual_adk_scalar_batch_schema_and_legacy_array_execution(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": BATCH}),
            response("Created two layers."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("A red circle on blue")))
    batch = next(
        t["function"] for t in captured[0]["tools"] if t["function"]["name"] == "draw_batch"
    )
    schema = batch["parameters"]
    operations = schema["properties"]["operations"]
    assert operations["type"].lower() == "string"
    assert "operations" in schema["required"]
    assert "items" not in operations
    assert result.revision == result.successful_tools == 1
    assert pixel(result.png, (0, 0)) == (0, 0, 255)
    assert pixel(result.png, (100, 100)) == (255, 0, 0)
    assert image_in(captured[1]) == result.png


def test_invalid_batch_rolls_back_and_model_can_retry(monkeypatch, settings):
    bad = [BATCH[0], {"tool": "draw_batch", "arguments": {"operations": []}}]
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": bad}),
            response(tool="fill_background", arguments={"color": "#FF0000"}, call_id="draw2"),
            response("Corrected the operation."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Red canvas")))
    assert image_in(captured[0]) == image_in(captured[1])
    assert result.tool_calls == 2
    assert result.successful_tools == result.revision == 1
    assert pixel(result.png, (0, 0)) == (255, 0, 0)
    assert any(
        item["kind"] == "tool_result" and item["result"].get("status") == "error"
        for item in result.trace
    )


@pytest.mark.parametrize(
    "replies",
    [
        [response("I painted it.")],
        [
            response(tool="fill_background", arguments={"color": "#FFFFFF"}),
            response("No change."),
        ],
        [
            response(tool="fill_background", arguments={"color": "#000000"}),
            response(""),
        ],
    ],
)
def test_incomplete_turn_not_successful(monkeypatch, settings, replies):
    fake_provider(monkeypatch, replies)
    with pytest.raises(PainterError):
        asyncio.run(run_painter(settings, PainterRequest("A painting")))


def test_native_model_call_limit(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [response(tool="fill_background", arguments={"color": "#000000"})],
    )
    with pytest.raises(PainterLimitError):
        asyncio.run(run_painter(settings, PainterRequest("A painting"), max_llm_calls=1))
    assert len(captured) == 1


def test_actual_adk_tool_budget_aborts_invocation(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="fill_background", arguments={"color": "#000000"}),
            response(tool="fill_background", arguments={"color": "#FF0000"}, call_id="draw2"),
        ],
    )
    with pytest.raises(PainterLimitError):
        asyncio.run(run_painter(settings, PainterRequest("A painting"), max_tool_calls=1))
    assert len(captured) == 2


def test_timeout_aborts_provider_wait(monkeypatch, settings):
    async def stalled(self, model, messages, tools, **kwargs):
        await asyncio.sleep(10)
        raise AssertionError("Provider should have been cancelled.")

    monkeypatch.setattr(LiteLLMClient, "acompletion", stalled)
    with pytest.raises(TimeoutError):
        asyncio.run(run_painter(settings, PainterRequest("A painting"), timeout_seconds=1))


@pytest.mark.parametrize(
    ("limit_kwargs", "reason"),
    [
        ({"max_llm_calls": 1}, "model_call_limit"),
        ({"max_tool_calls": 1}, "tool_call_limit"),
    ],
)
def test_interrupted_run_retains_trace_and_exact_partial(
    monkeypatch, settings, tmp_path, limit_kwargs, reason
):
    replies = [response(tool="fill_background", arguments={"color": "#0000FF"})]
    if reason == "tool_call_limit":
        replies.append(
            response(tool="fill_background", arguments={"color": "#FF0000"}, call_id="draw2")
        )
    fake_provider(monkeypatch, replies)
    journal = DemoJournal(tmp_path, progress=False)
    with pytest.raises(PainterLimitError) as error:
        asyncio.run(run_painter(settings, PainterRequest("Test"), journal=journal, **limit_kwargs))
    assert error.value.reason == reason
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["status"] == "interrupted"
    assert metadata["reason"] == reason
    assert metadata["revision"] == 1
    assert metadata["successful_tools"] == 1
    assert pixel((journal.path / "partial.png").read_bytes(), (0, 0)) == (0, 0, 255)
    assert not (journal.path / "painting.png").exists()
    entries = [
        json.loads(line) for line in (journal.path / "conversation.jsonl").read_text().splitlines()
    ]
    assert entries[-1]["reason"] == reason
    assert any(item["kind"] == "tool_result" for item in entries)


def test_live_journal_timeout_preserves_initial_canvas(monkeypatch, settings, tmp_path):
    async def stalled(self, model, messages, tools, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr(LiteLLMClient, "acompletion", stalled)
    journal = DemoJournal(tmp_path, progress=False)
    with pytest.raises(TimeoutError):
        asyncio.run(
            run_painter(settings, PainterRequest("Test"), journal=journal, timeout_seconds=1)
        )
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["status"] == "interrupted"
    assert metadata["reason"] == "timeout"
    assert metadata["model_requests_prepared"] == 1
    assert (journal.path / "partial.png").read_bytes() == Canvas().png_bytes()


def test_completed_journal_promotes_png_and_records_progress(monkeypatch, settings, tmp_path):
    fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": BATCH}),
            response("Created two layers."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(run_painter(settings, PainterRequest("Test"), journal=journal))
    assert (journal.path / "painting.png").read_bytes() == result.png
    assert not (journal.path / "partial.png").exists()
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["status"] == "completed"
    assert metadata["model_requests_prepared"] == 2
    assert metadata["successful_tools"] == 1
    assert metadata["limits"]["max_llm_calls"] == 30


def test_real_nested_numeric_strings_are_normalized(monkeypatch, settings):
    operations = [
        {"tool": "fill_background", "arguments": {"color": "#0000FF", "opacity": "1"}},
        {
            "tool": "draw_polygon",
            "arguments": {
                "points": [["20", "20"], ["199", "20"], ["100", "180"]],
                "color": "#FF0000",
                "opacity": "0.5",
                "anti_alias": "false",
            },
        },
    ]
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": operations}),
            response("Painted the layers."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Test")))
    assert result.successful_tools == result.revision == 1
    assert pixel(result.png, (0, 0)) == (0, 0, 255)
    assert pixel(result.png, (100, 50)) == (128, 0, 127)
    assert image_in(captured[1]) == result.png


def test_two_failed_batches_trigger_actual_adk_fallback(monkeypatch, settings, tmp_path):
    # Missing required arguments are counted failures, unlike coordinate-range errors.
    bad = [{"tool": "draw_points", "arguments": {"color": "#000000"}}]
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": bad}),
            response(tool="draw_batch", arguments={"operations": bad}, call_id="draw2"),
            response(tool="fill_background", arguments={"color": "#FF0000"}, call_id="draw3"),
            response("Used a primitive instead."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(run_painter(settings, PainterRequest("Test"), journal=journal))
    assert result.successful_tools == result.revision == 1
    assert image_in(captured[0]) == image_in(captured[2])
    for call in captured[:2]:
        assert "draw_batch" in {t["function"]["name"] for t in call["tools"]}
    for call in captured[2:]:
        assert {t["function"]["name"] for t in call["tools"]} == set(DRAWING_NAMES)
    assert any(item["kind"] == "batch_disabled" for item in result.trace)
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["batch_enabled"] is True
    assert metadata["batch_available"] is False


def test_coordinate_failures_keep_batch_available_in_standalone_runner(
    monkeypatch, settings, tmp_path
):
    operation = {
        "tool": "draw_points",
        "arguments": {"points": [[260, 560]], "color": "#FF0000"},
    }
    bad = {"operations": json.dumps([operation])}
    corrected = {
        "operations": json.dumps({"coordinate_space": "normalized_1000", "operations": [operation]})
    }
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments=bad),
            response(tool="draw_batch", arguments=bad, call_id="draw2"),
            response(tool="draw_batch", arguments=corrected, call_id="draw3"),
            response("Drew the point."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(run_painter(settings, PainterRequest("Test"), journal=journal))
    assert result.successful_tools == result.revision == 1
    assert image_in(captured[0]) == image_in(captured[1]) == image_in(captured[2])
    assert pixel(result.png, (52, 112)) == (255, 0, 0)
    for call in captured:
        assert "draw_batch" in {t["function"]["name"] for t in call["tools"]}
    assert not any(item["kind"] == "batch_disabled" for item in result.trace)
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["batch_available"] is True
    assert metadata["batch_failures"] == 2
