from datetime import datetime, timedelta, timezone

import pytest
import respx

from src.core.config import settings
from src.publisher.base import ValidationFailed
from src.publisher.official import auth

ROOT = "https://graph.threads.net"


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    monkeypatch.setattr(settings, "THREADS_APP_ID", "app")
    monkeypatch.setattr(settings, "THREADS_APP_SECRET", "sec")
    monkeypatch.setattr(settings, "THREADS_REDIRECT_URI", "https://x/cb")


def test_state_roundtrip():
    state = auth.sign_state(7)
    assert auth.verify_state(state) == 7
    with pytest.raises(ValueError):
        auth.verify_state("8" + state[1:])
    with pytest.raises(ValueError):
        auth.verify_state("garbage")


def test_authorize_url():
    url = auth.build_authorize_url(7)
    assert url.startswith("https://threads.net/oauth/authorize?")
    assert "client_id=app" in url
    assert "response_type=code" in url
    assert "threads_manage_replies" in url
    assert "state=7." in url


def test_exchange_code_then_long_lived():
    with respx.mock(base_url=ROOT) as mock:
        short = mock.post("/oauth/access_token").respond(200, json={"access_token": "SHORT", "user_id": "U1"})
        mock.get("/access_token").respond(200, json={"access_token": "LONG", "expires_in": 5184000})
        info = auth.exchange_code("CODE")
    assert info.user_id == "U1"
    assert info.access_token == "LONG"
    expected = datetime.now(timezone.utc) + timedelta(seconds=5184000)
    assert abs((info.expires_at - expected).total_seconds()) < 60
    assert b"code=CODE" in short.calls.last.request.content


def test_refresh():
    with respx.mock(base_url=ROOT) as mock:
        route = mock.get("/refresh_access_token").respond(200, json={"access_token": "NEW", "expires_in": 100})
        info = auth.refresh("OLD")
    assert info.access_token == "NEW"
    assert route.calls.last.request.url.params["grant_type"] == "th_refresh_token"


NOW = datetime(2026, 11, 19, tzinfo=timezone.utc)


@pytest.mark.parametrize("expires_at,refreshed_at,expected", [
    (NOW + timedelta(days=3), NOW - timedelta(days=2), True),
    (NOW + timedelta(days=3), NOW - timedelta(hours=1), False),
    (NOW + timedelta(days=30), NOW - timedelta(days=30), False),
    (None, None, False),
    (NOW + timedelta(days=3), None, True),
    ((NOW + timedelta(days=3)).replace(tzinfo=None), (NOW - timedelta(days=2)).replace(tzinfo=None), True),
])
def test_needs_refresh(expires_at, refreshed_at, expected):
    assert auth.needs_refresh(expires_at, refreshed_at, NOW) is expected


def test_missing_config_raises(monkeypatch):
    monkeypatch.setattr(settings, "THREADS_APP_SECRET", "")
    with pytest.raises(ValidationFailed):
        auth.build_authorize_url(1)
    with pytest.raises(ValidationFailed):
        auth.exchange_long_lived("x")
