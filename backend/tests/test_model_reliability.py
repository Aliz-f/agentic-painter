import asyncio

import httpx
import pytest
from google.adk.models.lite_llm import LiteLLMClient

from app.domain.painting import RunRequest
from app.infrastructure.agents.reliability import (
    ReliableLiteLLMClient,
    classify_failure,
    retry_after_seconds,
)


def http_failure(status, retry_after=None):
    request = httpx.Request("POST", "https://example.invalid/v1")
    response = httpx.Response(
        status,
        headers={} if retry_after is None else {"Retry-After": retry_after},
        request=request,
    )
    return httpx.HTTPStatusError("PRIVATE_PROVIDER_TEXT", request=request, response=response)


@pytest.mark.parametrize(
    "status,code,retryable",
    [
        (401, "provider_authentication", False),
        (403, "provider_authentication", False),
        (400, "provider_request_rejected", False),
        (429, "provider_rate_limit", True),
        (502, "provider_unavailable", True),
        (503, "provider_unavailable", True),
        (504, "provider_unavailable", True),
        (500, "provider_server_error", False),
    ],
)
def test_safe_provider_classification(status, code, retryable):
    failure = classify_failure(http_failure(status))
    assert failure.code == code
    assert failure.retryable == retryable
    assert failure.status_code == status
    assert "PRIVATE_PROVIDER_TEXT" not in str(failure.payload())


def test_retry_after_parses_seconds_and_ignores_invalid():
    assert retry_after_seconds(http_failure(429, "7")) == 7
    assert retry_after_seconds(http_failure(429, "NaN")) is None
    assert retry_after_seconds(http_failure(429, "not a date")) is None


@pytest.mark.parametrize(
    "error,remaining,budget,decision",
    [
        (http_failure(401), 60, 10, "not_retryable"),
        (http_failure(429, "120"), 60, 10, "deadline_budget"),
        (http_failure(503), 60, 1, "attempt_budget"),
        (TimeoutError("secret"), 0.5, 10, "deadline_budget"),
    ],
)
def test_no_retry_when_disallowed(monkeypatch, error, remaining, budget, decision):
    events = []
    calls = []

    async def fail(self, **kwargs):
        calls.append(kwargs)
        raise error

    monkeypatch.setattr(LiteLLMClient, "acompletion", fail)
    client = ReliableLiteLLMClient(
        RunRequest(),
        lambda: remaining,
        lambda: budget - len(calls),
        lambda kind, **payload: events.append((kind, payload)),
    )
    with pytest.raises(type(error)):
        asyncio.run(client.acompletion("model", [], []))
    assert len(calls) == 1
    assert calls[0]["num_retries"] == calls[0]["max_retries"] == 0
    assert events[-1][1]["retry_decision"] == decision
    assert not events[-1][1]["retrying"]
    assert "PRIVATE_PROVIDER_TEXT" not in str(events)


def test_user_cancellation_never_retries(monkeypatch):
    events = []
    calls = []

    async def cancelled(self, **kwargs):
        calls.append(kwargs)
        raise asyncio.CancelledError

    monkeypatch.setattr(LiteLLMClient, "acompletion", cancelled)
    client = ReliableLiteLLMClient(
        RunRequest(),
        lambda: 60,
        lambda: 10,
        lambda kind, **payload: events.append((kind, payload)),
    )
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(client.acompletion("model", [], []))
    assert len(calls) == 1
    assert [kind for kind, _ in events] == ["model_attempt"]
