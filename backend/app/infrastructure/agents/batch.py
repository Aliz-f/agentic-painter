"""Normalize provider batch arguments without weakening strict canvas validation."""

import inspect
import json
import math
import re
from collections.abc import Mapping
from threading import Lock
from typing import Any, get_args, get_origin

from app.infrastructure.agents.clipping import clip_polygon, clip_polyline
from app.infrastructure.canvas.engine import DRAWING_NAMES
from app.infrastructure.canvas.tools import CanvasTools, ToolResult
from app.infrastructure.canvas.validation import CANVAS_HEIGHT, CANVAS_WIDTH, MAX_BATCH_OPERATIONS

MAX_BATCH_FAILURES = 2
MAX_BATCH_JSON_BYTES = 100_000
COORDINATE_FIELDS = frozenset({"x", "y", "x1", "y1", "x2", "y2", "points"})
X_COORDINATE_FIELDS = ("x", "x1", "x2")
Y_COORDINATE_FIELDS = ("y", "y1", "y2")
COLOR_FIELDS = frozenset({"color", "start_color", "end_color", "outline_color"})
BOX_TOOLS = frozenset(
    {
        "draw_rectangle",
        "draw_ellipse",
        "draw_gradient",
        "draw_arc",
        "draw_rounded_rectangle",
        "draw_pattern",
    }
)
INTEGER = re.compile(r"[+-]?[0-9]{1,20}")
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
QUOTED_HEX_COLOR = re.compile(r'"#[0-9a-fA-F]{6}"')


def _known_json_fields() -> tuple[str, ...]:
    fields = {"tool", "arguments", "operations"}
    for name in DRAWING_NAMES:
        fields.update(inspect.signature(getattr(CanvasTools, name)).parameters)
    fields.discard("self")
    return tuple(sorted(fields, key=lambda field: (-len(field), field)))


_MISSING_FIELD_OPEN_QUOTE = re.compile(
    r"(?P<prefix>[{,]\s*)(?P<key>"
    + "|".join(re.escape(field) for field in _known_json_fields())
    + r')(?P<suffix>"\s*:)'
)
_MISSING_OPERATION_CLOSE_BEFORE_NEXT = re.compile(r'(?<!})}(?P<separator>\s*,\s*)(?={"tool"\s*:)')
_MISSING_OPERATION_CLOSE_AT_END = re.compile(r"(?<!})}(?P<suffix>\s*]\s*)$")


def normalize_value(
    value: Any,
    annotation: Any,
    name: str,
    *,
    coordinate: bool = False,
    corrections: list[str] | None = None,
) -> Any:
    """Normalize typed values; repair only the exact one-past-edge coordinate."""
    if annotation is int:
        original = value
        if type(value) is int:
            pass
        elif isinstance(value, str) and INTEGER.fullmatch(value):
            value = int(value)
        elif type(value) is float and math.isfinite(value) and value.is_integer():
            value = int(value)
        else:
            raise ValueError(f"{name} must be an integer; use JSON numbers without quotes.")
        if corrections is not None and type(original) is not int:
            corrections.append(f"{name}: converted to integer")
        if coordinate and value == CANVAS_WIDTH:
            value = CANVAS_WIDTH - 1
            if corrections is not None:
                corrections.append(f"{name}: 200 -> 199")
        return value
    if annotation is float:
        if isinstance(value, str) and len(value) <= 64 and DECIMAL.fullmatch(value):
            value = float(value)
            if corrections is not None:
                corrections.append(f"{name}: converted to number")
        if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
            raise ValueError(f"{name} must be a finite JSON number.")
        return value
    if annotation is bool:
        if type(value) is bool:
            return value
        if type(value) is str and value.lower() in ("true", "false"):
            if corrections is not None:
                corrections.append(f"{name}: converted to boolean")
            return value.lower() == "true"
        raise ValueError(f"{name} must be a JSON boolean (true or false).")
    if annotation is str:
        if isinstance(value, str):
            field = name.rsplit(".", 1)[-1]
            if field in COLOR_FIELDS and QUOTED_HEX_COLOR.fullmatch(value):
                if corrections is not None:
                    corrections.append(f"{name}: removed redundant color quotes")
                return value[1:-1]
            return value
        raise ValueError(f"{name} must be a string.")
    if get_origin(annotation) is list:
        if not isinstance(value, list) or len(value) > 500:
            raise ValueError(f"{name} must be a bounded JSON array.")
        (item_type,) = get_args(annotation)
        return [
            normalize_value(
                item,
                item_type,
                f"{name}[{index}]",
                coordinate=coordinate,
                corrections=corrections,
            )
            for index, item in enumerate(value)
        ]
    raise ValueError(f"{name}: unsupported argument type.")


