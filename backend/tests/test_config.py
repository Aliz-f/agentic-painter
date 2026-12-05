import pytest

from app.config import API_BASE, MODEL_ID, ConfigurationError, load_settings


def test_missing_key(monkeypatch, tmp_path):
    monkeypatch.delenv("LEHMUS_API_KEY", raising=False)
    with pytest.raises(ConfigurationError, match="LEHMUS_API_KEY"):
        load_settings(tmp_path / "missing.env")


def test_env_file_and_redaction(monkeypatch, tmp_path):
    monkeypatch.delenv("LEHMUS_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("LEHMUS_API_KEY=fixture-only-value\n", encoding="utf-8")
    settings = load_settings(env_file)
    assert settings.api_key == "fixture-only-value"
    assert settings.model_id == MODEL_ID
    assert settings.api_base == API_BASE
    assert settings.api_key not in repr(settings)


def test_environment_takes_precedence(monkeypatch, tmp_path):
    monkeypatch.setenv("LEHMUS_API_KEY", "environment-test-value")
    env_file = tmp_path / ".env"
    env_file.write_text("LEHMUS_API_KEY=file-test-value\n", encoding="utf-8")
    assert load_settings(env_file).api_key == "environment-test-value"
