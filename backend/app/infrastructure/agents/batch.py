"""Normalize provider batch arguments without weakening strict canvas validation."""

import inspect
import math
import re
from threading import Lock
from typing import Any, get_args, get_origin

from app.infrastructure.canvas.engine import DRAWING_NAMES
from app.infrastructure.canvas.tools import CanvasTools, ToolResult
from app.infrastructure.canvas.validation import MAX_BATCH_OPERATIONS

MAX_BATCH_FAILURES = 2
INTEGER = re.compile(r"[+-]?[0-9]{1,20}")
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def normalize_value(value: Any, annotation: Any, name: str) -> Any:
    """Accept unambiguous representations; never round, clamp or convert strings as text."""
    if annotation is int:
        if type(value) is int:
            return value
        if isinstance(value, str) and INTEGER.fullmatch(value):
            return int(value)
        # Some providers serialize JSON integer values as integral floats.
        if type(value) is float and math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValueError(f"{name} must be an integer; use JSON numbers without quotes.")
    if annotation is float:
        if isinstance(value, str) and len(value) <= 64 and DECIMAL.fullmatch(value):
            value = float(value)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite JSON number.")
        return value
    if annotation is bool:
        if type(value) is bool:
            return value
        if type(value) is str and value.lower() in ("true", "false"):
            return value.lower() == "true"
        raise ValueError(f"{name} must be a JSON boolean (true or false).")
    if annotation is str:
        if isinstance(value, str):
            return value
        raise ValueError(f"{name} must be a string.")
    if get_origin(annotation) is list:
        if not isinstance(value, list) or len(value) > 500:
            raise ValueError(f"{name} must be a bounded JSON array.")
        (item_type,) = get_args(annotation)
        return [
            normalize_value(item, item_type, f"{name}[{index}]")
            for index, item in enumerate(value)
        ]
    raise ValueError(f"{name}: unsupported argument type.")


def normalize_batch(operations: list[dict[str, Any]], tools: CanvasTools) -> list[dict[str, Any]]:
    """Use the registered primitive signatures as the sole type contract."""
    if not isinstance(operations, list) or not 1 <= len(operations) <= MAX_BATCH_OPERATIONS:
        raise ValueError("Batch requires 1..20 operations.")
    normalized = []
    for index, operation in enumerate(operations, start=1):
        try:
            if not isinstance(operation, dict) or set(operation) != {"tool", "arguments"}:
                raise ValueError("Expected tool and arguments.")
            name, arguments = operation["tool"], operation["arguments"]
            if not isinstance(name, str) or name not in DRAWING_NAMES:
                raise ValueError("Unknown or disallowed primitive.")
            if not isinstance(arguments, dict) or not all(isinstance(k, str) for k in arguments):
                raise ValueError("arguments must be a JSON object.")
            signature = inspect.signature(getattr(tools, name))
            try:
                signature.bind(**arguments)
            except TypeError as exc:
                raise ValueError("Invalid argument names or missing required arguments.") from exc
            normalized.append(
                {
                    "tool": name,
                    "arguments": {
                        key: normalize_value(value, signature.parameters[key].annotation, key)
                        for key, value in arguments.items()
                    },
                }
            )
        except ValueError as exc:
            raise ValueError(f"Operation {index}: {exc}") from exc
    return normalized


class BatchGuard:
    """Run-local circuit breaker: two consecutive failed batches disable batch."""

    def __init__(self) -> None:
        self._failures = 0
        self._disabled = False
        self._lock = Lock()

    @property
    def disabled(self) -> bool:
        with self._lock:
            return self._disabled

    def reject_if_disabled(self) -> ToolResult | None:
        if self.disabled:
            return {
                "status": "error",
                "message": "Batch disabled for this run after repeated errors. Use individual tools.",
            }
        return None

    def observe(self, result: dict[str, Any]) -> ToolResult | None:
        """Count returned errors, including errors raised by ADK argument validation."""
        with self._lock:
            if self._disabled:
                return None
            if result.get("status") == "ok":
                self._failures = 0
                return None
            self._failures += 1
            if self._failures < MAX_BATCH_FAILURES:
                return None
            self._disabled = True
            return {
                "status": "error",
                "message": (
                    "Batch disabled after two consecutive failed batches. "
                    "Do not retry draw_batch; use individual drawing tools."
                ),
            }

    def filter_request(self, request: Any) -> None:
        """Remove batch from future declarations; preserve all other tools and history."""
        if not self.disabled:
            return
        request.tools_dict.pop("draw_batch", None)
        for group in request.config.tools or []:
            if group.function_declarations:
                group.function_declarations = [
                    declaration
                    for declaration in group.function_declarations
                    if declaration.name != "draw_batch"
                ]
