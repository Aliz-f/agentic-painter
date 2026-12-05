import asyncio
import base64
from io import BytesIO

import pytest
from google.adk.models.lite_llm import LiteLLMClient
from litellm import ModelResponse
from PIL import Image

from app import vision_probe


def test_challenge_renders_two_distinct_colors():
    png = vision_probe.make_challenge("red", "blue")
    with Image.open(BytesIO(png)) as image:
        assert image.size == (200, 200)
        assert image.getpixel((40, 100)) == (255, 0, 0)
        assert image.getpixel((150, 100)) == (0, 0, 255)


@pytest.mark.parametrize("answer", ["red, blue", " Red, BLUE. ", "blue, red", "", "red"])
def test_real_adk_runner_and_litellm_client_boundary(monkeypatch, settings, answer):
    class FixedRandom:
        def sample(self, population, k):
            return ["red", "blue"]

    monkeypatch.setattr(vision_probe.secrets, "SystemRandom", FixedRandom)
    captured = []

    async def fake_completion(self, model, messages, tools, **kwargs):
        captured.extend(m if isinstance(m, dict) else m.model_dump() for m in messages)
        return ModelResponse(
            choices=[
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": answer},
                    "finish_reason": "stop",
                }
            ]
        )

    monkeypatch.setattr(LiteLLMClient, "acompletion", fake_completion)
    if answer in ("red, blue", " Red, BLUE. "):
        digest = asyncio.run(vision_probe.run_probe(settings))
        assert len(digest) == 64
    else:
        with pytest.raises(vision_probe.VisionProbeError):
            asyncio.run(vision_probe.run_probe(settings))
    blocks = [
        block
        for message in captured
        if isinstance(message.get("content"), list)
        for block in message["content"]
        if block.get("type") == "image_url"
    ]
    assert len(blocks) == 1
    uri = blocks[0]["image_url"]["url"]
    assert uri.startswith("data:image/png;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == vision_probe.make_challenge("red", "blue")
    assert "red, blue" not in vision_probe.QUESTION.casefold()


def test_cli_missing_configuration(monkeypatch, capsys):
    def missing():
        raise vision_probe.ConfigurationError("Set MODEL_ID.")

    monkeypatch.setattr(vision_probe, "load_settings", missing)
    assert vision_probe.main() == 2
    assert "MODEL_ID" in capsys.readouterr().err
