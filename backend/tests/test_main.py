import pytest

from app import main
from app.infrastructure.agents.evidence import EvidenceError


def test_invalid_request_reports_actionable_error_without_artifact_advice(capsys):
    assert main.main(["--subject", ""]) == 2
    error = capsys.readouterr().err
    assert "Invalid painting request: Subject must be nonblank text." in error
    assert "inspect local artifacts" not in error


@pytest.mark.parametrize("error_type", [ValueError, EvidenceError])
def test_runtime_value_error_is_sanitized(monkeypatch, settings, capsys, error_type):
    monkeypatch.setattr(main, "load_settings", lambda: settings)

    async def fail(*args):
        raise error_type("PRIVATE_PROVIDER_DETAIL")

    monkeypatch.setattr(main, "paint", fail)
    assert main.main([]) == 1
    error = capsys.readouterr().err
    assert "PRIVATE_PROVIDER_DETAIL" not in error
    assert "Invalid painting request" not in error
    assert "inspect local artifacts" in error


def test_missing_configuration_still_reports_actionable_error(monkeypatch, capsys):
    def missing():
        raise main.ConfigurationError("Set LEHMUS_API_KEY in the root .env or environment.")

    monkeypatch.setattr(main, "load_settings", missing)
    assert main.main([]) == 2
    assert "Set LEHMUS_API_KEY" in capsys.readouterr().err
