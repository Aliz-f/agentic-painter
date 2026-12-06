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
    assert guard.metrics()["tool_invocations"] == 6
    assert guard.metrics()["tool_errors"] == 6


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
    rejection = guard.authorize([second])
    assert rejection["stage"] == "turn_guard"
    assert rejection["guard_reason"] == "refinement_pixel_budget"
    assert rejection["projected_changed_pixels"] == 20000
    assert rejection["refinement_budget"] == {
        "limit_pixels": 14000,
        "changed_pixels": 10000,
        "remaining_net_pixels": 4000,
        "limit_fraction": 0.35,
    }
    assert "4000 net pixels remaining" in rejection["message"]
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


def test_initial_background_permission_and_restart_diagnostics():
    canvas = Canvas()
    guard = PainterTurnPolicy(RunRequest("Test"), canvas)
    fill = {"tool": "fill_background", "arguments": {"color": "#0000FF"}}
    gradient = {
        "tool": "draw_gradient",
        "arguments": {
            "x1": 0,
            "y1": 0,
            "x2": 199,
            "y2": 199,
            "start_color": "#0000FF",
            "end_color": "#FFFFFF",
            "direction": "vertical",
        },
    }
    assert guard.background_reset_allowed
    assert guard.background_operations_remaining == 2
    assert guard.authorize([fill, gradient]) is None
    rejected = guard.authorize([fill, gradient, gradient])
    assert rejected["operation_index"] == 3
    assert rejected["operation_tool"] == "draw_gradient"
    assert rejected["background_reset_allowed"] is True
    assert "At most two" in rejected["message"]
    assert canvas.revision == 0
    assert guard.background_operations_remaining == 2
    canvas.draw_batch([fill])
    guard.observe({"status": "ok"}, [fill])
    assert guard.background_operations_remaining == 1
    assert guard.authorize([gradient]) is None
    canvas.draw_batch([gradient])
    guard.observe({"status": "ok"}, [gradient])
    assert not guard.background_reset_allowed
    assert guard.authorize([fill])["background_reset_allowed"] is False
    guard.start(2)
    assert not guard.background_reset_allowed
    assert "refinement rounds" in guard.authorize([fill])["message"]


def test_initial_regional_operation_locks_background_reset():
    canvas = Canvas()
    guard = PainterTurnPolicy(RunRequest("Test"), canvas)
    points = {"tool": "draw_points", "arguments": {"points": [[50, 50]], "color": "#FF0000"}}
    fill = {"tool": "fill_background", "arguments": {"color": "#0000FF"}}
    assert guard.authorize([points]) is None
    canvas.draw_batch([points])
    guard.observe({"status": "ok"}, [points])
    assert not guard.background_reset_allowed
    rejected = guard.authorize([fill])
    assert "must precede" in rejected["message"]
    assert rejected["operation_index"] == 1


def test_response_recovery_defers_siblings_without_losing_first_diagnostic():
    guard = PainterTurnPolicy(RunRequest("Test"), Canvas())
    guard.start_request()
    assert guard.begin_attempt() is None
    guard.observe({"status": "error", "message": "y1 received 590"}, [])
    for _ in range(7):
        result = guard.begin_attempt()
        assert result["guard_reason"] == "response_recovery"
    assert guard.reason is None
    assert guard.attempts == 1
    assert guard.consecutive_errors == 1
    assert guard.metrics()["deferred_tools"] == 7
    assert guard.last_error == "y1 received 590"
    guard.start(2)
    assert guard.recovery_error == "y1 received 590"
    guard.start_request()
    assert guard.begin_attempt() is None
    guard.observe({"status": "ok"}, [{"tool": "draw_line", "arguments": {}}])
    assert guard.recovery_error == ""
