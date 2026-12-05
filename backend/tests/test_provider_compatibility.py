import asyncio
import json

import pytest
from test_painter import fake_provider, image_in, response

from app.infrastructure.agents.batch import normalize_batch
from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools
from app.painter_demo import DemoJournal, run_painter


def test_flattened_operations_and_exact_edge_correction():
    canvas = Canvas()
    corrections = []
    operations = [
        {"tool": "draw_polyline", "points": [["0", "150"], ["200", "150"]], "color": "#123456"},
        {
            "tool": "draw_line",
            "x1": 0,
            "y1": 0,
            "x2": 200,
            "y2": 200,
            "width": 200,
            "color": "#FFFFFF",
        },
    ]
    normalized = normalize_batch(operations, CanvasTools(canvas), corrections=corrections)
    assert normalized[0]["arguments"]["points"] == [[0, 150], [199, 150]]
    assert normalized[1]["arguments"]["x2"] == 199
    assert normalized[1]["arguments"]["y2"] == 199
    assert normalized[1]["arguments"]["width"] == 200
    assert any("restored arguments object" in change for change in corrections)
    assert any("200 -> 199" in change for change in corrections)
    assert operations[0]["points"][1][0] == "200"
    assert drawing_tools(canvas)[-1].func(operations)["status"] == "ok"


def test_reject_ambiguous_mixed_structure_and_keep_atomicity():
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(
        [
            {"tool": "fill_background", "arguments": {"color": "#000000"}},
            {"tool": "draw_points", "arguments": {"points": [[0, 0]]}, "color": "#FFFFFF"},
        ]
    )
    assert result["status"] == "error"
    assert "Do not mix" in result["message"]
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


def test_engine_still_rejects_coordinate_200():
    canvas = Canvas()
    result = CanvasTools(canvas).draw_polyline([[0, 150], [200, 150]], "#000000")
    assert result["status"] == "error"
    assert canvas.revision == 0


def test_live_flat_batch_replay_and_statistics(monkeypatch, settings, tmp_path):
    operations = [
        {
            "tool": "draw_gradient",
            "x1": "0",
            "y1": "0",
            "x2": "199",
            "y2": "120",
            "start_color": "#02040a",
            "end_color": "#0c142d",
            "direction": "vertical",
        },
        {
            "tool": "draw_gradient",
            "x1": "0",
            "y1": "120",
            "x2": "199",
            "y2": "199",
            "start_color": "#e0f0ff",
            "end_color": "#ffffff",
            "direction": "vertical",
        },
        {
            "tool": "draw_ellipse",
            "x1": "150",
            "y1": "20",
            "x2": "170",
            "y2": "40",
            "color": "#ffffeb",
            "anti_alias": "true",
        },
    ]
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": operations}),
            response(
                tool="draw_polyline",
                arguments={
                    "points": [[0, 150], [200, 150]],
                    "color": "#0b1a2d",
                    "width": 2,
                    "opacity": 0.3,
                    "anti_alias": True,
                },
                call_id="draw2",
            ),
            response("Painted the background and details."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(run_painter(settings, PainterRequest("Test"), journal=journal))
    assert result.revision == result.successful_tools == 2
    assert image_in(captured[2]) == result.png
    metadata = json.loads((journal.path / "summary.json").read_text())
    assert metadata["batch_calls"] == metadata["batch_successes"] == 1
    assert metadata["batch_failures"] == metadata["failed_tools"] == 0
    assert metadata["batch_operations_committed"] == 3
    assert metadata["batch_available"] is True
    assert metadata["argument_corrections"] > 0
    results = [item["result"] for item in result.trace if item["kind"] == "tool_result"]
    assert "restored arguments object" in results[0]["correction_details"]
    assert "200 -> 199" in results[1]["correction_details"]


@pytest.mark.parametrize("value", [1.5, True, 201, -1])
def test_invalid_direct_coordinate_never_rounds_or_clamps(monkeypatch, settings, value):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_points", arguments={"points": [[value, 10]], "color": "#000000"}),
            response(tool="fill_background", arguments={"color": "#000000"}, call_id="draw2"),
            response("Corrected the input."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Test")))
    assert result.successful_tools == result.revision == 1
    assert image_in(captured[0]) == image_in(captured[1])
