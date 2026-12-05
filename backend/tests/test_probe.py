import asyncio
from types import SimpleNamespace

import pytest

from app import probe
from app.config import Settings


@pytest.mark.parametrize("answer", ["Paris", " Paris. "])
def test_probe_reads_final_response(monkeypatch, answer):
    class FakeRunner:
        def __init__(self, **kwargs):
            pass

        async def run_async(self, **kwargs):
            assert kwargs["new_message"].parts[0].text
            yield SimpleNamespace(
                is_final_response=lambda: True,
                content=SimpleNamespace(
                    parts=[SimpleNamespace(text=answer, thought=False)]
                ),
            )

    monkeypatch.setattr(probe, "Runner", FakeRunner)
    asyncio.run(probe.run_probe(Settings(api_key="fixture-only")))


def test_probe_rejects_empty_response(monkeypatch):
    class FakeRunner:
        def __init__(self, **kwargs):
            pass

        async def run_async(self, **kwargs):
            yield SimpleNamespace(is_final_response=lambda: True, content=None)

    monkeypatch.setattr(probe, "Runner", FakeRunner)
    with pytest.raises(probe.ProbeError):
        asyncio.run(probe.run_probe(Settings(api_key="fixture-only")))


def test_probe_missing_secret(monkeypatch, capsys):
    def missing():
        raise probe.ConfigurationError("Set LEHMUS_API_KEY in the root .env or environment.")

    monkeypatch.setattr(probe, "load_settings", missing)
    assert probe.main() == 2
    assert "LEHMUS_API_KEY" in capsys.readouterr().err
