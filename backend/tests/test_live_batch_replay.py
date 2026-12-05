import asyncio
import json
from pathlib import Path

import pytest
from test_painter import fake_provider, image_in, response

from app.infrastructure.agents.batch import normalize_batch
from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools
from app.painter_demo import run_painter

PAYLOADS = json.loads(
    (Path(__file__).parent / "fixtures" / "live_batch_checkpoint.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("operations", PAYLOADS)
def test_exact_live_payload_is_valid_at_canvas_adapter(operations):
    canvas = Canvas()
    corrections = []
    normalized = normalize_batch(operations, CanvasTools(canvas), corrections=corrections)
    assert len(normalized) == len(operations)
    assert normalized[-1]["tool"] == "draw_polygon"
    assert all(point[0] <= 199 for point in normalized[-1]["arguments"]["points"])
    assert drawing_tools(canvas)[-1].func(operations)["status"] == "ok"
    assert canvas.revision == 1
    assert corrections


@pytest.mark.parametrize("operations", PAYLOADS)
@pytest.mark.parametrize("as_text", [False, True])
def test_exact_live_payload_through_native_adk(monkeypatch, settings, operations, as_text):
    captured = fake_provider(
        monkeypatch,
        [
            response(
                tool="draw_batch",
                arguments={"operations": json.dumps(operations) if as_text else operations},
            ),
            response("Painted the layers."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Replay diagnostic")))
    assert result.successful_tools == result.revision == 1
    assert image_in(captured[1]) == result.png
    returned = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert returned["batch_operations"] == len(operations)
    assert returned["argument_corrections"] > 0


@pytest.mark.parametrize(
    ("invalid", "message"),
    [
        (["draw_polygon", {}], "received list"),
        ({"arguments": {}}, "missing the tool field"),
    ],
)
def test_shape_diagnostics_identify_adapter_stage(monkeypatch, settings, invalid, message):
    fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": [invalid]}),
            response(tool="fill_background", arguments={"color": "#000000"}, call_id="draw2"),
            response("Used a primitive."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Diagnostic")))
    error = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert error["stage"] == "adapter_validation"
    assert message in error["message"]
