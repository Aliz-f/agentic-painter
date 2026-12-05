"""Create the shared ADK model without issuing a network request."""

from google.adk.models.lite_llm import LiteLlm

from app.config import Settings


def create_model(settings: Settings) -> LiteLlm:
    return LiteLlm(
        model=settings.model_id,
        api_base=settings.api_base,
        api_key=settings.api_key,
    )
