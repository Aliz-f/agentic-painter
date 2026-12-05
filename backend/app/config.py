"""Load model configuration without hardcoded provider values or import-time secrets."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class ConfigurationError(ValueError):
    """Missing or invalid local configuration."""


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
            raise ConfigurationError(f"Set {name} in the root .env or environment.")
        return value

    return Settings(
        api_key=required("LEHMUS_API_KEY"),
        model_id=required("MODEL_ID"),
        api_base=required("API_BASE"),
    )
