from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest

from app import connectivity
from app.config import Settings


@pytest.mark.parametrize("status,expected", [(200, 0), (401, 1), (503, 1)])
def test_connectivity_only_gets_metadata(monkeypatch, capsys, status, expected):
    settings = Settings("PRIVATE_KEY", "openai/test", "https://example.invalid/v1")
    monkeypatch.setattr(connectivity.socket, "getaddrinfo", Mock(return_value=[]))
    monkeypatch.setattr(
        connectivity.socket, "create_connection", Mock(return_value=nullcontext(Mock()))
    )
    tls = Mock()
    tls.version.return_value = "TLSv1.3"
    context = Mock()
    context.wrap_socket.return_value = nullcontext(tls)
    monkeypatch.setattr(connectivity.ssl, "create_default_context", lambda: context)
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(status, content=b"PRIVATE_PROVIDER_TEXT")

    client = httpx.Client(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(connectivity.httpx, "Client", lambda **kwargs: client)
    assert connectivity.check(settings) == expected
    assert len(requests) == 1 and requests[0].method == "GET"
    assert requests[0].url.path == "/v1/models"
    assert requests[0].headers["Authorization"] == "Bearer PRIVATE_KEY"
    captured = capsys.readouterr()
    assert "PRIVATE" not in captured.out + captured.err


def test_dns_failure_does_not_send_http(monkeypatch, capsys):
    monkeypatch.setattr(connectivity.socket, "getaddrinfo", Mock(side_effect=OSError("PRIVATE")))
    settings = Settings("PRIVATE_KEY", "openai/test", "https://example.invalid/v1")
    assert connectivity.check(settings) == 1
    captured = capsys.readouterr()
    assert "DNS resolution" in captured.err
    assert "PRIVATE" not in captured.err
