from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.routers.threads import get_service
from src.main import app
from src.models.account import Account
from src.models.idea import Idea
from src.publisher.base import (
    AccountInactive,
    AccountNotFound,
    AuthExpired,
    CapabilityNotSupported,
    IdeaAlreadyExecuted,
    IdeaNotFound,
    PublisherError,
    RateLimited,
    ThreadsApiError,
    ValidationFailed,
)
from src.publisher.official import auth
from src.publisher.official.auth import TokenInfo
from src.publisher.service import PublisherService
from tests.publisher.fakes import FakePublisher

NOW = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)


@pytest.fixture
def fake():
    return FakePublisher()


@pytest.fixture
def client(db, fake):
    svc = PublisherService(db, publisher_factory=lambda acc: fake, now=lambda: NOW)
    app.dependency_overrides[get_service] = lambda: svc
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _account(db, **kw) -> Account:
    data = dict(
        username="agent", access_token="SECRET_TKN", threads_user_id="U1",
        token_expires_at=NOW + timedelta(days=50), token_refreshed_at=NOW - timedelta(days=1),
    )
    data.update(kw)
    acc = Account(**data)
    db.add(acc)
    db.flush()
    return acc


def test_create_post_ok(client, db, fake):
    acc = _account(db)
    r = client.post(f"/api/v1/threads/{acc.id}/posts", json={"text": "hi"})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == "P1"
    assert fake.calls == [("publish_text", "hi", None)]


def test_reply_and_reads(client, db, fake):
    acc = _account(db)
    base = f"/api/v1/threads/{acc.id}"
    assert client.post(f"{base}/posts/P0/reply", json={"text": "yo"}).json()["id"] == "P1"
    assert client.get(f"{base}/posts/P0/replies", params={"limit": 5}).json()["items"][0]["id"] == "R1"
    assert client.get(f"{base}/search", params={"q": "abc"}).json()[0]["id"] == "R1"
    assert client.get(f"{base}/insights").json() == {"followers_count": 2}
    assert client.get(f"{base}/publishing-limit").json()["post_total"] == 250
    assert client.post(f"{base}/replies/R1/hide", json={"hide": False}).status_code == 200
    assert client.delete(f"{base}/posts/P0").status_code == 200
    assert ("get_replies", "P0", 5, None) in fake.calls
    assert ("hide_reply", "R1", False) in fake.calls


def test_limit_validation(client, db):
    acc = _account(db)
    assert client.get(f"/api/v1/threads/{acc.id}/posts", params={"limit": 101}).status_code == 422


@pytest.mark.parametrize("exc,status", [
    (AccountNotFound("x"), 404),
    (IdeaNotFound("x"), 404),
    (AccountInactive("x"), 409),
    (IdeaAlreadyExecuted("x"), 409),
    (ValidationFailed("x"), 422),
    (AuthExpired("x"), 401),
    (RateLimited("x"), 429),
    (CapabilityNotSupported("x"), 501),
    (ThreadsApiError(100, "x"), 502),
    (PublisherError("x"), 400),
])
def test_status_mapping(client, db, fake, exc, status):
    acc = _account(db)
    fake.raise_on["publish_text"] = exc
    r = client.post(f"/api/v1/threads/{acc.id}/posts", json={"text": "hi"})
    assert r.status_code == status
    assert "detail" in r.json()


def test_no_token_401(client, db):
    acc = _account(db, access_token=None)
    r = client.post(f"/api/v1/threads/{acc.id}/posts", json={"text": "hi"})
    assert r.status_code == 401
    assert "chưa kết nối" in r.json()["detail"]


def test_publish_idea_twice_409(client, db):
    acc = _account(db)
    idea = Idea(profile_id="p", title="t", category="c", content="nội dung")
    db.add(idea)
    db.flush()
    assert client.post(f"/api/v1/threads/{acc.id}/publish-idea/{idea.id}").status_code == 200
    assert client.post(f"/api/v1/threads/{acc.id}/publish-idea/{idea.id}").status_code == 409


def test_connect_token_response_hides_token(client, db, monkeypatch):
    acc = _account(db, access_token=None, threads_user_id=None)
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "agent"))
    r = client.post(f"/api/v1/threads/auth/{acc.id}/token", json={"access_token": "LONG_SECRET", "long_lived": True})
    assert r.status_code == 200, r.text
    assert "LONG_SECRET" not in r.text
    assert r.json()["has_token"] is True
    assert r.json()["threads_user_id"] == "U9"


def test_auth_url(client, db, monkeypatch):
    acc = _account(db)
    monkeypatch.setattr(auth, "build_authorize_url", lambda account_id: f"https://threads.net/oauth/authorize?a={account_id}")
    r = client.get(f"/api/v1/threads/auth/{acc.id}/url")
    assert r.status_code == 200
    assert r.json()["url"].endswith(f"a={acc.id}")


def test_callback_bad_state_400(client, monkeypatch):
    monkeypatch.setattr(auth.settings, "THREADS_APP_ID", "app")
    monkeypatch.setattr(auth.settings, "THREADS_APP_SECRET", "s")
    r = client.get("/api/v1/threads/auth/callback", params={"code": "c", "state": "garbage"})
    assert r.status_code == 400


def test_callback_ok(client, db, monkeypatch):
    acc = _account(db, access_token=None, threads_user_id=None)
    monkeypatch.setattr(auth, "verify_state", lambda s: acc.id)
    monkeypatch.setattr(auth, "exchange_code", lambda c: TokenInfo(access_token="LONG", expires_at=NOW + timedelta(days=60)))
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "agent"))
    r = client.get("/api/v1/threads/auth/callback", params={"code": "c", "state": "st"})
    assert r.status_code == 200, r.text
    assert r.json()["has_token"] is True
