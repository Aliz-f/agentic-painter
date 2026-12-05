from importlib.metadata import version
from unittest.mock import patch

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from app.infrastructure.agents.model import create_model
from app.probe import build_agent


def test_course_versions():
    assert version("google-adk") == "2.14.1"
    assert version("litellm") == "1.109.1"


def test_model_adapter_constructs_without_network(settings):
    model = create_model(settings)
    assert isinstance(model, LiteLlm)
    assert model.model == settings.model_id


def test_model_factory_passes_all_configured_values(settings):
    with patch("app.infrastructure.agents.model.LiteLlm") as constructor:
        create_model(settings)
        constructor.assert_called_once_with(
            model=settings.model_id,
            api_base=settings.api_base,
            api_key=settings.api_key,
        )


def test_probe_agent_constructs_without_network(settings):
    agent = build_agent(settings)
    assert isinstance(agent, LlmAgent)
    assert agent.name == "connectivity_probe"
    assert agent.model.model == settings.model_id
