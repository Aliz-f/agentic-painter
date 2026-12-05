import os

import pytest

from app.config import ConfigurationError, load_settings

ENV_VALUES = {
    "LEHMUS_API_KEY": "fixture-only-value",
    "MODEL_ID": "openai/example-model",
    "API_BASE": "https://example.invalid/v1",
}


@pytest.fixture(autouse=True)
def clear_model_environment(monkeypatch):
    for name in ENV_VALUES:
        monkeypatch.delenv(name, raising=False)


def write_env(tmp_path, values):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "".join(f"{name}={value}\n" for name, value in values.items()), encoding="utf-8"
    )
    return env_file


@pytest.mark.parametrize("name", ENV_VALUES)
@pytest.mark.parametrize("missing_value", [None, ""])
def test_missing_or_blank_setting(tmp_path, name, missing_value):
    values = ENV_VALUES.copy()
    if missing_value is None:
        del values[name]
    else:
        values[name] = missing_value
    with pytest.raises(ConfigurationError, match=name):
        load_settings(write_env(tmp_path, values))


def test_env_file_and_redaction(tmp_path):
    settings = load_settings(write_env(tmp_path, ENV_VALUES))
    assert settings.api_key == ENV_VALUES["LEHMUS_API_KEY"]
    assert settings.model_id == ENV_VALUES["MODEL_ID"]
    assert settings.api_base == ENV_VALUES["API_BASE"]
    assert settings.api_key not in repr(settings)
    assert all(name not in os.environ for name in ENV_VALUES)


def test_environment_takes_precedence(monkeypatch, tmp_path):
    overrides = {
        "LEHMUS_API_KEY": "environment-test-value",
        "MODEL_ID": "openai/alternate-model",
        "API_BASE": "https://alternate.invalid/v1",
    }
    for name, value in overrides.items():
        monkeypatch.setenv(name, value)
    settings = load_settings(write_env(tmp_path, ENV_VALUES))
    assert settings.api_key == overrides["LEHMUS_API_KEY"]
    assert settings.model_id == overrides["MODEL_ID"]
    assert settings.api_base == overrides["API_BASE"]


def test_environment_only(monkeypatch, tmp_path):
    for name, value in ENV_VALUES.items():
        monkeypatch.setenv(name, value)
    settings = load_settings(tmp_path / "missing.env")
    assert settings.model_id == ENV_VALUES["MODEL_ID"]
    assert settings.api_base == ENV_VALUES["API_BASE"]


def test_blank_environment_override_fails(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_ID", "  ")
    with pytest.raises(ConfigurationError, match="MODEL_ID"):
        load_settings(write_env(tmp_path, ENV_VALUES))
