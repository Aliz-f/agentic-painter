"""Opt-in live text probe through ADK; never executed by CI."""

import asyncio
import logging
import sys
from importlib.metadata import version

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import ConfigurationError, Settings, load_settings
from app.infrastructure.agents.model import create_model

APP_NAME = "agentic_painter_probe"
USER_ID = "local_probe"
EXPECTED = "paris"


class ProbeError(RuntimeError):
    """A valid response was not received."""


def build_agent(settings: Settings) -> LlmAgent:
    return LlmAgent(
        name="connectivity_probe",
        model=create_model(settings),
        instruction="Answer the user's question with only the city name.",
    )


async def run_probe(settings: Settings) -> None:
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    runner = Runner(
        agent=build_agent(settings),
        app_name=APP_NAME,
        session_service=session_service,
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text="What is the capital of France?")],
    )
    final_text = ""
    async for event in runner.run_async(
        user_id=USER_ID, session_id=session.id, new_message=message
    ):
        if event.is_final_response() and event.content:
            final_text = "".join(
                part.text or "" for part in (event.content.parts or []) if not part.thought
            )
    if final_text.strip().rstrip(".").casefold() != EXPECTED:
        raise ProbeError("Unexpected or empty response to the text probe.")


def main() -> int:
    # Provider exceptions may contain credentials or request contents.
    # This diagnostic prints only safe, predefined status messages.
    logging.disable(logging.CRITICAL)
    try:
        settings = load_settings()
        print(f"Google ADK {version('google-adk')} | LiteLLM {version('litellm')}")
        asyncio.run(asyncio.wait_for(run_probe(settings), timeout=120))
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except TimeoutError:
        print("Probe timed out. Check university VPN/network connectivity.", file=sys.stderr)
        return 1
    except ProbeError:
        print("Model response did not match the probe expectation.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(
            f"Probe failed ({type(exc).__name__}). Check VPN, key and model access.",
            file=sys.stderr,
        )
        return 1
    print("PASS: ADK received the expected Lehmus text response (Paris).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
