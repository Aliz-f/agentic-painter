from importlib.metadata import version

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from app.config import MODEL_ID, Settings
from app.infrastructure.agents.model import create_model
from app.probe import build_agent


def test_course_versions():
    assert version("google-adk") == "2.14.1"
    assert version("litellm") == "1.109.1"


def test_model_adapter_constructs_without_network():
    model = create_model(Settings(api_key="fixture-only"))
    assert isinstance(model, LiteLlm)
    assert model.model == MODEL_ID


def test_probe_agent_constructs_without_network():
    agent = build_agent(Settings(api_key="fixture-only"))
    assert isinstance(agent, LlmAgent)
    assert agent.name == "connectivity_probe"
    assert agent.model.model == MODEL_ID
