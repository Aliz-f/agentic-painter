"""Native ADK visual Critic and validated review/termination contract."""

import json
import math
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool, ToolContext
from google.adk.tools.exit_loop_tool import exit_loop
from google.genai import types

from app.config import Settings
from app.infrastructure.agents.model import create_model
from app.infrastructure.agents.vision import inject_canvas, png_part, snapshot_sha256

CRITIC_NAME = "critic"
REVIEW_KEY = "critic_review"
CONTEXT_LABEL = "[Agentic Painter: critic round context]"
PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "critic.txt"
MAX_STRENGTHS = 8
MAX_IMPROVEMENTS = 5
REQUIRED_REVIEW_FIELDS = (
    "round_number",
    "strengths",
    "issues",
    "suggestions",
    "decision",
    "rationale",
)


class CriticError(RuntimeError):
    """No valid visual assessment was completed."""


class ReviewValidationError(ValueError):
    """Invalid or inconsistent structured assessment."""


@dataclass(frozen=True)
class CriticInput:
    """Immutable snapshot and task context for exactly one review."""

    subject: str
    png: bytes
    round_number: int = 1
    style: str = ""
    painter_summary: str = ""
    prior_feedback: str = ""
    previous_png: bytes | None = None

    def __post_init__(self):
        if type(self.round_number) is not int or not 1 <= self.round_number <= 30:
            raise ValueError("round_number must be an integer in 1..30.")
        for name, limit in (
            ("subject", 2000),
            ("style", 1000),
            ("painter_summary", 4000),
            ("prior_feedback", 4000),
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError(f"{name} must be a string of at most {limit} characters.")
        if not self.subject.strip():
            raise ValueError("subject must not be blank.")
        png_part(self.png)
        if self.previous_png is not None:
            if self.round_number == 1:
                raise ValueError("Round one has no previous reviewed image.")
            png_part(self.previous_png)

    @property
    def image_sha256(self) -> str:
        return snapshot_sha256(self.png)

    def context(self) -> dict:
        return {
            "subject": self.subject,
            "style": self.style,
            "round_number": self.round_number,
            "canvas": {"width": 200, "height": 200, "coordinate_min": 0, "coordinate_max": 199},
            "painter_summary": self.painter_summary,
            "prior_feedback": self.prior_feedback,
            "previous_image_available": self.previous_png is not None,
        }


@dataclass(frozen=True)
class CriticReview:
    round_number: int
    strengths: tuple[str, ...]
    issues: tuple[str, ...]
    suggestions: tuple[str, ...]
    decision: Literal["CONTINUE", "STOP"]
    rationale: str
    score: float | None = None

    def as_json(self) -> dict:
        result = asdict(self)
        for key in ("strengths", "issues", "suggestions"):
            result[key] = list(result[key])
        return result


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReviewValidationError("Duplicate review field.")
        result[key] = value
    return result


def _text(value, label, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ReviewValidationError(f"{label} must be nonblank text of at most {limit} characters.")
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise ReviewValidationError(f"{label} must be valid Unicode.") from exc
    return value.strip()


def parse_review(review_json: str, expected_round: int) -> CriticReview:
    """Validate a single JSON object; never infer or repair a stop decision."""
    if not isinstance(review_json, str) or len(review_json) > 16000:
        raise ReviewValidationError("review_json must be bounded JSON object text.")
    try:
        review_json.encode("utf-8")
        fenced = re.fullmatch(r"\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n```\s*", review_json, re.DOTALL)
        if fenced:
            review_json = fenced.group(1)
        data = json.loads(review_json, object_pairs_hook=_unique_object)
    except ReviewValidationError:
        raise
    except json.JSONDecodeError as exc:
        raise ReviewValidationError(
            f"Invalid review JSON at line {exc.lineno}, column {exc.colno}. "
            "Use the declared top-level review fields, not nested JSON text."
        ) from exc
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise ReviewValidationError("Invalid review JSON object.") from exc
    return validate_review(data, expected_round)


def validate_review(data: object, expected_round: int) -> CriticReview:
    """Validate decoded or persisted fields without applying a transport length twice."""
    required = set(REQUIRED_REVIEW_FIELDS)
    if not isinstance(data, dict):
        raise ReviewValidationError("Review must be an object with separate top-level fields.")
    missing = required - data.keys()
    unexpected = data.keys() - (required | {"score"})
    if missing:
        raise ReviewValidationError(
            f"Missing required review fields: {', '.join(sorted(missing))}."
        )
    if unexpected:
        raise ReviewValidationError("Unexpected review fields; use only the declared fields.")
    number = data["round_number"]
    if type(number) is not int or number != expected_round or not 1 <= number <= 30:
        raise ReviewValidationError("round_number must match the current round.")
    decision = data["decision"]
    if not isinstance(decision, str) or decision not in ("CONTINUE", "STOP"):
        raise ReviewValidationError("decision must be CONTINUE or STOP.")
    lists = {}
    for key in ("strengths", "issues", "suggestions"):
        values = data[key]
        limit = MAX_STRENGTHS if key == "strengths" else MAX_IMPROVEMENTS
        if not isinstance(values, list) or len(values) > limit:
            raise ReviewValidationError(f"{key} must be a list of at most {limit} strings.")
        entries = tuple(_text(value, key, 500) for value in values)
        if len({" ".join(entry.split()).casefold() for entry in entries}) != len(entries):
            raise ReviewValidationError(f"{key} must not contain duplicate entries.")
        lists[key] = entries
    if decision == "CONTINUE" and (not lists["issues"] or not lists["suggestions"]):
        raise ReviewValidationError("CONTINUE requires concrete issues and suggestions.")
    score = data.get("score")
    if score is not None and (
        type(score) not in (int, float) or not 0 <= score <= 10 or not math.isfinite(score)
    ):
        raise ReviewValidationError("score must be null or a finite number in 0..10.")
    return CriticReview(
        round_number=number,
        decision=decision,
        rationale=_text(data["rationale"], "rationale", 1500),
        score=score,
        **lists,
    )


class ReviewFunctionTool(FunctionTool):
    """Validate raw arguments before native ADK can coerce any field types."""

    def __init__(self, func, input_supplier, report_error):
        super().__init__(func)
        self.input_supplier = input_supplier
        self.report_error = report_error

    async def run_async(self, *, args, tool_context):
        current = self.input_supplier()
        if current is None:
            return self.report_error("Missing immutable review input.")
        try:
            if isinstance(args, dict) and set(args) == {"review_json"}:
                legacy = args["review_json"]
                if isinstance(legacy, dict):
                    review = validate_review(legacy, current.round_number)
                else:
                    review = parse_review(legacy, current.round_number)
            else:
                review = validate_review(args, current.round_number)
        except ReviewValidationError as exc:
            return self.report_error(str(exc))
        return await super().run_async(args=review.as_json(), tool_context=tool_context)


def build_critic(settings: Settings, input_supplier: Callable[[], CriticInput]) -> LlmAgent:
    """Bind the same course model to an immutable, run-local round supplier.

    ADK invokes callbacks and the tool. No Python loop chooses agent turns.
    The supplier is read once per Critic turn, not once per model request.
    """
    current: CriticInput | None = None
    accepted = False
    last_error = None

    def report_error(message):
        nonlocal last_error
        last_error = message
        return {"status": "error", "message": message}

    def before_agent_callback(callback_context):
        nonlocal current, accepted, last_error
        current = input_supplier()
        if not isinstance(current, CriticInput):
            raise CriticError("Missing immutable review input.")
        accepted = False
        last_error = None
        callback_context.state[REVIEW_KEY] = None
        return None

    def before_model_callback(callback_context, llm_request):
        if current is None:
            raise CriticError("Critic turn was not initialized.")
        # The current input is complete. Old drawing calls and malformed review
        # arguments can bias the evaluator or invite another invalid submission.
        # Replace only the transient request; ADK's session and journals stay intact.
        llm_request.contents = []
        context = current.context()
        context["submission_contract"] = {
            "required_fields": list(REQUIRED_REVIEW_FIELDS),
            "optional_fields": ["score"],
            "round_number": current.round_number,
            "array_fields": ["strengths", "issues", "suggestions"],
            "rule": (
                "Supply all required fields even for STOP. "
                "Use empty arrays where appropriate; CONTINUE needs issues and suggestions. "
                "Use only these fields, not a nested review object."
            ),
        }
        if last_error:
            context["last_review_error"] = last_error
            context["retry_instruction"] = (
                "Reassess the same image and correct the error using the declared top-level fields. "
                "Include every required field listed in submission_contract, even for STOP. "
                "Keep the text short; never omit a required array. "
                "Do not encode the assessment as JSON inside a string."
            )
        llm_request.contents.append(
            types.Content(
                role="user",
                parts=[types.Part(text=CONTEXT_LABEL + "\n" + json.dumps(context))],
            )
        )
        if current.previous_png is not None:
            llm_request.contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part(text="Previous reviewed canvas: comparison only, not current."),
                        png_part(current.previous_png),
                    ],
                )
            )
        inject_canvas(llm_request, current.png)
        return None

    def submit_review(
        round_number: int,
        strengths: list[str],
        issues: list[str],
        suggestions: list[str],
        decision: str,
        rationale: str,
        tool_context: ToolContext,
        score: float | None = None,
    ) -> dict:
        """Submit one visual review using separate fields. Valid STOP exits the ADK loop.

        Use the current round_number. Choose CONTINUE or STOP. Supply short arrays
        of strings, a nonblank rationale, and an optional score from 0 to 10.
        CONTINUE requires at least one issue and one actionable suggestion.
        """
        nonlocal accepted
        if accepted or current is None:
            return report_error("No additional review is allowed this turn.")
        try:
            review = validate_review(
                {
                    "round_number": round_number,
                    "strengths": strengths,
                    "issues": issues,
                    "suggestions": suggestions,
                    "decision": decision,
                    "rationale": rationale,
                    "score": score,
                },
                current.round_number,
            )
        except ReviewValidationError as exc:
            return report_error(str(exc))
        stored = {**review.as_json(), "image_sha256": current.image_sha256}
        tool_context.state[REVIEW_KEY] = stored
        accepted = True
        # Both outcomes finish the Critic turn. Only validated STOP escalates.
        tool_context.actions.skip_summarization = True
        if review.decision == "STOP":
            exit_loop(tool_context)
        return {"status": "ok", "review": stored}

    def after_agent_callback(callback_context):
        if not accepted:
            raise CriticError("Critic ended without a valid submitted review.")
        return None

    return LlmAgent(
        name=CRITIC_NAME,
        description="Independently evaluates the actual immutable round artwork.",
        model=create_model(settings),
        instruction=PROMPT_PATH.read_text(encoding="utf-8"),
        tools=[ReviewFunctionTool(submit_review, lambda: current, report_error)],
        before_agent_callback=before_agent_callback,
        before_model_callback=before_model_callback,
        after_agent_callback=after_agent_callback,
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )
