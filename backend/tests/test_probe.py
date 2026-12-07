import asyncio
from types import SimpleNamespace

import pytest

from app import probe


@pytest.mark.parametrize("answer", ["Paris", " Paris. "])
def test_probe_reads_final_response(monkeypatch, answer, settings):
    class FakeRunner:
        def __init__(self, **kwargs):
            pass

        async def run_async(self, **kwargs):
            assert kwargs["new_message"].parts[0].text
            yield SimpleNamespace(
                is_final_response=lambda: True,
                content=SimpleNamespace(parts=[SimpleNamespace(text=answer, thought=False)]),
            )

    monkeypatch.setattr(probe, "Runner", FakeRunner)
    asyncio.run(probe.run_probe(settings))


def test_probe_rejects_empty_response(monkeypatch, settings):
    class FakeRunner:
        def __init__(self, **kwargs):
            pass

        async def run_async(self, **kwargs):
            yield SimpleNamespace(is_final_response=lambda: True, content=None)

    monkeypatch.setattr(probe, "Runner", FakeRunner)
    with pytest.raises(probe.ProbeError):
        asyncio.run(probe.run_probe(settings))


def test_probe_missing_secret(monkeypatch, capsys):
    def missing():
        raise probe.ConfigurationError("Set LEHMUS_API_KEY in the root .env or environment.")

    monkeypatch.setattr(probe, "load_settings", missing)
    assert probe.main() == 2
    assert "LEHMUS_API_KEY" in capsys.readouterr().err


def test_probe_installs_same_transport_policy(monkeypatch, settings):
    from app.domain.painting import RunRequest
    from app.infrastructure.agents.reliability import ReliableLiteLLMClient

    class FakeRunner:
        def __init__(self, *, agent, **kwargs):
            client = agent.model.llm_client
            assert isinstance(client, ReliableLiteLLMClient)
            assert client.request.max_model_retries == 3
            assert client.request.model_attempt_seconds == 300
            assert 0 < client.remaining() <= 1250
            assert client.attempts_left() == 4

        async def run_async(self, **kwargs):
            yield SimpleNamespace(
                is_final_response=lambda: True,
                content=SimpleNamespace(parts=[SimpleNamespace(text="Paris", thought=False)]),
            )

    monkeypatch.setattr(probe, "Runner", FakeRunner)
    asyncio.run(probe.run_probe(settings, RunRequest()))
