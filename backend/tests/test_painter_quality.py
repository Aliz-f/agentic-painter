import asyncio
import json

from litellm import ModelResponse
from test_painter import BATCH, fake_provider, image_in, pixel, response

from app.infrastructure.agents.painter import PainterRequest, build_painter
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.canvas import Canvas
from app.painter_demo import PROGRESS_LABEL, DemoJournal, run_painter


def progress_in(call):
    messages = []
    for message in call["messages"]:
        content = message.get("content")
        blocks = [{"text": content}] if isinstance(content, str) else content or []
        for block in blocks:
            text = block.get("text", "")
            if text.startswith(PROGRESS_LABEL + "\n"):
                messages.append(json.loads(text.split("\n", 1)[1]))
    assert len(messages) == 1
    return messages[0]


def test_visual_guidance_and_gradient_contract(settings):
    agent = build_painter(settings, Canvas())
    assert "end_opacity=0.0" in agent.instruction
    assert "omitted end_opacity is 1.0" in agent.instruction
    assert "subject coverage" in agent.instruction
    assert "honestly report omissions" in agent.instruction
    assert "previously visible strength" in agent.instruction
    assert "do not redraw or cover the sky" in agent.instruction
    assert 'Correct: `"width":2,"x1":15`' in agent.instruction
    assert "For direct primitives and ordinary batch arrays, never send positions above 199." in (
        agent.instruction
    )
    assert '"coordinate_space":"normalized_1000"' in agent.instruction
    assert "Never add coordinate_space to individual primitive arguments." in agent.instruction
    assert "Coordinate errors do not advance the batch breaker." in agent.instruction
    assert "x1 <= x2 and y1 <= y2" in agent.instruction
    assert "U-shaped smile with a low center uses 0..180" in agent.instruction
    arc = next(t for t in agent.tools if t.name == "draw_arc")
    assert "lower/U-shaped" in arc.description
    assert 'Correct color field: `"color":"#2E7D32"`' in agent.instruction
    gradient = next(t for t in agent.tools if t.name == "draw_radial_gradient")
    assert "opaque edge" in gradient.description


def test_dynamic_progress_metrics_and_snapshot_hashes(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": json.dumps(BATCH)}),
            response(
                tool="draw_points",
                arguments={"points": [[0, 0]], "color": "#0000FF"},
                call_id="draw2",
            ),
            response("Painted the scene."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False, snapshots=True)
    result = asyncio.run(
        run_painter(settings, PainterRequest("Test"), max_llm_calls=10, journal=journal)
    )
    assert [progress_in(call)["canvas_revision"] for call in captured] == [0, 1, 2]
    assert [progress_in(call)["approx_remaining_model_calls_after_this"] for call in captured] == [
        9,
        8,
        7,
    ]
    assert [progress_in(call)["tool_calls_observed"] for call in captured] == [0, 1, 2]
    summary = json.loads((journal.path / "summary.json").read_text())
    assert summary["primitive_operations_committed"] == 3
    assert summary["unchanged_tools"] == 1
    assert summary["model_responses_observed"] == 3
    assert summary["tool_duration_ms"] >= 0
    assert summary["model_response_duration_ms"] >= 0
    assert summary["max_history_text_chars"] > 0
    assert len(summary["prompt_sha256"]) == 64
    assert [item["revision"] for item in summary["snapshots"]] == [0, 1, 2]
    for item in summary["snapshots"]:
        png = (journal.path / item["file"]).read_bytes()
        assert snapshot_sha256(png) == item["sha256"]
    assert (journal.path / summary["snapshots"][-1]["file"]).read_bytes() == result.png
    assert image_in(captured[-1]) == result.png


def test_native_adk_multiple_calls_preserve_layer_order(monkeypatch, settings):
    calls = [
        {
            "id": "background",
            "type": "function",
            "function": {"name": "fill_background", "arguments": json.dumps({"color": "#0000FF"})},
        },
        {
            "id": "foreground",
            "type": "function",
            "function": {"name": "draw_ellipse", "arguments": json.dumps(BATCH[1]["arguments"])},
        },
    ]
    reply = ModelResponse(
        choices=[
            {
                "index": 0,
                "message": {"role": "assistant", "content": None, "tool_calls": calls},
                "finish_reason": "tool_calls",
            }
        ]
    )
    captured = fake_provider(monkeypatch, [reply, response("Painted two layers.")])
    result = asyncio.run(run_painter(settings, PainterRequest("A red circle on blue")))
    assert result.revision == result.successful_tools == 2
    assert pixel(result.png, (0, 0)) == (0, 0, 255)
    assert pixel(result.png, (100, 100)) == (255, 0, 0)
    assert image_in(captured[-1]) == result.png


def test_token_usage_reported_by_adapter(monkeypatch, settings, tmp_path):
    first = response(tool="fill_background", arguments={"color": "#000000"})
    last = response("Completed.")
    from litellm import Usage

    first.usage = Usage(prompt_tokens=30, completion_tokens=5, total_tokens=35)
    last.usage = Usage(prompt_tokens=40, completion_tokens=10, total_tokens=50)
    fake_provider(monkeypatch, [first, last])
    journal = DemoJournal(tmp_path, progress=False)
    asyncio.run(run_painter(settings, PainterRequest("Black canvas"), journal=journal))
    summary = json.loads((journal.path / "summary.json").read_text())
    assert summary["reported_tokens"]["prompt_token_count"] == 70
    assert summary["reported_tokens"]["total_token_count"] == 85
    assert summary["token_reporting_responses"]["total_token_count"] == 2
