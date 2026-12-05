"""Opt-in live vision diagnostic through ADK; no credentials or calls in CI."""

import asyncio
import logging
import secrets
import sys
from importlib.metadata import version

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import ConfigurationError, Settings, load_settings
from app.infrastructure.agents.model import create_model
from app.infrastructure.agents.vision import make_canvas_callback, snapshot_sha256
from app.infrastructure.canvas import Canvas

APP_NAME = "agentic_painter_vision_probe"
USER_ID = "local_vision_probe"
COLORS = {
    "red": "#FF0000",
    "green": "#00C000",
    "blue": "#0000FF",
    "yellow": "#FFFF00",
}
QUESTION = (
    "Inspect the attached image. What are the colors of the left and right rectangles, "
    "in that order? Choose from red, green, blue, yellow. Reply with exactly "
    "two color names separated by a comma, no explanation."
)


class VisionProbeError(RuntimeError):
    """The returned visual answer was missing or incorrect."""


def make_challenge(left: str, right: str) -> bytes:
    """Render a generic color diagnostic, not artwork or a painting instruction."""
    canvas = Canvas()
    canvas.draw_rectangle(10, 40, 89, 159, COLORS[left])
    canvas.draw_rectangle(110, 40, 189, 159, COLORS[right])
    return canvas.png_bytes()


def build_agent(settings: Settings, png: bytes) -> LlmAgent:
    return LlmAgent(
        name="vision_probe",
        model=create_model(settings),
        instruction="Answer the user's visual question using the attached image.",
        before_model_callback=make_canvas_callback(lambda: png),
    )


async def run_probe(settings: Settings) -> str:
    # Random ordered pair is never included in the prompt or model instructions.
    left, right = secrets.SystemRandom().sample(list(COLORS), 2)
    png = make_challenge(left, right)
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    runner = Runner(
        agent=build_agent(settings, png),
        app_name=APP_NAME,
        session_service=session_service,
    )
    message = types.Content(role="user", parts=[types.Part(text=QUESTION)])
    final_text = ""
    async for event in runner.run_async(
        user_id=USER_ID, session_id=session.id, new_message=message
    ):
        if event.is_final_response() and event.content:
            final_text = "".join(
                part.text or "" for part in (event.content.parts or []) if not part.thought
            )
    answer = [value.strip() for value in final_text.strip().rstrip(".").casefold().split(",")]
    if answer != [left, right]:
        raise VisionProbeError("Visual answer did not match the generated image.")
    return snapshot_sha256(png)


def main() -> int:
    logging.disable(logging.CRITICAL)
    try:
        settings = load_settings()
        print(f"Google ADK {version('google-adk')} | LiteLLM {version('litellm')}")
        digest = asyncio.run(asyncio.wait_for(run_probe(settings), timeout=120))
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except TimeoutError:
        print("Vision probe timed out. Check university VPN/network connectivity.", file=sys.stderr)
        return 1
    except VisionProbeError:
        print("Vision probe failed: visual answer did not match the image.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(
            f"Vision probe failed ({type(exc).__name__}). Check VPN, key and model access.",
            file=sys.stderr,
        )
        return 1
    print("PASS: ADK received the expected visual answer for the randomized PNG.")
    print(f"Image SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
