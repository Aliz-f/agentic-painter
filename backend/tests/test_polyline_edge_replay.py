import asyncio
import json
from pathlib import Path

import pytest
from test_painter import fake_provider, image_in, response

from app.infrastructure.agents.batch import normalize_arguments, normalize_batch
from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools
from app.painter_demo import DemoJournal, run_painter

PAYLOAD = json.loads(
    (Path(__file__).parent / "fixtures" / "live_polyline_batch.json").read_text(encoding="utf-8")
)


def test_exact_garden_batch_normalization():
    canvas = Canvas()
    corrections = []
    normalized = normalize_batch(PAYLOAD, CanvasTools(canvas), corrections=corrections)
    assert normalized[2]["arguments"]["points"] == [[30, 40], [10, 30], [0, 35]]
    assert PAYLOAD[2]["arguments"]["points"][-1] == [-10, 40]
    assert len(corrections) == 1
    assert "clipped polyline endpoints" in corrections[0]
    assert drawing_tools(canvas)[-1].func(PAYLOAD)["status"] == "ok"
    assert canvas.revision == 1


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        ([[-10, 40], [10, 30], [30, 40]], [[0, 35], [10, 30], [30, 40]]),
        ([[180, 30], [210, 60]], [[180, 30], [199, 49]]),
        ([[10, 10], [-10, -10]], [[10, 10], [0, 0]]),
        ([[-10, 90], [100, 90], [210, 90]], [[0, 90], [100, 90], [199, 90]]),
        ([[10, 180], [30, 220]], [[10, 180], [20, 199]]),
        ([[10, 10], [20, 20]], [[10, 10], [20, 20]]),
    ],
)
def test_terminal_intersections(points, expected):
    tool = CanvasTools(Canvas()).draw_polyline
    normalized = normalize_arguments(tool, {"points": points, "color": "#000000"})
    assert normalized["points"] == expected


@pytest.mark.parametrize(
    "points",
    [
        [[10, 10], [-33, 20]],
        [[10, 10], [-10, 20], [20, 30]],
        [[-10, 10], [-20, 20]],
        [[0, 10], [-10, 10]],
        [[10, 10], [0]],
    ],
)
def test_unsupported_geometry_rolls_back(points):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(
        [
            {"tool": "fill_background", "arguments": {"color": "#000000"}},
            {"tool": "draw_polyline", "arguments": {"points": points, "color": "#FFFFFF"}},
        ]
    )
    assert result["status"] == "error"
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


def test_far_terminal_error_gives_exact_boundary_intersection():
    corrections = []
    with pytest.raises(ValueError) as error:
        normalize_arguments(
            CanvasTools(Canvas()).draw_polyline,
            {
                "points": [
                    [20, 400],
                    [20, 150],
                    [30, 150],
                    [30, 100],
                    [40, 100],
                    [40, 150],
                    [50, 150],
                    [50, 120],
                ],
                "color": '"#2E7D32"',
            },
            corrections=corrections,
        )
    message = str(error.value)
    assert "Offending vertices: 0=[20, 400]" in message
    assert "actual boundary intersection instead: 0=[20, 199]" in message
    assert corrections == ["color: removed redundant color quotes"]


def test_far_interior_error_identifies_index_and_value_before_allowance():
    with pytest.raises(ValueError) as error:
        normalize_arguments(
            CanvasTools(Canvas()).draw_polyline,
            {
                "points": [[20, 400], [20, 300], [20, 200], [20, 100]],
                "color": "#2E7D32",
            },
        )
    message = str(error.value)
    assert "Outside interior vertex indices (zero-based): 1" in message
    assert "Offending vertices: 1=[20, 300]" in message


def test_engine_remains_strict():
    canvas = Canvas()
    result = CanvasTools(canvas).draw_polyline([[30, 40], [10, 30], [-10, 40]], "#000000")
    assert result["status"] == "error"
    assert canvas.revision == 0


def test_native_adk_exact_batch_and_direct_polyline(monkeypatch, settings, tmp_path):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": json.dumps(PAYLOAD)}),
            response(
                tool="draw_polyline",
                arguments=PAYLOAD[2]["arguments"],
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
    assert summary["batch_successes"] == 1
    assert summary["batch_operations_committed"] == 11
    assert summary["failed_tools"] == 0
    assert summary["argument_corrections"] == 2
    assert summary["primitive_operations_committed"] == 12
