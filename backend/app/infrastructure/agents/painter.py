"""Reusable Painter agent factory and provider-facing drawing tool declarations."""

import asyncio
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from inspect import signature
from pathlib import Path
from threading import Lock
from time import monotonic

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool
from google.genai import types

from app.config import Settings
from app.infrastructure.agents.batch import (
    BatchGuard,
    CoordinateRangeError,
    EmptyBatchError,
    annotate_corrections,
    normalize_arguments,
    normalize_batch,
)
from app.infrastructure.agents.model import create_model
from app.infrastructure.agents.turn_policy import PainterTurnPolicy
from app.infrastructure.agents.vision import make_canvas_callback
from app.infrastructure.canvas import Canvas, CanvasTools
from app.infrastructure.canvas.tools import ToolResult

PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "painter.txt"
PAINTER_NAME = "painter"


class PainterError(RuntimeError):
    """Painter execution did not produce a valid completed turn."""


class PainterLimitError(PainterError):
    """Standalone Painter execution budget was exhausted."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Painter {reason.replace('_', ' ')} reached.")


@dataclass(frozen=True)
class PainterRequest:
    """Artwork task data; later Critic feedback can use this same contract."""

    subject: str
    style: str = ""
    feedback: str = ""

    def __post_init__(self) -> None:
        for name, limit in (("subject", 2000), ("style", 1000), ("feedback", 4000)):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError(f"{name} must be a string of at most {limit} characters.")
        if not self.subject.strip():
            raise ValueError("subject must not be blank.")

    def message(self) -> types.Content:
        return types.Content(
            role="user",
            parts=[types.Part(text=json.dumps(asdict(self), ensure_ascii=False))],
        )


def _freeze(value):
    """Hashable, typed normalized arguments; numeric equality ignores 1 vs 1.0."""
    if isinstance(value, Mapping):
        return tuple(sorted((key, _freeze(item)) for key, item in value.items()))
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


class OperationAudit:
    """Track repeated committed operations, not merely identical resulting images."""

    def __init__(self) -> None:
        self.seen: set[tuple] = set()

    def record(self, operations, canvas_tools):
        repeats = 0
        for operation in operations:
            name = operation["tool"]
            bound = signature(getattr(canvas_tools, name)).bind(**operation["arguments"])
            bound.apply_defaults()
            key = (name, _freeze(bound.arguments))
            repeats += int(key in self.seen)
            self.seen.add(key)
        return repeats


class DrawingFunctionTool(FunctionTool):
    """Preserve native ADK declarations and invocation; normalize before ADK validation."""

    def __init__(
        self,
        func,
        canvas_tools: CanvasTools,
        canvas: Canvas,
        execution_lock,
        audit,
        policy: PainterTurnPolicy | None = None,
    ) -> None:
        super().__init__(func)
        self.canvas_tools = canvas_tools
        self.canvas = canvas
        self.execution_lock = execution_lock
        self.audit = audit
        self.policy = policy

    async def run_async(self, *, args, tool_context):
        # ADK owns dispatch; serialize mutations and their measurements per run.
        async with self.execution_lock:
            started = monotonic()
            before = self.canvas.png_bytes()
            if self.policy is not None and (rejected := self.policy.begin_attempt()):
                return {**rejected, "tool_duration_ms": round((monotonic() - started) * 1000, 3)}
            result, operations = await self._execute(args, tool_context)
            if self.policy is not None:
                self.policy.observe(result, operations)
            if result.get("status") == "ok":
                result = {**result, "canvas_changed": before != self.canvas.png_bytes()}
            return {**result, "tool_duration_ms": round((monotonic() - started) * 1000, 3)}

    async def _execute(self, args, tool_context):
        corrections: list[str] = []
        try:
            if self.name == "draw_batch":
                if not isinstance(args, dict) or set(args) != {"operations"}:
                    raise ValueError("Expected exactly the operations parameter (JSON array text).")
                operations = normalize_batch(
                    args["operations"], self.canvas_tools, corrections=corrections
                )
                # Native ADK receives only a scalar string, not nested Pydantic objects.
                normalized = {"operations": json.dumps(operations, separators=(",", ":"))}
            else:
                normalized = normalize_arguments(self.func, args, corrections=corrections)
        except EmptyBatchError as exc:
            if (
                self.policy is not None
                and self.policy.primitives > 0
                and self.canvas.png_bytes() != self.policy.initial_png
            ):
                self.policy.reason = "painter_empty_batch"
                return self.policy.reject(str(exc)), []
            return {"status": "error", "message": str(exc), "stage": "adapter_validation"}, []
        except ValueError as exc:
            return (
                annotate_corrections(
                    {
                        "status": "error",
                        "message": str(exc),
                        "stage": "adapter_validation",
                        **(
                            {"error_code": "coordinate_range"}
                            if isinstance(exc, CoordinateRangeError)
                            else {}
                        ),
                    },
                    corrections,
                ),
                [],
            )
        if self.name != "draw_batch":
            operations = [{"tool": self.name, "arguments": normalized}]
        if self.policy is not None and (rejected := self.policy.authorize(operations)):
            return rejected, []
        result = await super().run_async(args=normalized, tool_context=tool_context)
        if result.get("status") != "ok":
            result = {**result, "stage": "native_tool_execution"}
        else:
            if self.name == "draw_batch":
                result = {**result, "batch_operations": len(operations)}
            result = {
                **result,
                "repeated_operations": self.audit.record(operations, self.canvas_tools),
            }
        return annotate_corrections(result, corrections), operations


def drawing_tools(
    canvas: Canvas,
    *,
    enable_batch: bool = True,
    batch_guard: BatchGuard | None = None,
    policy: PainterTurnPolicy | None = None,
) -> list[FunctionTool]:
    """Bind fourteen primitives and a scalar JSON batch declaration to this run."""
    tools = CanvasTools(canvas)
    execution_lock = asyncio.Lock()
    audit = OperationAudit()
    functions = [
        DrawingFunctionTool(fn, tools, canvas, execution_lock, audit, policy)
        for fn in tools.functions()
        if fn.__name__ != "draw_batch"
    ]
    if enable_batch:

        def draw_batch(operations: str) -> ToolResult:
            """Apply 1..20 ordered primitives atomically. JSON pixel array (0..199), or object with coordinate_space=normalized_1000 and operations array (positions 0..999; exact edge 1000 is corrected, sizes stay in pixels). Prefer 2..5. Never send an empty batch."""
            if batch_guard is not None and (rejected := batch_guard.reject_if_disabled()):
                return rejected
            try:
                normalized = normalize_batch(operations, tools)
            except ValueError as exc:
                return {"status": "error", "message": str(exc)}
            return tools.draw_batch(normalized)

        functions.append(
            DrawingFunctionTool(draw_batch, tools, canvas, execution_lock, audit, policy)
        )
    return functions


def tool_budget(max_tool_calls: int):
    """A demo-scoped ADK before-tool guard; not the future per-round loop policy."""
    count = 0
    lock = Lock()

    def before_tool_callback(tool, args, tool_context):
        nonlocal count
        with lock:
            if count >= max_tool_calls:
                raise PainterLimitError("tool_call_limit")
            count += 1
        return None

    return before_tool_callback


def build_painter(
    settings: Settings,
    canvas: Canvas,
    *,
    enable_batch: bool = True,
    max_tool_calls: int | None = None,
    policy: PainterTurnPolicy | None = None,
) -> LlmAgent:
    """Construct a fresh run-local agent; no drawing or provider requests here."""
    if max_tool_calls is not None and (
        type(max_tool_calls) is not int or not 1 <= max_tool_calls <= 300
    ):
        raise ValueError("max_tool_calls must be an integer in 1..300.")
    guard = BatchGuard()
    vision = make_canvas_callback(canvas.png_bytes)
    budget = tool_budget(max_tool_calls) if max_tool_calls is not None else None

    def before_model_callback(callback_context, llm_request):
        vision(callback_context, llm_request)
        guard.filter_request(llm_request)
        return None

    def before_tool_callback(tool, args, tool_context):
        if budget is not None:
            budget(tool, args, tool_context)
        if tool.name == "draw_batch" and policy is None:
            return guard.reject_if_disabled()
        return None

    def after_tool_callback(tool, args, tool_context, tool_response):
        if tool.name == "draw_batch" and tool_response.get("stage") != "turn_guard":
            return guard.observe(tool_response)
        return None

    return LlmAgent(
        name=PAINTER_NAME,
        description="Creates and refines actual 200x200 artwork using drawing tools.",
        model=create_model(settings),
        instruction=PROMPT_PATH.read_text(encoding="utf-8"),
        tools=drawing_tools(canvas, enable_batch=enable_batch, batch_guard=guard, policy=policy),
        before_model_callback=before_model_callback,
        before_tool_callback=before_tool_callback,
        after_tool_callback=after_tool_callback,
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
        output_key="painter_summary",
    )
