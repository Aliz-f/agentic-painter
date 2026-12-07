"""Opt-in live text probe through ADK; never executed by CI."""

import asyncio
import logging
import sys
from importlib.metadata import version

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import ConfigurationError, Settings, load_run_request, load_settings
from app.domain.painting import RunRequest
from app.infrastructure.agents.model import create_model
from app.infrastructure.agents.reliability import ReliableLiteLLMClient, classify_failure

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


async def run_probe(settings: Settings, request: RunRequest | None = None) -> None:
    request = request or load_run_request()
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    agent = build_agent(settings)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + request.model_request_seconds
    attempts = 0

    def report(kind, **payload):
        nonlocal attempts
        if kind == "model_attempt":
            attempts += 1
            print(
                f"Attempt {payload['attempt']}/{payload['max_attempts']} "
                f"(timeout {payload['attempt_timeout_seconds']}s)",
                flush=True,
            )
        elif payload["outcome"] == "error":
            print(
                f"{payload['failure_kind']}; {payload['retry_decision']}; "
                f"elapsed {payload['elapsed_seconds']}s; "
                f"retry delay {payload['retry_delay_seconds']}s",
                flush=True,
            )
        else:
            print(f"Response received in {payload['elapsed_seconds']}s.", flush=True)

    agent.model.llm_client = ReliableLiteLLMClient(
        request,
        lambda: max(0.0, deadline - loop.time()),
        lambda: min(request.max_llm_calls, request.max_model_retries + 1) - attempts,
        report,
    )
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text="What is the capital of France?")],
    )
    final_text = ""
    async with asyncio.timeout_at(deadline):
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
        request = load_run_request()
        asyncio.run(run_probe(settings, request))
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
            f"Probe failed: {classify_failure(exc).hint}",
            file=sys.stderr,
        )
        return 1
    print("PASS: ADK received the expected model text response (Paris).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
