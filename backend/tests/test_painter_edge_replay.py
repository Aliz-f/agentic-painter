import asyncio
import json
from pathlib import Path

import pytest
from test_painter import fake_provider, image_in, pixel, response

from app.infrastructure.agents.batch import normalize_batch
from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools
from app.painter_demo import DemoJournal, run_painter

PAYLOADS = json.loads(
    (Path(__file__).parent / "fixtures" / "live_edge_batches.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    ("operations", "index", "intersection"),
    [
        (PAYLOADS[0], 3, 144),
        (PAYLOADS[1], 6, 181),
    ],
)
def test_actual_edge_polygon_uses_geometric_intersection(operations, index, intersection):
    canvas = Canvas()
    corrections = []
    normalized = normalize_batch(operations, CanvasTools(canvas), corrections=corrections)
    vertices = normalized[index]["arguments"]["points"]
    assert [199, intersection] in vertices
    assert [199, 199] in vertices
    assert all(0 <= v <= 199 for point in vertices for v in point)
    assert len(corrections) == 1
    assert "geometrically clipped" in corrections[0]
    assert drawing_tools(canvas)[-1].func(operations)["status"] == "ok"
    assert canvas.revision == 1


def test_both_failed_live_batches_now_execute_through_adk(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": json.dumps(PAYLOADS[0])}),
            response(
                tool="draw_batch",
                arguments={"operations": json.dumps(PAYLOADS[1])},
                call_id="draw2",
            ),
            response("Painted the layers."),
        ],
    )
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(run_painter(settings, PainterRequest("Replay"), journal=journal))
    assert result.revision == result.successful_tools == 2
    assert image_in(captured[-1]) == result.png
    summary = json.loads((journal.path / "summary.json").read_text())
    assert summary["batch_successes"] == 2
    assert summary["batch_failures"] == 0
    assert summary["batch_operations_committed"] == 15
    assert summary["argument_corrections"] == 2
    assert summary["batch_available"] is True
    assert pixel(result.png, (199, 198)) != (255, 255, 255)


@pytest.mark.parametrize(
    "arguments",
    [
        {"points": [[175, 199], [195, 130], [232, 199]]},
        {"points": [[175, 199], [195, 130], [215, 199]], "rotation": 10},
        {"points": [[175, 199], [195, 130], [215, 199]], "outline_color": "#FFFFFF"},
        {"points": [[201, 10], [210, 10], [220, 30]]},
        {"points": [[180, 100], [215, 100], [190, 110], [215, 120], [180, 120]]},
    ],
)
def test_unsupported_off_canvas_geometry_rolls_back(arguments):
    canvas = Canvas()
    before = canvas.png_bytes()
    operations = [
        {"tool": "fill_background", "arguments": {"color": "#000000"}},
        {"tool": "draw_polygon", "arguments": {"color": "#FF0000", **arguments}},
    ]
    assert drawing_tools(canvas)[-1].func(operations)["status"] == "error"
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


def test_original_engine_still_rejects_outside_polygon():
    canvas = Canvas()
    result = CanvasTools(canvas).draw_polygon([[175, 199], [195, 130], [215, 199]], "#000000")
    assert result["status"] == "error"
    assert canvas.revision == 0