def normalize_arguments(
    function,
    arguments: dict[str, Any],
    *,
    prefix: str = "",
    corrections: list[str] | None = None,
) -> dict[str, Any]:
    """Bind the allowlisted function signature before any ADK argument coercion."""
    if not isinstance(arguments, dict) or not all(isinstance(k, str) for k in arguments):
        raise ValueError("arguments must be a JSON object.")
    signature = inspect.signature(function)
    try:
        signature.bind(**arguments)
    except TypeError as exc:
        raise ValueError("Invalid argument names or missing required arguments.") from exc
    normalized = {
        key: normalize_value(
            value,
            signature.parameters[key].annotation,
            f"{prefix}{key}",
            coordinate=key in COORDINATE_FIELDS,
            corrections=corrections,
        )
        for key, value in arguments.items()
    }
    for fields, maximum in (
        (X_COORDINATE_FIELDS, CANVAS_WIDTH - 1),
        (Y_COORDINATE_FIELDS, CANVAS_HEIGHT - 1),
    ):
        for key in fields:
            if key not in normalized:
                continue
            value = normalized[key]
            if not 0 <= value <= maximum:
                raise ValueError(
                    f"{prefix}{key} must be in 0..{maximum}; received {value}. "
                    "The canvas is 200x200; scale intended positions into 0..199 "
                    "before calling the tool."
                )
    if function.__name__ in BOX_TOOLS:
        for first, second in (("x1", "x2"), ("y1", "y2")):
            if normalized[first] > normalized[second]:
                original = (normalized[first], normalized[second])
                normalized[first], normalized[second] = normalized[second], normalized[first]
                if corrections is not None:
                    corrections.append(
                        f"{prefix}{first}/{second}: reordered "
                        f"{original[0]},{original[1]} -> "
                        f"{normalized[first]},{normalized[second]}"
                    )
    if function.__name__ == "draw_polygon":
        return clip_polygon(normalized, prefix=prefix, corrections=corrections)
    if function.__name__ == "draw_polyline":
        return clip_polyline(normalized, prefix=prefix, corrections=corrections)
    return normalized


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object field.")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Nonfinite JSON number.")


class EmptyBatchError(ValueError):
    """An explicitly empty array cannot draw anything."""


