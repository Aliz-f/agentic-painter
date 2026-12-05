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
    timeout_seconds: int = 3600
    enable_batch: bool = True

    def __post_init__(self):
        if not isinstance(self.subject, str) or not self.subject.strip():
            raise ValueError("Subject must be nonblank text.")
        for value, limit in ((self.subject, 2000), (self.style, 1000)):
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError("Subject or style exceeds its text limit.")
            value.encode("utf-8")
        for value, limit in ((self.max_llm_calls, 3000), (self.timeout_seconds, 86400)):
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError("Invalid run execution limit.")
        if type(self.enable_batch) is not bool:
            raise ValueError("enable_batch must be boolean.")


@dataclass(frozen=True)
class RunResult:
    path: Path
    rounds: int
    stop_reason: Literal["critic_approved", "max_rounds"]
