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
NORMALIZED_COORDINATE_MAX = 999
NORMALIZED_COORDINATE_SPACE = "normalized_1000"


class CoordinateRangeError(ValueError):
    """A position was outside its explicitly selected coordinate space."""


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
    fields = {"tool", "arguments", "operations", "coordinate_space"}
    for name in DRAWING_NAMES:
        fields.update(inspect.signature(getattr(CanvasTools, name)).parameters)
    fields.discard("self")
    return tuple(sorted(fields, key=lambda field: (-len(field), field)))


_MISSING_FIELD_OPEN_QUOTE = re.compile(
    r"(?P<key>" + "|".join(re.escape(field) for field in _known_json_fields()) + r')"\s*:'
)
_TOOL_FIELD = re.compile(r'\{\s*"tool"\s*:\s*')
_ARGUMENTS_FIELD = re.compile(r'\s*,\s*"arguments"\s*:\s*')
_JSON_WHITESPACE = re.compile(r"[ \t\r\n]*")


def normalize_value(
    value: Any,
    annotation: Any,
    name: str,
    *,
    coordinate: bool = False,
    normalized_positions: bool = False,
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
        if coordinate and normalized_positions:
            if value == NORMALIZED_COORDINATE_MAX + 1:
                value = NORMALIZED_COORDINATE_MAX
                if corrections is not None:
                    corrections.append(f"{name}: normalized edge 1000 -> 999")
            if not 0 <= value <= NORMALIZED_COORDINATE_MAX:
                raise CoordinateRangeError(
                    f"{name} must be in 0..999 in normalized_1000 space; received {value}."
                )
            mapped = (value * (CANVAS_WIDTH - 1) + NORMALIZED_COORDINATE_MAX // 2) // (
                NORMALIZED_COORDINATE_MAX
            )
            if corrections is not None:
                corrections.append(f"{name}: normalized position {value} -> {mapped}")
            return mapped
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
                normalized_positions=normalized_positions,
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
    normalized_positions: bool = False,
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
            normalized_positions=normalized_positions,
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
                raise CoordinateRangeError(
                    f"{prefix}{key} must be in 0..{maximum}; received {value}. "
                    "The canvas is 200x200; scale intended positions into 0..199 "
                    "before calling the tool. If you intended a 0..999 grid, explicitly "
                    "declare coordinate_space=normalized_1000 in the batch JSON envelope."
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
    # Curves and point marks have no unambiguous off-canvas clipping contract.
    for index, point in enumerate(normalized.get("points", [])):
        if len(point) != 2:
            raise ValueError(f"{prefix}points[{index}] must be an [x,y] pair.")
        for axis, maximum in enumerate((CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1)):
            if not 0 <= point[axis] <= maximum:
                raise CoordinateRangeError(
                    f"{prefix}points[{index}][{axis}] must be in 0..{maximum}; "
                    f"received {point[axis]}. Keep all curve control points and point marks "
                    "inside the 200x200 canvas; do not clamp or rescale the entire path."
                )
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


def _restore_field_quotes(value: str) -> tuple[str, int]:
    """Recognize known keys only outside strings and at object-field boundaries."""
    pieces = []
    stack = []
    previous = ""
    index = 0
    count = 0
    while index < len(value):
        char = value[index]
        if char in " \t\r\n":
            pieces.append(char)
            index += 1
            continue
        if stack and stack[-1] == "{" and previous in ("{", ","):
            match = _MISSING_FIELD_OPEN_QUOTE.match(value, index)
            if match:
                pieces.append('"' + match.group())
                index = match.end()
                previous = ":"
                count += 1
                continue
        if char == '"':
            start = index
            index += 1
            while index < len(value):
                if value[index] == "\\":
                    index += 2
                elif value[index] == '"':
                    index += 1
                    break
                else:
                    index += 1
            pieces.append(value[start:index])
            previous = '"'
            continue
        if char in "{[":
            stack.append(char)
        elif char in "}]" and stack and stack[-1] == ("{" if char == "}" else "["):
            stack.pop()
        pieces.append(char)
        previous = char
        index += 1
    return "".join(pieces), count


def _restore_operation_braces(value: str, decoder: json.JSONDecoder) -> tuple[str, int]:
    """Walk outer array items; repair only complete canonical tool/arguments pairs."""
    index = _JSON_WHITESPACE.match(value).end()
    if value[index : index + 1] != "[":
        return value, 0
    index += 1
    insertions = []
    items = 0
    while True:
        index = _JSON_WHITESPACE.match(value, index).end()
        items += 1
        if items > MAX_BATCH_OPERATIONS:
            return value, 0
        try:
            item, end = decoder.raw_decode(value, index)
        except json.JSONDecodeError:
            tool_field = _TOOL_FIELD.match(value, index)
            if not tool_field:
                return value, 0
            name, after_name = decoder.raw_decode(value, tool_field.end())
            args_field = _ARGUMENTS_FIELD.match(value, after_name)
            if not isinstance(name, str) or name not in DRAWING_NAMES or not args_field:
                return value, 0
            args, end = decoder.raw_decode(value, args_field.end())
            if not isinstance(args, dict):
                return value, 0
            boundary = _JSON_WHITESPACE.match(value, end).end()
            if value[boundary : boundary + 1] not in (",", "]"):
                return value, 0
            insertions.append(end)
        else:
            if not isinstance(item, dict):
                return value, 0
        index = _JSON_WHITESPACE.match(value, end).end()
        separator = value[index : index + 1]
        if separator == "]":
            if value[index + 1 :].strip():
                return value, 0
            break
        if separator != ",":
            return value, 0
        index += 1
    for position in reversed(insertions):
        value = value[:position] + "}" + value[position:]
    return value, len(insertions)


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
    decoder = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    try:
        return decoder.decode(value)
    except json.JSONDecodeError as exc:
        repaired, quotes = _restore_field_quotes(value)
        notes = []
        if quotes:
            notes.append(f"{label}: restored {quotes} missing opening field quote(s)")
        # A successful earlier stage must never be altered by a later repair.
        try:
            result = decoder.decode(repaired)
        except json.JSONDecodeError:
            try:
                repaired, braces = _restore_operation_braces(repaired, decoder)
                if not braces:
                    raise ValueError("No complete operation boundary to repair.")
                notes.append(f"{label}: restored {braces} missing operation closing brace(s)")
                result = decoder.decode(repaired)
            except (ValueError, RecursionError, UnicodeError):
                raise ValueError(
                    f"Invalid batch JSON at line {exc.lineno}, column {exc.colno}; "
                    "use a short JSON array of operation objects or an individual drawing tool."
                ) from exc
        except (ValueError, RecursionError, UnicodeError) as repair_exc:
            raise ValueError(
                "Invalid batch JSON; use a JSON array of operation objects."
            ) from repair_exc
        if corrections is not None:
            corrections.extend(notes)
        return result
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise ValueError("Invalid batch JSON; use a JSON array of operation objects.") from exc


def decode_batch(value: Any, *, corrections: list[str] | None = None) -> tuple[list, bool]:
    """Decode operations and an explicitly declared normalized position space."""
    normalized_positions = False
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
        if set(value) == {"coordinate_space", "operations"}:
            if value["coordinate_space"] != NORMALIZED_COORDINATE_SPACE:
                raise ValueError("Unknown coordinate_space; use normalized_1000 or a pixel array.")
            normalized_positions = True
            value = value["operations"]
            if not isinstance(value, list):
                raise ValueError("Normalized batch operations must be an array.")
            if corrections is not None:
                corrections.append("operations: explicit normalized_1000 position space")
        elif set(value) == {"operations"} and isinstance(value["operations"], list):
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
    return value, normalized_positions


def normalize_batch(
    operations: Any,
    tools: CanvasTools,
    *,
    corrections: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Accept nested or flat operations; reject mixed/ambiguous objects."""
    operations, normalized_positions = decode_batch(operations, corrections=corrections)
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
                        normalized_positions=normalized_positions,
                        corrections=corrections,
                    ),
                }
            )
        except CoordinateRangeError as exc:
            raise CoordinateRangeError(f"Operation {index}: {exc}") from exc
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
    """Run-local circuit breaker: two counted batch failures without success disable batch."""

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
        """Count failures except typed coordinate-range errors; success resets the count."""
        with self._lock:
            if self._disabled:
                return None
            if result.get("status") == "ok":
                self._failures = 0
                return None
            if result.get("error_code") == "coordinate_range":
                return {
                    **result,
                    "message": (
                        f"{result.get('message') or 'Invalid position.'} "
                        "Batch remains available for a corrected retry. "
                        "Coordinate errors do not advance the batch transport breaker."
                    ),
                }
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
