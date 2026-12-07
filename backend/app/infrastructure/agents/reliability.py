"""Bound transport attempts before ADK sees a response or can execute any tool."""

import asyncio
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic

import httpx
import litellm
import openai
from google.adk.models.lite_llm import LiteLLMClient

from app.domain.painting import RunRequest


@dataclass(frozen=True)
class ProviderFailure:
    code: str
    hint: str
    retryable: bool = False
    status_code: int | None = None

    def payload(self):
        return {
            "failure_kind": self.code,
            "hint": self.hint,
            "http_status": self.status_code,
        }


def provider_status(exc: Exception) -> int | None:
    """Only inspect typed SDK/HTTP exceptions; never parse private error text."""
    if isinstance(exc, (openai.APIStatusError, litellm.APIError, litellm.Timeout)):
        status = exc.status_code
    elif isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
    else:
        return None
    return status if type(status) is int and 400 <= status <= 599 else None


def classify_failure(exc: Exception) -> ProviderFailure:
    """Never include provider messages, request bodies, URL, headers or credentials."""
    status = provider_status(exc)
    if status in (502, 503, 504):
        return ProviderFailure(
            "provider_unavailable",
            "Provider gateway or service unavailable. Check Lehmus availability.",
            True,
            status,
        )
    if status == 408 or (
        status is None
        and isinstance(exc, (TimeoutError, openai.APITimeoutError, httpx.TimeoutException))
    ):
        return ProviderFailure(
            "provider_timeout",
            "The provider attempt timed out. Check model load, VPN and execution limits.",
            True,
            status,
        )
    if status is None and isinstance(
        exc,
        (ConnectionError, openai.APIConnectionError, httpx.NetworkError, httpx.RemoteProtocolError),
    ):
        return ProviderFailure(
            "provider_connection",
            "Provider connection failed. Check host and container DNS, VPN and TLS.",
            True,
        )
    if status in (401, 403):
        return ProviderFailure(
            "provider_authentication",
            "Check the Lehmus credential and access permission; do not retry automatically.",
            status_code=status,
        )
    if status == 429:
        return ProviderFailure(
            "provider_rate_limit",
            "Provider rate or capacity limit. Respect Retry-After and avoid concurrent runs.",
            True,
            status,
        )
    if status is not None and status < 500:
        return ProviderFailure(
            "provider_request_rejected",
            "Provider rejected the request. Check model, endpoint and request compatibility.",
            status_code=status,
        )
    if status is not None:
        return ProviderFailure(
            "provider_server_error",
            "Provider returned an unexpected server error. Inspect service availability.",
            retryable=status == 500,
            status_code=status,
        )
    return ProviderFailure(
        "provider_unclassified",
        "Unclassified model client failure. Inspect local event sequence and configuration.",
    )


def retry_after_seconds(exc: Exception) -> float | None:
    if provider_status(exc) is None:
        return None
    response = getattr(exc, "response", None)
    headers = response.headers if response is not None else getattr(exc, "headers", None)
    raw = headers.get("retry-after") if headers is not None else None
    if not raw:
        return None
    try:
        seconds = float(raw)
    except ValueError:
        try:
            when = parsedate_to_datetime(raw)
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
            seconds = (when - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


class ReliableLiteLLMClient(LiteLLMClient):
    """Run-local nonstreaming transport client; no agent or tool dispatch here."""

    def __init__(
        self,
        request: RunRequest,
        remaining: Callable[[], float],
        attempts_left: Callable[[], int],
        report: Callable,
        reserve_attempts: int = 0,
    ):
        self.request = request
        self.remaining = remaining
        self.attempts_left = attempts_left
        self.report = report
        self.reserve_attempts = reserve_attempts

    async def acompletion(self, model, messages, tools, **kwargs):
        # The pinned OpenAI-compatible adapter has two independent retry knobs.
        # Disable both so this boundary owns retry timing and attempt accounting.
        kwargs = {**kwargs, "num_retries": 0, "max_retries": 0}
        streaming = bool(kwargs.get("stream"))
        total_attempts = 1 if streaming else self.request.max_model_retries + 1
        for attempt in range(1, total_attempts + 1):
            remaining = self.remaining()
            if remaining <= 0:
                raise TimeoutError("Model deadline exhausted.")
            if self.attempts_left() <= 0:
                raise RuntimeError("Provider attempt budget exhausted.")
            seconds = min(remaining, self.request.model_attempt_seconds)
            # Bound SDK I/O as well as the cooperative asyncio watchdog.
            attempt_kwargs = {**kwargs, "timeout": seconds}
            self.report(
                "model_attempt",
                attempt=attempt,
                max_attempts=total_attempts,
                attempt_timeout_seconds=round(seconds, 3),
                remaining_seconds=round(remaining, 3),
            )
            started = monotonic()
            try:
                # The outer Runner watchdog owns equal/earlier deadlines. Only
                # arm an inner timeout if the attempt has a strictly shorter limit.
                if self.request.model_attempt_seconds < remaining:
                    async with asyncio.timeout(self.request.model_attempt_seconds):
                        response = await super().acompletion(
                            model=model, messages=messages, tools=tools, **attempt_kwargs
                        )
                else:
                    response = await super().acompletion(
                        model=model, messages=messages, tools=tools, **attempt_kwargs
                    )
            except asyncio.CancelledError:
                # Do not retry cancellation, including outer watchdog expiry.
                raise
            except Exception as exc:
                failure = classify_failure(exc)
                delay = float(self.request.model_retry_backoff_seconds * (2 ** (attempt - 1)))
                retry_after = retry_after_seconds(exc)
                if retry_after is not None:
                    delay = max(delay, retry_after)
                retry = False
                if not failure.retryable:
                    decision = "not_retryable"
                elif streaming:
                    decision = "streaming_not_retried"
                elif attempt >= total_attempts:
                    decision = "retry_limit"
                elif self.attempts_left() <= self.reserve_attempts:
                    decision = "attempt_budget"
                elif delay + 1 >= self.remaining():
                    decision = "deadline_budget"
                else:
                    decision = "retry_scheduled"
                    retry = True
                self.report(
                    "model_result",
                    attempt=attempt,
                    outcome="error",
                    elapsed_seconds=round(monotonic() - started, 3),
                    retrying=retry,
                    retry_decision=decision,
                    retry_delay_seconds=delay if retry else None,
                    **failure.payload(),
                )
                if not retry:
                    raise
                await asyncio.sleep(delay)
            else:
                self.report(
                    "model_result",
                    attempt=attempt,
                    outcome="response_received",
                    elapsed_seconds=round(monotonic() - started, 3),
                    retrying=False,
                )
                return response
        raise RuntimeError("Model attempt loop ended unexpectedly.")
