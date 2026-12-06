import pytest

from app import config
from app.config import Settings


@pytest.fixture(autouse=True)
def isolate_local_configuration(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ROOT_ENV", tmp_path / "isolated.env")
    for name in (*config.RUN_ENV, "LEHMUS_API_KEY", "MODEL_ID", "API_BASE", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def settings():
    return Settings(
        api_key="fixture-only",
        model_id="openai/test-model",
        api_base="https://example.invalid/v1",
    )
