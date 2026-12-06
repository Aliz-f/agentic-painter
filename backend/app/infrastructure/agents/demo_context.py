"""Conservative request-only context reduction and time-aware demo guidance."""

import json
from collections import Counter

from google.genai import types

HISTORY_CHAR_LIMIT = 12_000
RETAIN_EXCHANGES = 3


def history_text_chars(contents: list[types.Content]) -> int:
    """Approximate serialized history size; excludes schemas and binary image bytes."""
    return sum(
        len(part.text or "")
        + (len(json.dumps(part.function_call.args or {}, default=str)) if part.function_call else 0)
        + (
            len(json.dumps(part.function_response.response or {}, default=str))
            if part.function_response
            else 0
        )
        for content in contents
        for part in content.parts or []
    )


def _tool_keys(content, field):
    parts = content.parts or []
    if not parts:
        return None
    keys = []
    for part in parts:
        value = getattr(part, field)
        # Drop only pure tool exchanges, never user text, model commentary, or images.
        if (
            value is None
            or not value.id
            or not value.name
            or part.thought
            or set(part.model_dump(exclude_none=True)) - {field, "thought_signature", "thought"}
        ):
            return None
        keys.append((value.id, value.name))
    return Counter(keys)


def compact_history(
    contents: list[types.Content],
    *,
    char_limit: int = HISTORY_CHAR_LIMIT,
    retain_exchanges: int = RETAIN_EXCHANGES,
) -> tuple[list[types.Content], int]:
    """Remove old, fully matched adjacent tool-call/result pairs only.

    The native session and full journal remain unchanged. Preserve all non-tool
    content, all unmatched/mixed exchanges, and the configured number of latest eligible exchanges.
    This is deliberately a soft limit, not a provider context/token guarantee.
    """
    size = history_text_chars(contents)
    if size <= char_limit:
        return contents, 0
    pairs = []
    index = 0
    while index + 1 < len(contents):
        first, second = contents[index : index + 2]
        if first.role == "model" and second.role in ("user", "tool"):
            calls = _tool_keys(first, "function_call")
            results = _tool_keys(second, "function_response")
            if calls and calls == results:
                pairs.append(index)
                index += 2
                continue
        index += 1
    omitted = set()
    for index in pairs[:-retain_exchanges] if retain_exchanges else pairs:
        if size <= char_limit:
            break
        omitted.update((index, index + 1))
        size -= history_text_chars(contents[index : index + 2])
    return [content for i, content in enumerate(contents) if i not in omitted], len(omitted) // 2


def time_guidance(
    *,
    seconds_remaining: int,
    model_calls_after_this: int,
    tool_calls_remaining: int,
    recent_response_ms: list[float],
    has_artwork: bool,
) -> dict:
    """Reserve time for the response in flight and one more final model response."""
    recent = recent_response_ms[-3:]
    estimate = round(max(recent) / 1000, 2) if recent else None
    reserve = round(2 * estimate + 5, 2) if estimate is not None else None
    finish_now = has_artwork and (
        model_calls_after_this == 0
        or tool_calls_remaining == 0
        or (reserve is not None and seconds_remaining <= reserve)
    )
    return {
        "recent_response_seconds": estimate,
        "estimated_seconds_needed_for_draw_and_finish": reserve,
        "finish_now": finish_now,
    }


def drop_failed_batch_exchanges(
    contents: list[types.Content],
) -> tuple[list[types.Content], int]:
    """Omit only matched pure failed batch pairs from transient model context."""
    kept = []
    removed = 0
    index = 0
    while index < len(contents):
        first = contents[index]
        if index + 1 < len(contents) and first.role == "model":
            second = contents[index + 1]
            calls = _tool_keys(first, "function_call")
            results = _tool_keys(second, "function_response")
            if (
                second.role in ("user", "tool")
                and calls
                and calls == results
                and all(name == "draw_batch" for _, name in calls)
                and all(
                    (part.function_response.response or {}).get("status") == "error"
                    or "error" in (part.function_response.response or {})
                    for part in second.parts
                )
            ):
                removed += 1
                index += 2
                continue
        kept.append(first)
        index += 1
    return kept, removed


def drop_failed_coordinate_exchanges(
    contents: list[types.Content],
) -> tuple[list[types.Content], int]:
    """Omit pure matched rejected coordinate calls; retain success and mixed text."""
    kept = []
    removed = 0
    index = 0
    while index < len(contents):
        first = contents[index]
        if index + 1 < len(contents) and first.role == "model":
            second = contents[index + 1]
            calls = _tool_keys(first, "function_call")
            results = _tool_keys(second, "function_response")
            if second.role in ("user", "tool") and calls and calls == results:
                payloads = [part.function_response.response or {} for part in second.parts]
                if all(
                    payload.get("status") == "error"
                    and (
                        payload.get("error_code") == "coordinate_range"
                        or payload.get("guard_reason") == "response_recovery"
                    )
                    for payload in payloads
                ) and any(payload.get("error_code") == "coordinate_range" for payload in payloads):
                    removed += 1
                    index += 2
                    continue
        kept.append(first)
        index += 1
    return kept, removed
