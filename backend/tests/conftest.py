import pytest

from app.config import Settings


@pytest.fixture
def settings():
    return Settings(
        api_key="fixture-only",
        model_id="openai/test-model",
        api_base="https://example.invalid/v1",
    )
