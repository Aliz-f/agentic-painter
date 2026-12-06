import pytest

from app.config import RUN_ENV, ConfigurationError, load_run_request


@pytest.fixture(autouse=True)
def clear_execution_environment(monkeypatch):
    for name in RUN_ENV:
        monkeypatch.delenv(name, raising=False)


def test_coordinated_defaults(tmp_path):
    request = load_run_request(tmp_path / "missing.env")
    assert request.model_request_seconds == 300
    assert request.painter_turn_seconds == 600
    assert request.refinement_turn_seconds == 480
    assert request.critic_turn_seconds == 360
    assert request.timeout_seconds == 7200
    assert request.max_model_retries == 2


def test_override_precedence_and_other_limits(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("MODEL_REQUEST_SECONDS=240\nENABLE_BATCH=false\nMAX_PAINTER_CALLS=9\n")
    monkeypatch.setenv("MODEL_REQUEST_SECONDS", "250")
    request = load_run_request(path, model_request_seconds=275)
    assert request.model_request_seconds == 275
    assert not request.enable_batch
    assert request.max_painter_calls == 9
    assert load_run_request(path).model_request_seconds == 250


@pytest.mark.parametrize(
    "name,value",
    [
        ("MODEL_REQUEST_SECONDS", "0"),
        ("MAX_MODEL_RETRIES", "3"),
        ("ENABLE_BATCH", "maybe"),
        ("MAX_REFINEMENT_CHANGE", "nan"),
        ("RUN_TIMEOUT_SECONDS", "PRIVATE_VALUE"),
        ("MAX_PAINTER_TOOLS", ""),
    ],
)
def test_invalid_values_name_setting_without_echoing_input(tmp_path, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigurationError, match=name) as error:
        load_run_request(tmp_path / "missing.env")
    assert "PRIVATE_VALUE" not in str(error.value)
