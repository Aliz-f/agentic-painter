import asyncio
import json

import pytest
from test_painter import fake_provider, image_in, response

from app.infrastructure.agents.painter import PainterRequest, drawing_tools
from app.infrastructure.canvas import Canvas
from app.painter_demo import run_painter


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
