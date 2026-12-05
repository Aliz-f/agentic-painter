import asyncio
import json

from google.genai import types
from test_painter import BATCH, fake_provider, image_in, response
from test_painter_quality import progress_in

from app import painter_demo
from app.infrastructure.agents.demo_context import compact_history, time_guidance
from app.infrastructure.agents.painter import PainterRequest
from app.painter_demo import DemoJournal, run_painter


def exchange(i):
    call = types.FunctionCall(id=str(i), name="draw_batch", args={"operations": "x" * 100})
    result = types.FunctionResponse(id=str(i), name="draw_batch", response={"status": "ok"})
    return [
        types.Content(role="model", parts=[types.Part(function_call=call)]),
        types.Content(role="user", parts=[types.Part(function_response=result)]),
    ]


def test_compaction_retains_task_recent_pairs_and_unmatched_content():
    task = types.Content(role="user", parts=[types.Part(text="Paint a scene.")])
    mixed = types.Content(role="model", parts=[types.Part(text="Keep this.")])
    unmatched = exchange(99)[0]
    contents = [task, *exchange(0), mixed, unmatched]
    for i in range(1, 6):
        contents.extend(exchange(i))
    shortened, count = compact_history(contents, char_limit=1)
    assert count == 3
    assert shortened == [task, mixed, unmatched, *exchange(3), *exchange(4), *exchange(5)]
    assert len(contents) == 15


def test_latency_guidance_reserves_final_response_without_claiming_blank_success():
    base = {
        "seconds_remaining": 60,
        "model_calls_after_this": 20,
        "tool_calls_remaining": 100,
        "recent_response_ms": [25000.0, 30000.0, 28000.0],
    }
    assert time_guidance(**base, has_artwork=True)["finish_now"]
    assert not time_guidance(**base, has_artwork=False)["finish_now"]
    assert not time_guidance(**{**base, "seconds_remaining": 200}, has_artwork=True)["finish_now"]
    assert time_guidance(**{**base, "model_calls_after_this": 0}, has_artwork=True)["finish_now"]


def test_native_request_compaction_keeps_current_png_and_full_local_trace(
    monkeypatch, settings, tmp_path
):
    monkeypatch.setattr(painter_demo, "HISTORY_CHAR_LIMIT", 1)
    replies = [
        response(
            tool="draw_batch",
            arguments={"operations": json.dumps(BATCH)},
            call_id=f"draw{i}",
        )
        for i in range(6)
    ]
    captured = fake_provider(monkeypatch, [*replies, response("Painted the scene.")])
    journal = DemoJournal(tmp_path, progress=False)
    result = asyncio.run(
        run_painter(settings, PainterRequest("A red circle on blue"), journal=journal)
    )
    assert result.successful_tools == 6
    assert image_in(captured[-1]) == result.png
    progress = progress_in(captured[-1])
    assert progress["older_tool_exchanges_omitted"] == 3
    assert progress["repeated_primitive_operations"] == 10
    messages = captured[-1]["messages"]
    serialized = json.dumps(messages)
    assert "A red circle on blue" in serialized
    assert '"draw0"' not in serialized
    assert '"draw5"' in serialized
    summary = json.loads((journal.path / "summary.json").read_text())
    assert summary["history_compaction_requests"] > 0
    assert summary["max_omitted_tool_exchanges"] == 3
    assert summary["repeated_primitive_operations"] == 10
    assert len([item for item in result.trace if item["kind"] == "tool_call"]) == 6
    assert len([item for item in result.trace if item["kind"] == "tool_result"]) == 6
