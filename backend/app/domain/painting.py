"""Framework-independent painting run contracts."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MAX_ROUNDS = 30
DEFAULT_SUBJECT = (
    "A stylized winter landscape with green northern lights across a dark blue night sky, "
    "a moon, snow-covered mountains, pine trees and a partially frozen lake reflecting the aurora."
)


@dataclass(frozen=True)
class RunRequest:
    subject: str = DEFAULT_SUBJECT
    style: str = ""
    max_llm_calls: int = 900
    timeout_seconds: int = 7200
    enable_batch: bool = True
    max_painter_calls: int = 12
    max_refinement_calls: int = 8
    max_critic_calls: int = 5
    painter_turn_seconds: int = 1800
    refinement_turn_seconds: int = 1500
    critic_turn_seconds: int = 1500
    model_request_seconds: int = 1250
    max_painter_tools: int = 80
    max_painter_primitives: int = 100
    max_refinement_primitives: int = 50
    max_refinement_change: float = 0.35
    max_model_retries: int = 3
    model_retry_backoff_seconds: int = 2
    model_attempt_seconds: int = 300

    @property
    def minimum_retry_seconds(self) -> int:
        """Full attempts plus exponential backoff and one second of scheduling margin."""
        return (
            (self.max_model_retries + 1) * self.model_attempt_seconds
            + self.model_retry_backoff_seconds * (2**self.max_model_retries - 1)
            + 1
        )

    def __post_init__(self):
        if not isinstance(self.subject, str) or not self.subject.strip():
            raise ValueError("Subject must be nonblank text.")
        for value, limit in ((self.subject, 2000), (self.style, 1000)):
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError("Subject or style exceeds its text limit.")
            value.encode("utf-8")
        for value, limit in (
            (self.max_llm_calls, 3000),
            (self.timeout_seconds, 86400),
            (self.max_painter_calls, 40),
            (self.max_refinement_calls, 40),
            (self.max_critic_calls, 10),
            (self.painter_turn_seconds, 3600),
            (self.refinement_turn_seconds, 3600),
            (self.critic_turn_seconds, 3600),
            (self.model_request_seconds, 3000),
            (self.max_painter_tools, 300),
            (self.max_painter_primitives, 300),
            (self.max_refinement_primitives, 300),
        ):
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError("Invalid run execution limit.")
        if (
            type(self.max_refinement_change) not in (int, float)
            or not 0 < self.max_refinement_change <= 1
        ):
            raise ValueError("Invalid refinement pixel change fraction.")
        if type(self.max_model_retries) is not int or not 0 <= self.max_model_retries <= 3:
            raise ValueError("Invalid model retry count (0..3).")
        if (
            type(self.model_retry_backoff_seconds) is not int
            or not 1 <= self.model_retry_backoff_seconds <= 30
        ):
            raise ValueError("Invalid retry backoff (1..30 seconds).")
        if (
            type(self.model_attempt_seconds) is not int
            or not 1 <= self.model_attempt_seconds <= 600
        ):
            raise ValueError("Invalid model attempt timeout (1..600 seconds).")
        if type(self.enable_batch) is not bool:
            raise ValueError("enable_batch must be boolean.")


@dataclass(frozen=True)
class RunResult:
    path: Path
    rounds: int
    stop_reason: Literal["critic_approved", "max_rounds"]
