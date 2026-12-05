import pytest

from app.domain.painting import RunRequest
from app.infrastructure.agents.turn_policy import PainterTurnPolicy, significant_change
from app.infrastructure.canvas import Canvas


def test_fork_is_independent():
    canvas = Canvas()
    canvas.fill_background("#0000FF")
    copy = canvas.fork()
    copy.fill_background("#00FF00")
    assert copy.png_bytes() != canvas.png_bytes()
    assert canvas.revision == 1


def test_consecutive_errors_bound_even_parallel_tool_groups():
    guard = PainterTurnPolicy(RunRequest("Test"), Canvas())
    for _ in range(5):
        assert guard.begin_attempt() is None
        guard.observe({"status": "error"}, [])
    assert guard.reason == "painter_consecutive_errors"
    assert guard.begin_attempt()["stage"] == "turn_guard"
    assert guard.attempts == 5


def test_background_policy_does_not_mutate_failed_batches():
    canvas = Canvas()
    guard = PainterTurnPolicy(RunRequest("Test"), canvas)
    fill = {"tool": "fill_background", "arguments": {"color": "#0000FF"}}
    line = {
        "tool": "draw_line",
        "arguments": {"x1": 0, "x2": 10, "y1": 0, "y2": 10, "color": "#FF0000"},
    }
    assert guard.authorize([line, fill])["stage"] == "turn_guard"
    assert guard.authorize([fill, line]) is None
    assert canvas.revision == 0
    assert not guard.background_used


def test_cumulative_preview_blocks_several_individually_small_edits():
    canvas = Canvas()
    canvas.fill_background("#0000FF")
    guard = PainterTurnPolicy(RunRequest("Test"), canvas)
    guard.start(2)
    first = {
        "tool": "draw_rectangle",
        "arguments": {"x1": 0, "y1": 0, "x2": 49, "y2": 199, "color": "#000000"},
    }
    second = {
        "tool": "draw_rectangle",
        "arguments": {"x1": 50, "y1": 0, "x2": 99, "y2": 199, "color": "#000000"},
    }
    assert guard.authorize([first]) is None
    canvas.draw_batch([first])
    guard.observe({"status": "ok"}, [first])
    before = canvas.png_bytes()
    assert guard.authorize([second])["stage"] == "turn_guard"
    assert canvas.png_bytes() == before
    assert significant_change(guard.initial_png, before) == 0.25


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_painter_calls": 0},
        {"max_refinement_calls": 41},
        {"max_critic_calls": True},
        {"max_refinement_change": float("nan")},
        {"max_refinement_change": 1.1},
        {"model_request_seconds": 0},
    ],
)
def test_new_limit_validation(kwargs):
    with pytest.raises(ValueError):
        RunRequest(**kwargs)
