"""Configuration for the required course model; no secrets at import time."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
MODEL_ID = "openai/jwwqblcgkizlhxjjbkcp"
API_BASE = "https://api.lehmus-ai.oulu.fi/v1"


class ConfigurationError(ValueError):
    """Missing or invalid local configuration."""


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    model_id: str = field(default=MODEL_ID, init=False)
    api_base: str = field(default=API_BASE, init=False)


def load_settings(env_file: Path | None = None) -> Settings:
    """Load a root .env, letting explicitly exported variables take precedence."""
    load_dotenv(dotenv_path=ROOT_ENV if env_file is None else env_file, override=False)
    key = os.getenv("LEHMUS_API_KEY", "").strip()
    if not key:
        raise ConfigurationError("Set LEHMUS_API_KEY in the root .env or environment.")
    return Settings(api_key=key)
