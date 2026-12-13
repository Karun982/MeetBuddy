"""Regression tests for URL validation hardening and authentication rate limiting."""

from fastapi.testclient import TestClient
import pytest

from app.core.exceptions import AppException
from app.main import app
from app.modules.authentication.rate_limit import clear_auth_rate_limits
from app.modules.meetings.attendee_service import validate_meeting_url


def test_validate_meeting_url_rejects_spoofed_hosts() -> None:
    assert (
        validate_meeting_url("https://meet.google.com/abc-defg-hij")
        == "https://meet.google.com/abc-defg-hij"
    )
    assert (
        validate_meeting_url("https://us06web.zoom.us/j/123456789")
        == "https://us06web.zoom.us/j/123456789"
    )
    assert (
        validate_meeting_url("https://teams.microsoft.com/l/meetup-join/xyz")
        == "https://teams.microsoft.com/l/meetup-join/xyz"
    )

    spoofed_urls = [
        "https://meet.google.com.evil.com/abc-defg-hij",
        "https://meet.google.com@evil.com/abc",
        "javascript:alert(1)",
        "ftp://meet.google.com/abc",
        "https://evil.com/?next=https://zoom.us/j/123",
    ]
    for bad_url in spoofed_urls:
        with pytest.raises(AppException) as exc_info:
            validate_meeting_url(bad_url)
        assert exc_info.value.status_code == 422


def test_login_rate_limit_blocks_excessive_bursts() -> None:
    clear_auth_rate_limits()
    client = TestClient(app)
    try:
        headers = {"X-Forwarded-For": "198.51.100.42"}
        payload = {"email": "nobody@example.com", "password": "WrongPassword1"}
        for _ in range(15):
            resp = client.post("/api/v1/auth/login", json=payload, headers=headers)
            assert resp.status_code == 401

        blocked = client.post("/api/v1/auth/login", json=payload, headers=headers)
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        clear_auth_rate_limits()


def test_production_settings_enforce_secure_defaults() -> None:
    from app.core.config import Settings

    prod = Settings(
        ENVIRONMENT="production",
        JWT_SECRET_KEY="prod-test-secret-key",
        DEBUG=True,
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="lax",
    )
    assert prod.DEBUG is False
    assert prod.COOKIE_SECURE is True
    assert prod.COOKIE_SAMESITE == "none"


def test_security_headers_attached_on_api_responses() -> None:
    client = TestClient(app)
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("x-frame-options") == "DENY"
        assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
