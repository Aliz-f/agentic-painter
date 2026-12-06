import asyncio
import json

import pytest
from test_painter import fake_provider, image_in, response

from app.infrastructure.agents.batch import normalize_batch
from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas, CanvasTools
from app.painter_demo import run_painter

MISSING_QUOTE_PAYLOAD = (
    '[{"tool":"draw_line","arguments":{"color":"#0D141A","width":2,'
    'x1":15,"y1":150,"x2":15,"y2":120}},'
    '{"tool":"draw_line","arguments":{"color":"#0D141A","width":2,'
    'x1":175,"y1":150,"x2":175,"y2":120}}]'
)
MISSING_OPERATION_CLOSE_PAYLOAD = (
    '[{"tool":"draw_polygon","arguments":{"points":'
    "[[0,140],[40,130],[80,145],[120,125],[160,140],[200,130],[200,145],[0,145]],"
    '"color":"#FFD700","opacity":0.3,"anti_alias":true},'
    '{"tool":"draw_polygon","arguments":{"points":[[20,160],[25,140],[30,160]],'
    '"color":"#0A1F0A","anti_alias":true},'
    '{"tool":"draw_polygon","arguments":{"points":[[35,170],[40,145],[45,170]],'
    '"color":"#0A1F0A","anti_alias":true},'
    '{"tool":"draw_polygon","arguments":{"points":[[160,160],[165,140],[170,160]],'
    '"color":"#0A1F0A","anti_alias":true},'
    '{"tool":"draw_polygon","arguments":{"points":[[175,170],[180,145],[185,170]],'
    '"color":"#0A1F0A","anti_alias":true}]'
)


@pytest.mark.parametrize(
    "payload",
    [
        "not JSON",
        "\ud800",
        "[]",
        "{}",
        "[null]",
        '[{"arguments":{}}]',
        '[{"tool":"fill_background","tool":"draw_points","arguments":{"color":"#000000"}}]',
        '[{"tool":"fill_background","arguments":{"color":"#000000","opacity":NaN}}]',
        " " * 100001,
        "[" * 2000 + "]" * 2000,
    ],
)
def test_invalid_json_transport_is_atomic(payload):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(payload)
    assert result["status"] == "error"
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