def decode_json(
    value: str, *, corrections: list[str] | None = None, label: str = "operations"
) -> Any:
    """Parse bounded JSON with narrow, allowlisted provider-transport repairs."""
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError as exc:
        raise ValueError("Invalid batch JSON encoding.") from exc
    if size > MAX_BATCH_JSON_BYTES:
        raise ValueError("Batch JSON exceeds the 100000-byte limit.")
    try:
        return json.loads(value, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        repaired = value
        repair_notes = []
        if exc.msg == "Expecting property name enclosed in double quotes":
            repaired, count = _MISSING_FIELD_OPEN_QUOTE.subn(
                r'\g<prefix>"\g<key>\g<suffix>', repaired
            )
            if count:
                repair_notes.append(f"{label}: restored {count} missing opening field quote(s)")
        if repaired.lstrip().startswith("["):
            repaired, between = _MISSING_OPERATION_CLOSE_BEFORE_NEXT.subn(
                r"}}\g<separator>", repaired
            )
            repaired, final = _MISSING_OPERATION_CLOSE_AT_END.subn(r"}}\g<suffix>", repaired)
            if between + final:
                repair_notes.append(
                    f"{label}: restored {between + final} missing operation closing brace(s)"
                )
        if repair_notes:
            try:
                result = json.loads(
                    repaired,
                    object_pairs_hook=_unique_object,
                    parse_constant=_reject_constant,
                )
            except (json.JSONDecodeError, ValueError, RecursionError, UnicodeError):
                pass
            else:
                if corrections is not None:
                    corrections.extend(repair_notes)
                return result
        raise ValueError(
            f"Invalid batch JSON at line {exc.lineno}, column {exc.colno}; "
            "use a short JSON array of operation objects or an individual drawing tool."
        ) from exc
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise ValueError("Invalid batch JSON; use a JSON array of operation objects.") from exc


def decode_batch(value: Any, *, corrections: list[str] | None = None) -> list:
    """Accept supported envelopes and delegate narrow syntax repairs to decode_json."""
    if isinstance(value, str):
        # A complete Markdown fence can be removed without guessing any JSON content.
        # Apply the original input size limit before removing the envelope.
        if len(value.encode("utf-8", errors="surrogatepass")) > MAX_BATCH_JSON_BYTES:
            raise ValueError("Batch JSON exceeds the 100000-byte limit.")
        fenced = re.fullmatch(r"\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n```\s*", value, re.DOTALL)
        if fenced:
            value = fenced.group(1)
            if corrections is not None:
                corrections.append("operations: removed complete JSON code fence")
        value = decode_json(value, corrections=corrections)
    if isinstance(value, dict):
        if set(value) == {"operations"} and isinstance(value["operations"], list):
            value = value["operations"]
            if corrections is not None:
                corrections.append("operations: removed redundant array wrapper")
        elif "tool" in value and "operations" not in value:
            value = [value]
            if corrections is not None:
                corrections.append("operations: wrapped single operation in array")
    if not isinstance(value, list):
        raise ValueError(
            "Batch requires a JSON array of operation objects; use an individual tool "
            "for a single drawing operation."
        )
    if not value:
        raise EmptyBatchError(
            "Empty batch: no drawing operations. If finished, return a final text summary "
            "without calling a tool; otherwise use a nonempty array."
        )
    if len(value) > MAX_BATCH_OPERATIONS:
        raise ValueError(
            f"Batch has {len(value)} operations; maximum is {MAX_BATCH_OPERATIONS}. "
            "Submit a smaller ordered batch; nothing was drawn."
        )
    return value


def normalize_batch(
    operations: Any,
    tools: CanvasTools,
    *,
    corrections: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Accept nested or flat operations; reject mixed/ambiguous objects."""
    operations = decode_batch(operations, corrections=corrections)
    normalized = []
    for index, operation in enumerate(operations, start=1):
        try:
            if isinstance(operation, str):
                operation = decode_json(
                    operation,
                    corrections=corrections,
                    label=f"operations[{index - 1}]",
                )
                if corrections is not None:
                    corrections.append(f"operations[{index - 1}]: decoded JSON object")
            if isinstance(operation, Mapping):
                operation = dict(operation)
            if not isinstance(operation, dict):
                raise ValueError(
                    f"Expected an operation object, received {type(operation).__name__}."
                )
            if "tool" not in operation:
                raise ValueError(
                    "Operation object is missing the tool field "
                    f"(field count: {len(operation)}; arguments present: "
                    f"{'arguments' in operation})."
                )
            name = operation["tool"]
            if not isinstance(name, str) or name not in DRAWING_NAMES:
                raise ValueError("Unknown or disallowed primitive.")
            if "arguments" in operation:
                if set(operation) != {"tool", "arguments"}:
                    raise ValueError("Do not mix nested arguments with flat parameters.")
                arguments = operation["arguments"]
            else:
                arguments = {key: value for key, value in operation.items() if key != "tool"}
                if corrections is not None:
                    corrections.append(f"operations[{index - 1}]: restored arguments object")
            if isinstance(arguments, str):
                arguments = decode_json(
                    arguments,
                    corrections=corrections,
                    label=f"operations[{index - 1}].arguments",
                )
                if corrections is not None:
                    corrections.append(f"operations[{index - 1}].arguments: decoded JSON object")
            if isinstance(arguments, Mapping):
                arguments = dict(arguments)
            normalized.append(
                {
                    "tool": name,
                    "arguments": normalize_arguments(
                        getattr(tools, name),
                        arguments,
                        prefix=f"operations[{index - 1}].arguments.",
                        corrections=corrections,
                    ),
                }
            )
        except ValueError as exc:
            raise ValueError(f"Operation {index}: {exc}") from exc
    return normalized


def annotate_corrections(result: dict[str, Any], corrections: list[str]) -> dict[str, Any]:
    """Record bounded correction descriptions without logging arbitrary input values."""
    if not corrections:
        return result
    return {
        **result,
        "argument_corrections": len(corrections),
        "correction_details": "; ".join(corrections[:12]),
    }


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
                if result.get("stage") == "adapter_validation":
                    return {
                        **result,
                        "message": (
                            f"{result.get('message') or 'Batch failed.'} "
                            "Batch remains available for a corrected retry. Use a direct "
                            "primitive or a shorter corrected batch; never repeat the "
                            "unchanged invalid payload."
                        ),
                    }
                return None
            self._disabled = True
            return {
                **result,
                "status": "error",
                "message": (
                    f"{result.get('message') or result.get('error') or 'Batch failed.'} "
                    "Batch disabled after two consecutive failed batches. "
                    "Do not retry draw_batch; use individual drawing tools."
                ),
            }

    def filter_request(self, request: Any) -> None:
        """Remove batch only after the permanent two-failure breaker opens."""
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
