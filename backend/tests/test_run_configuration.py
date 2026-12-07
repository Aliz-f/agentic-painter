import re
from pathlib import Path

import pytest
from dotenv import dotenv_values

from app.config import RUN_ENV, ConfigurationError, load_run_request


@pytest.fixture(autouse=True)
def clear_execution_environment(monkeypatch):
    for name in RUN_ENV:
        monkeypatch.delenv(name, raising=False)


def test_coordinated_defaults(tmp_path):
    request = load_run_request(tmp_path / "missing.env")
    assert request.model_request_seconds == 510
    assert request.model_attempt_seconds == 120
    assert request.painter_turn_seconds == 600
    assert request.refinement_turn_seconds == 540
    assert request.critic_turn_seconds == 540
    assert request.timeout_seconds == 1800
    assert request.max_model_retries == 3
    assert request.max_refinement_change == 0.25


def test_override_precedence_and_other_limits(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text(
        "MODEL_REQUEST_SECONDS=240\nMODEL_ATTEMPT_SECONDS=30\nENABLE_BATCH=false\nMAX_PAINTER_CALLS=9\n"
    )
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
        ("MAX_MODEL_RETRIES", "4"),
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


def test_web_invalid_execution_config_is_read_only(tmp_path, monkeypatch, settings):
    from fastapi.testclient import TestClient

    from app.presentation.api.main import create_app

    monkeypatch.setenv("MODEL_REQUEST_SECONDS", "PRIVATE_VALUE")
    with TestClient(
        create_app(settings=settings, output_root=tmp_path / "runs"), base_url="http://localhost"
    ) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok" and not health["model_configured"]
        assert "MODEL_REQUEST_SECONDS" in health["configuration_error"]
        assert "PRIVATE_VALUE" not in str(health)
        reply = client.post("/api/v1/runs", json={"subject": "Circle"})
        assert reply.status_code == 503
        assert "MODEL_REQUEST_SECONDS" in reply.json()["detail"]
        assert client.get("/api/v1/runs").json()["items"] == []


def test_committed_example_is_complete_and_valid(tmp_path):
    example = Path(__file__).resolve().parents[2] / ".env.example"
    values = dotenv_values(example, interpolate=False)
    assert set(values) == set(RUN_ENV) | {"LEHMUS_API_KEY", "MODEL_ID", "API_BASE"}
    assert values["LEHMUS_API_KEY"] == ""
    request = load_run_request(example)
    fallback = load_run_request(tmp_path / "missing.env")
    assert request.max_painter_calls == 40
    assert request.max_refinement_calls == 40
    assert request.max_critic_calls == 10
    for field_name, _ in RUN_ENV.values():
        if field_name not in {"max_painter_calls", "max_refinement_calls", "max_critic_calls"}:
            assert getattr(request, field_name) == getattr(fallback, field_name)
    assert request.minimum_retry_seconds == 495
    assert request.model_request_seconds >= request.minimum_retry_seconds
    assert request.timeout_seconds >= request.model_request_seconds


@pytest.mark.parametrize(
    "name,value",
    [
        ("MAX_PAINTER_CALLS", "200"),
        ("MAX_REFINEMENT_CALLS", "100"),
        ("MAX_CRITIC_CALLS", "200"),
        ("MODEL_REQUEST_SECONDS", "494"),
        ("PAINTER_TURN_SECONDS", "509"),
        ("REFINEMENT_TURN_SECONDS", "509"),
        ("CRITIC_TURN_SECONDS", "509"),
        ("RUN_TIMEOUT_SECONDS", "509"),
    ],
)
def test_incompatible_example_overrides_are_rejected(monkeypatch, name, value):
    example = Path(__file__).resolve().parents[2] / ".env.example"
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigurationError, match=name):
        load_run_request(example)


def test_compose_execution_fallbacks_match_native_defaults(tmp_path):
    root = Path(__file__).resolve().parents[2]
    compose = (root / "compose.yaml").read_text()
    fallback_lines = []
    for name in RUN_ENV:
        matches = re.findall(rf'^\s*{name}: "\$\{{{name}-([^}}]+)\}}"$', compose, re.M)
        assert len(matches) == 1, name
        fallback_lines.append(f"{name}={matches[0]}")
    path = tmp_path / "compose-fallbacks.env"
    path.write_text("\n".join(fallback_lines) + "\n")
    assert load_run_request(path) == load_run_request(tmp_path / "missing.env")
