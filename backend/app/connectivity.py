"""Explicit provider connectivity check; never sends a completion request."""

import logging
import socket
import ssl
import sys
from time import monotonic
from urllib.parse import urlsplit

import httpx

from app.config import ConfigurationError, Settings, load_settings
from app.infrastructure.agents.reliability import classify_failure


def check(settings: Settings) -> int:
    try:
        url = urlsplit(settings.api_base)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            print("API_BASE must be a clean HTTPS base URL for this diagnostic.", file=sys.stderr)
            return 2
        port = url.port or 443
    except ValueError:
        print("Invalid API_BASE URL.", file=sys.stderr)
        return 2
    try:
        socket.getaddrinfo(url.hostname, port, type=socket.SOCK_STREAM)
        print("PASS: DNS resolution.", flush=True)
    except OSError:
        print("FAIL: DNS resolution. Check campus VPN and container DNS.", file=sys.stderr)
        return 1
    try:
        with socket.create_connection((url.hostname, port), timeout=10) as connection:
            print("PASS: TCP connection.", flush=True)
            with ssl.create_default_context().wrap_socket(
                connection, server_hostname=url.hostname
            ) as tls:
                print(f"PASS: TLS verification ({tls.version()}).", flush=True)
    except (OSError, ssl.SSLError):
        print("FAIL: TCP/TLS. Check VPN routing, firewall and certificates.", file=sys.stderr)
        return 1
    started = monotonic()
    try:
        with httpx.Client(timeout=10, follow_redirects=False) as client:
            response = client.get(
                settings.api_base.rstrip("/") + "/models",
                headers={"Authorization": f"Bearer {settings.api_key}"},
            )
        print(f"GET /models: HTTP {response.status_code} in {monotonic() - started:.2f}s.")
        if response.status_code in (401, 403):
            print("FAIL: Check credential validity and model access.", file=sys.stderr)
            return 1
        if response.status_code == 404:
            print("Metadata endpoint unavailable; inference access remains unverified.")
            return 1
        if response.status_code != 200:
            print("FAIL: Metadata endpoint did not return HTTP 200.", file=sys.stderr)
            return 1
        print("PASS: Authenticated metadata endpoint reachable. Inference is not verified.")
        return 0
    except Exception as exc:
        print(f"FAIL: {classify_failure(exc).hint}", file=sys.stderr)
        return 1


def main() -> int:
    logging.disable(logging.CRITICAL)
    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return check(settings)


if __name__ == "__main__":
    raise SystemExit(main())
