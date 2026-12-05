import asyncio
import json

import pytest
from test_critic import submit, task
from test_painter import fake_provider

from app import critic_demo


def test_cli_valid_review(monkeypatch, settings, tmp_path, capsys):
    png = tmp_path / "input.png"
    png.write_bytes(task().png)
    monkeypatch.setattr(critic_demo, "load_settings", lambda: settings)
    fake_provider(monkeypatch, [submit()])
    output = tmp_path / "results"
    assert critic_demo.main(
        ["--image", str(png), "--subject", "A red circle on blue", "--output-dir", str(output)]
    ) == 0
    bundle = next(output.iterdir())
    assert json.loads((bundle / "review.json").read_text())["decision"] == "CONTINUE"
    assert "PASS" in capsys.readouterr().out


def test_cli_invalid_image_does_not_call_model(monkeypatch, tmp_path):
    png = tmp_path / "invalid.png"
    png.write_bytes(b"invalid")
    monkeypatch.setattr(
        critic_demo, "load_settings", lambda: pytest.fail("No model configuration needed")
    )
    assert critic_demo.main(["--image", str(png), "--subject", "Test"]) == 2


@pytest.mark.parametrize("limits", [{"max_llm_calls": 0}, {"timeout_seconds": 601}])
def test_invalid_limits(settings, limits):
    with pytest.raises(ValueError):
        asyncio.run(critic_demo.run_critic(settings, task(), **limits))