def test_serialized_operation_and_arguments_recovery_through_runner(monkeypatch, settings):
    payload = json.dumps(
        [
            json.dumps(
                {
                    "tool": "fill_background",
                    "arguments": json.dumps({"color": "#000000"}),
                }
            ),
            {
                "tool": "draw_polygon",
                "arguments": {
                    "points": [["0", "0"], ["200", "0"], ["100", "100"]],
                    "color": "#FFFFFF",
                },
            },
        ]
    )
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": payload}),
            response("Painted the layers."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Replay")))
    assert result.successful_tools == result.revision == 1
    assert image_in(captured[1]) == result.png
    returned = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert returned["batch_operations"] == 2
    assert "decoded JSON object" in returned["correction_details"]


def test_missing_opening_quotes_on_known_fields_are_repaired_atomically():
    canvas = Canvas()
    tools = CanvasTools(canvas)
    corrections = []
    operations = normalize_batch(MISSING_QUOTE_PAYLOAD, tools, corrections=corrections)
    assert len(operations) == 2
    assert corrections == ["operations: restored 2 missing opening field quote(s)"]
    result = tools.draw_batch(operations)
    assert result["status"] == "ok"
    assert canvas.revision == 1


def test_missing_field_quote_repair_saves_retry_request(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": MISSING_QUOTE_PAYLOAD}),
            response("Added both lines."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Two dark lines")))
    assert len(captured) == 2
    assert result.successful_tools == 1
    returned = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert returned["status"] == "ok"
    assert returned["batch_operations"] == 2
    assert "restored 2 missing opening field quote(s)" in returned["correction_details"]


def test_missing_operation_closing_braces_are_repaired_atomically():
    canvas = Canvas()
    tools = CanvasTools(canvas)
    corrections = []
    operations = normalize_batch(MISSING_OPERATION_CLOSE_PAYLOAD, tools, corrections=corrections)
    assert len(operations) == 5
    assert corrections[0] == "operations: restored 5 missing operation closing brace(s)"
    assert len(corrections) == 3
    assert tools.draw_batch(operations)["status"] == "ok"
    assert canvas.revision == 1


def test_missing_operation_brace_repair_saves_error_and_retry_request(monkeypatch, settings):
    captured = fake_provider(
        monkeypatch,
        [
            response(
                tool="draw_batch",
                arguments={"operations": MISSING_OPERATION_CLOSE_PAYLOAD},
            ),
            response("Added the silhouettes."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Mountain silhouettes")))
    assert len(captured) == 2
    assert result.successful_tools == 1
    returned = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert returned["status"] == "ok"
    assert returned["batch_operations"] == 5
    assert "restored 5 missing operation closing brace(s)" in returned["correction_details"]


def test_reversed_arc_box_is_reordered_through_native_runner(monkeypatch, settings):
    payload = json.dumps(
        [
            {
                "tool": "draw_rectangle",
                "arguments": {
                    "color": "#40E0D0",
                    "x1": 70,
                    "y1": 135,
                    "x2": 130,
                    "y2": 150,
                },
            },
            {
                "tool": "draw_arc",
                "arguments": {
                    "anti_alias": True,
                    "color": "#B71C1C",
                    "end_angle": 360,
                    "start_angle": 180,
                    "width": 10,
                    "x1": 65,
                    "y1": 135,
                    "x2": 135,
                    "y2": 120,
                },
            },
        ]
    )
    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": payload}),
            response("Added the bridge arch."),
        ],
    )
    result = asyncio.run(run_painter(settings, PainterRequest("Bridge arch")))
    assert len(captured) == 2
    assert result.successful_tools == 1
    returned = next(item["result"] for item in result.trace if item["kind"] == "tool_result")
    assert returned["status"] == "ok"
    assert returned["batch_operations"] == 2
    assert (
        "operations[1].arguments.y1/y2: reordered 135,120 -> 120,135"
        in returned["correction_details"]
    )
    strict = CanvasTools(Canvas()).draw_arc(
        65, 135, 135, 120, 180, 360, "#B71C1C", width=10, anti_alias=True
    )
    assert strict["status"] == "error"
    assert "Bounding box requires" in strict["message"]


@pytest.mark.parametrize(
    "payload",
    [
        '[{"tool":"draw_line","arguments":{"width":2,unknown":15}}]',
        '[{"tool":"draw_line","arguments":{"width":2,x1":15}}',
        '[{"tool":"draw_line","arguments":{"width":2,x1":15,"x1":16}}]',
        '[{"tool":"draw_line","arguments":{"x1":1,"y1":2}}',
    ],
)
def test_key_quote_repair_does_not_accept_unknown_incomplete_or_duplicate_json(payload):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(payload)
    assert result["status"] == "error"
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


@pytest.mark.parametrize(
    "payload",
    [
        '{"tool":"fill_background","arguments":{"color":"#000000"}}',
        '{"operations":[{"tool":"fill_background","arguments":{"color":"#000000"}}]}',
        '```json\n[{"tool":"fill_background","arguments":{"color":"#000000"}}]\n```',
    ],
)
def test_unambiguous_batch_envelope_executes(payload):
    canvas = Canvas()
    result = drawing_tools(canvas)[-1].func(payload)
    assert result["status"] == "ok"
    assert canvas.revision == 1


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ("[]", "Empty batch"),
        ("null", "JSON array"),
        ("[" + ",".join(["{}"] * 21) + "]", "21 operations"),
        ('[{"tool":}]', "line 1, column"),
        ('[{"tool":"fill_background","arguments":{"color":"#000000"}}]```', "Invalid batch JSON"),
        ('{"operations":[],"extra":true}', "JSON array"),
    ],
)
def test_batch_failure_diagnostics_preserve_atomicity(payload, message):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(payload)
    assert result["status"] == "error"
    assert message in result["message"]
    assert canvas.revision == 0
    assert canvas.png_bytes() == before


@pytest.mark.parametrize(
    ("payload", "expected_repairs"),
    [
        (
            '[{"tool":"draw_line","arguments":{x1":10,"y1":20,"x2":50,'
            '"y2":60,"color":"#000000"} }]',
            1,
        ),
        (
            '[{"tool":"fill_background","arguments":{color":"#000000"} },'
            '{"tool":"draw_line","arguments":{"x1":10,"y1":20,"x2":50,'
            '"y2":60,"color":"#FFFFFF"}]',
            2,
        ),
        (
            '[{"tool":"fill_background","arguments":{"color":"#000000"} },'
            '{"tool":"draw_line","arguments":{"x1":10,"y1":20,"x2":50,'
            '"y2":60,"color":"#FFFFFF"}]',
            1,
        ),
    ],
)
def test_staged_repairs_handle_mixed_and_whitespace_boundaries(payload, expected_repairs):
    canvas = Canvas()
    tools = CanvasTools(canvas)
    corrections = []
    operations = normalize_batch(payload, tools, corrections=corrections)
    assert len(corrections) == expected_repairs
    assert tools.draw_batch(operations)["status"] == "ok"
    assert canvas.revision == 1


@pytest.mark.parametrize(
    "payload",
    [
        '[{"tool":"fill_background","arguments":{"color":"#000000"},"unknown":1]',
        '[{"tool":"fill_background","arguments":{"color":"#000000"},'
        '{"tool":"draw_points","arguments":{"points":[[1,2],"color":"#FFFFFF"}]',
        '[{"tool":"fill_background","arguments":{"color":"#000000"},]',
        '[{"tool":"fill_background","arguments":{color":"#000000","color":"#FFFFFF"}]',
    ],
)
def test_structural_repair_refuses_incomplete_or_ambiguous_payload(payload):
    canvas = Canvas()
    before = canvas.png_bytes()
    result = drawing_tools(canvas)[-1].func(payload)
    assert result["status"] == "error"
    assert canvas.png_bytes() == before


def test_quote_repair_preserves_escaped_string_data():
    from app.infrastructure.agents.batch import decode_json

    value = r'{"tool":"draw_line","arguments":{"color":"literal ,x1\": text",x1":10}}'
    result = decode_json(value)
    assert result["arguments"] == {"color": 'literal ,x1": text', "x1": 10}


def test_bezier_control_point_error_rejected_before_preview(monkeypatch, settings):
    canvas = Canvas()
    before = canvas.png_bytes()
    payload = [
        {"tool": "fill_background", "arguments": {"color": "#000000"}},
        {
            "tool": "draw_bezier_curve",
            "arguments": {
                "points": [[190, 120], [195, 125], [200, 120], [205, 125]],
                "color": "#FFFFFF",
                "width": 2,
                "anti_alias": True,
            },
        },
    ]
    result = drawing_tools(canvas)[-1].func(json.dumps(payload))
    assert result["status"] == "error"
    assert "points[3][0]" in result["message"]
    assert "received 205" in result["message"]
    assert canvas.png_bytes() == before
    assert canvas.revision == 0

    captured = fake_provider(
        monkeypatch,
        [
            response(tool="draw_batch", arguments={"operations": json.dumps(payload)}),
            response(tool="fill_background", arguments={"color": "#000000"}, call_id="recovery"),
            response("Added the background."),
        ],
    )
    native = asyncio.run(run_painter(settings, PainterRequest("Bezier replay")))
    rejected = next(item["result"] for item in native.trace if item["kind"] == "tool_result")
    assert rejected["stage"] == "adapter_validation"
    assert "points[3][0]" in rejected["message"]
    assert image_in(captured[0]) == image_in(captured[1])
    assert native.revision == 1
