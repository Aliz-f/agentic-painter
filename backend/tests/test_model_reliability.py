import asyncio

import httpx
import litellm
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
        (408, "provider_timeout", True),
        (501, "provider_server_error", False),
        (429, "provider_rate_limit", True),
        (502, "provider_unavailable", True),
        (503, "provider_unavailable", True),
        (504, "provider_unavailable", True),
        (500, "provider_server_error", True),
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
    "error,code",
    [
        (TimeoutError("private timeout"), "provider_timeout"),
        (httpx.ConnectError("private connection"), "provider_connection"),
        (httpx.RemoteProtocolError("private disconnect"), "provider_connection"),
        (RuntimeError("private unknown"), "provider_unclassified"),
    ],
)
def test_safe_non_status_provider_classification(error, code):
    failure = classify_failure(error)
    assert failure.code == code
    assert failure.retryable is (code != "provider_unclassified")
    assert "private" not in str(failure.payload())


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


def test_transient_failure_retries_transport_once_then_returns_response(monkeypatch):
    events = []
    calls = []
    sleeps = []
    expected = object()

    async def transient(self, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise httpx.ConnectError("PRIVATE_PROVIDER_TEXT")
        return expected

    async def no_wait(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr(LiteLLMClient, "acompletion", transient)
    monkeypatch.setattr(asyncio, "sleep", no_wait)
    client = ReliableLiteLLMClient(
        RunRequest(model_retry_backoff_seconds=1),
        lambda: 60,
        lambda: 10 - len(calls),
        lambda kind, **payload: events.append((kind, payload)),
    )

    result = asyncio.run(client.acompletion("model", [], []))

    assert result is expected
    assert len(calls) == 2
    assert sleeps == [1]
    assert all(call["num_retries"] == call["max_retries"] == 0 for call in calls)
    assert [kind for kind, _ in events] == [
        "model_attempt",
        "model_result",
        "model_attempt",
        "model_result",
    ]
    assert events[1][1]["retry_decision"] == "retry_scheduled"
    assert events[1][1]["retrying"] is True
    assert events[-1][1]["outcome"] == "response_received"
    assert "PRIVATE_PROVIDER_TEXT" not in str(events)


def test_pinned_litellm_wrapped_errors_preserve_status_and_retry_after():
    error = litellm.APIError(
        status_code=403, message="PRIVATE", llm_provider="openai", model="test"
    )
    assert classify_failure(error).code == "provider_authentication"
    assert classify_failure(error).status_code == 403
    reply = http_failure(504, "7").response
    timeout = litellm.Timeout(
        message="PRIVATE",
        model="test",
        llm_provider="openai",
        exception_status_code=504,
        response=reply,
    )
    assert classify_failure(timeout).code == "provider_unavailable"
    assert classify_failure(timeout).status_code == 504
    assert retry_after_seconds(timeout) == 7


def test_slow_first_attempt_is_retried_with_remaining_logical_budget(monkeypatch):
    from time import monotonic

    calls = []
    events = []
    started = monotonic()

    async def complete(self, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            await asyncio.sleep(10)
        return "response"

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    client = ReliableLiteLLMClient(
        RunRequest(model_attempt_seconds=1, model_retry_backoff_seconds=1),
        lambda: max(0, 5 - (monotonic() - started)),
        lambda: 10 - len(calls),
        lambda kind, **payload: events.append((kind, payload)),
    )
    assert asyncio.run(client.acompletion("model", [], [])) == "response"
    assert len(calls) == 2
    assert calls[0]["timeout"] == 1
    assert events[1][1]["failure_kind"] == "provider_timeout"
    assert events[1][1]["retrying"]


def test_painter_retry_preserves_final_attempt_for_critic(monkeypatch):
    calls = []
    events = []

    async def fail(self, **kwargs):
        calls.append(kwargs)
        raise TimeoutError("PRIVATE")

    monkeypatch.setattr(LiteLLMClient, "acompletion", fail)
    client = ReliableLiteLLMClient(
        RunRequest(),
        lambda: 60,
        lambda: 2 - len(calls),
        lambda kind, **payload: events.append((kind, payload)),
        reserve_attempts=1,
    )
    with pytest.raises(TimeoutError):
        asyncio.run(client.acompletion("model", [], []))
    assert len(calls) == 1
    assert events[-1][1]["retry_decision"] == "attempt_budget"


def test_default_four_full_attempt_budgets_with_accelerated_clock(monkeypatch):
    """Simulate four full timeouts, including exponential waits, without real waiting."""
    request = RunRequest()
    remaining = request.model_request_seconds
    timeouts = []
    waits = []
    events = []

    async def timeout(*args, **kwargs):
        nonlocal remaining
        seconds = kwargs["timeout"]
        timeouts.append(seconds)
        remaining -= seconds
        raise TimeoutError("simulated attempt timeout")

    async def sleep(seconds):
        nonlocal remaining
        waits.append(seconds)
        remaining -= seconds

    monkeypatch.setattr(LiteLLMClient, "acompletion", timeout)
    monkeypatch.setattr(asyncio, "sleep", sleep)
    client = ReliableLiteLLMClient(
        request,
        lambda: remaining,
        lambda: 10 - len(timeouts),
        lambda kind, **payload: events.append((kind, payload)),
    )
    with pytest.raises(TimeoutError):
        asyncio.run(client.acompletion("model", [], []))
    assert timeouts == [120] * 4
    assert waits == [2, 4, 8]
    assert remaining == 16
    assert events[-1][1]["retry_decision"] == "retry_limit"


@pytest.mark.parametrize("successful_attempt", [1, 2, 3, 4])
def test_success_on_any_attempt_stops_retries(monkeypatch, successful_attempt):
    request = RunRequest()
    calls = []
    waits = []
    events = []

    async def complete(self, **kwargs):
        calls.append(kwargs)
        if len(calls) < successful_attempt:
            raise TimeoutError("simulated timeout")
        return "response"

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(LiteLLMClient, "acompletion", complete)
    monkeypatch.setattr(asyncio, "sleep", sleep)
    client = ReliableLiteLLMClient(
        request,
        lambda: request.model_request_seconds,
        lambda: 10 - len(calls),
        lambda kind, **payload: events.append((kind, payload)),
    )
    assert asyncio.run(client.acompletion("model", [], [])) == "response"
    assert len(calls) == successful_attempt
    assert all(call["timeout"] == 120 for call in calls)
    assert waits == [2, 4, 8][: successful_attempt - 1]
    assert events[-1][1]["outcome"] == "response_received"
    assert events[-1][1]["retrying"] is False
