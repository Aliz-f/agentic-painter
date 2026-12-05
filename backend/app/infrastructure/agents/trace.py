"""JSON-visible diagnostic data with configured-secret redaction."""

import math
from typing import Any


def safe_trace(value: Any, secret: str) -> Any:
    """Keep JSON-visible data only; redact the configured secret, including keys."""
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {safe_trace(str(k), secret): safe_trace(v, secret) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_trace(v, secret) for v in value]
    if type(value) is float and not math.isfinite(value):
        return "[omitted nonfinite number]"
    if value is None or type(value) in (bool, int, float):
        return value
    return "[omitted non-JSON value]"

