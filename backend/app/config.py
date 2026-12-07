"""Load model configuration without hardcoded provider values or import-time secrets."""

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from dotenv import dotenv_values

from app.domain.painting import RunRequest

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class ConfigurationError(ValueError):
    """Missing or invalid local configuration."""

    def __init__(self, message, *, missing_setting=None):
        super().__init__(message)
        self.missing_setting = missing_setting


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    model_id: str
    api_base: str


def load_settings(env_file: Path | None = None) -> Settings:
    """Read the root .env; exported environment variables take precedence."""
    values = dotenv_values(
        dotenv_path=ROOT_ENV if env_file is None else env_file, interpolate=False
    )

    def required(name: str) -> str:
        value = (os.environ.get(name, values.get(name)) or "").strip()
        if not value:
            raise ConfigurationError(
                f"Set {name} in the root .env or environment.", missing_setting=name
            )
        return value

    return Settings(
        api_key=required("LEHMUS_API_KEY"),
        model_id=required("MODEL_ID"),
        api_base=required("API_BASE"),
    )


# Public execution knobs only. Assignment invariants are not configurable.
RUN_ENV = {
    "MAX_LLM_CALLS": ("max_llm_calls", int),
    "RUN_TIMEOUT_SECONDS": ("timeout_seconds", int),
    "ENABLE_BATCH": ("enable_batch", bool),
    "MAX_PAINTER_CALLS": ("max_painter_calls", int),
    "MAX_REFINEMENT_CALLS": ("max_refinement_calls", int),
    "MAX_CRITIC_CALLS": ("max_critic_calls", int),
    "PAINTER_TURN_SECONDS": ("painter_turn_seconds", int),
    "REFINEMENT_TURN_SECONDS": ("refinement_turn_seconds", int),
    "CRITIC_TURN_SECONDS": ("critic_turn_seconds", int),
    "MODEL_REQUEST_SECONDS": ("model_request_seconds", int),
    "MAX_PAINTER_TOOLS": ("max_painter_tools", int),
    "MAX_PAINTER_PRIMITIVES": ("max_painter_primitives", int),
    "MAX_REFINEMENT_PRIMITIVES": ("max_refinement_primitives", int),
    "MAX_REFINEMENT_CHANGE": ("max_refinement_change", float),
    "MAX_MODEL_RETRIES": ("max_model_retries", int),
    "MODEL_RETRY_BACKOFF_SECONDS": ("model_retry_backoff_seconds", int),
    "MODEL_ATTEMPT_SECONDS": ("model_attempt_seconds", int),
}


def load_run_request(env_file: Path | None = None, **overrides) -> RunRequest:
    """Resolve explicit overrides > exported environment > .env > domain defaults."""
    values = dotenv_values(
        dotenv_path=ROOT_ENV if env_file is None else env_file, interpolate=False
    )
    request = RunRequest()
    for name, (field_name, parser) in RUN_ENV.items():
        if field_name in overrides or (name not in os.environ and name not in values):
            continue
        raw = (os.environ.get(name, values.get(name)) or "").strip()
        try:
            if parser is bool:
                if raw.lower() not in ("true", "false", "1", "0"):
                    raise ValueError("Invalid boolean.")
                value = raw.lower() in ("true", "1")
            else:
                value = parser(raw)
            request = replace(request, **{field_name: value})
        except (ValueError, OverflowError):
            raise ConfigurationError(f"Invalid {name}; check the documented bounds.") from None
    request = replace(request, **overrides)
    # Validate the fully resolved policy, not intermediate environment overrides.
    # Direct RunRequest construction still permits deliberately short test budgets.
    if request.model_request_seconds < request.minimum_retry_seconds:
        raise ConfigurationError("Invalid MODEL_REQUEST_SECONDS; check the documented bounds.")
    for name in (
        "PAINTER_TURN_SECONDS",
        "REFINEMENT_TURN_SECONDS",
        "CRITIC_TURN_SECONDS",
        "RUN_TIMEOUT_SECONDS",
    ):
        field_name, _ = RUN_ENV[name]
        if getattr(request, field_name) < request.model_request_seconds:
            raise ConfigurationError(f"Invalid {name}; check the documented bounds.")
    return request
