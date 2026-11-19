from datetime import datetime, timedelta, timezone

import pytest

from src.models.account import Account
from src.models.idea import Idea
from src.publisher import factory
from src.publisher.base import (
    AccountInactive,
    AccountNotFound,
    AuthExpired,
    CapabilityNotSupported,
    IdeaAlreadyExecuted,
    IdeaNotFound,
    RateLimited,
    ValidationFailed,
)
from src.publisher.official import auth
from src.publisher.official.auth import TokenInfo
from src.publisher.service import PublisherService
from tests.publisher.fakes import FakePublisher

NOW = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)


def make_account(db, **kw) -> Account:
    data = dict(
        username="agent", access_token="TKN", threads_user_id="U1",
        token_expires_at=NOW + timedelta(days=50), token_refreshed_at=NOW - timedelta(days=10),
    )
    data.update(kw)
    acc = Account(**data)
    db.add(acc)
    db.flush()
    return acc


def make_service(db, fake=None):
    fake = fake or FakePublisher()
    return PublisherService(db, publisher_factory=lambda acc: fake, now=lambda: NOW), fake


def test_for_account_not_found(db):
    svc, _ = make_service(db)
    with pytest.raises(AccountNotFound):
        svc.for_account(999)


def test_for_account_inactive(db):
    acc = make_account(db, status="banned")
    svc, _ = make_service(db)
    with pytest.raises(AccountInactive):
        svc.for_account(acc.id)


def test_missing_token(db):
    acc = make_account(db, access_token=None)
    svc, _ = make_service(db)
    with pytest.raises(AuthExpired, match="chưa kết nối"):
        svc.for_account(acc.id)


def test_expired_token(db):
    acc = make_account(db, token_expires_at=NOW - timedelta(minutes=1))
    svc, _ = make_service(db)
    with pytest.raises(AuthExpired, match="hết hạn"):
        svc.for_account(acc.id)


def test_refresh_when_due_with_naive_datetime(db, monkeypatch):
    acc = make_account(
        db,
        token_expires_at=(NOW + timedelta(days=3)).replace(tzinfo=None),
        token_refreshed_at=(NOW - timedelta(days=2)).replace(tzinfo=None),
    )
    calls = []

    def fake_refresh(token):
        calls.append(token)
        return TokenInfo(access_token="NEW", expires_at=NOW + timedelta(days=60))

    monkeypatch.setattr(auth, "refresh", fake_refresh)
    svc, _ = make_service(db)
    svc.for_account(acc.id)
    assert calls == ["TKN"]
    assert acc.access_token == "NEW"
    assert acc.token_refreshed_at == NOW


def test_no_refresh_when_fresh(db, monkeypatch):
    acc = make_account(db)
    monkeypatch.setattr(auth, "refresh", lambda t: pytest.fail("không được refresh"))
    svc, _ = make_service(db)
    svc.for_account(acc.id)


def test_publish_routes_by_image_count(db):
    acc = make_account(db)
    svc, fake = make_service(db)
    svc.publish(acc.id, text="a")
    svc.publish(acc.id, text="b", image_urls=["u1"])
    svc.publish(acc.id, text="c", image_urls=["u1", "u2", "u3"])
    assert [c[0] for c in fake.calls] == ["publish_text", "publish_image", "publish_carousel"]
    assert acc.post_count == 3


def test_publish_blocked_when_quota_exhausted(db):
    acc = make_account(db)
    svc, fake = make_service(db, FakePublisher(posts_left=0))
    with pytest.raises(RateLimited):
        svc.publish(acc.id, text="a")
    assert fake.calls == []
    assert acc.post_count == 0


def test_reply_blocked_when_reply_quota_exhausted(db):
    acc = make_account(db)
    svc, fake = make_service(db, FakePublisher(replies_left=0))
    with pytest.raises(RateLimited):
        svc.reply(acc.id, "P0", "hi")
    assert fake.calls == []


def test_reply_ok(db):
    acc = make_account(db)
    svc, fake = make_service(db)
    svc.reply(acc.id, "P0", "hi")
    assert fake.calls == [("reply", "P0", "hi", None)]
    assert acc.post_count == 0


def _idea(db, **kw) -> Idea:
    data = dict(profile_id="p", title="t", category="c", content="nội dung", image_candidates=["u1", "u2"])
    data.update(kw)
    idea = Idea(**data)
    db.add(idea)
    db.flush()
    return idea


def test_publish_idea_marks_executed(db):
    acc = make_account(db)
    idea = _idea(db)
    svc, fake = make_service(db)
    svc.publish_idea(acc.id, idea.id)
    assert fake.calls == [("publish_image", "u1", "nội dung")]
    assert idea.is_executed is True
    assert idea.executed_at is not None


def test_publish_idea_without_images(db):
    acc = make_account(db)
    idea = _idea(db, image_candidates=None)
    svc, fake = make_service(db)
    svc.publish_idea(acc.id, idea.id)
    assert fake.calls[0][0] == "publish_text"


def test_publish_idea_twice(db):
    acc = make_account(db)
    idea = _idea(db)
    svc, fake = make_service(db)
    svc.publish_idea(acc.id, idea.id)
    with pytest.raises(IdeaAlreadyExecuted):
        svc.publish_idea(acc.id, idea.id)
    assert len(fake.calls) == 1


def test_publish_idea_not_found(db):
    acc = make_account(db)
    svc, _ = make_service(db)
    with pytest.raises(IdeaNotFound):
        svc.publish_idea(acc.id, 999)


def test_connect_token_username_mismatch(db, monkeypatch):
    acc = make_account(db, access_token=None, threads_user_id=None)
    monkeypatch.setattr(auth, "exchange_long_lived", lambda t: TokenInfo(access_token="LONG", expires_at=NOW + timedelta(days=60)))
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "someone_else"))
    svc, _ = make_service(db)
    with pytest.raises(ValidationFailed):
        svc.connect_token(acc.id, "SHORT")
    assert acc.access_token is None


def test_connect_token_ok(db, monkeypatch):
    acc = make_account(db, access_token=None, threads_user_id=None, username="Agent")
    monkeypatch.setattr(auth, "exchange_long_lived", lambda t: TokenInfo(access_token="LONG", expires_at=NOW + timedelta(days=60)))
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "@agent"))
    svc, _ = make_service(db)
    svc.connect_token(acc.id, "SHORT")
    assert acc.threads_user_id == "U9"
    assert acc.access_token == "LONG"
    assert acc.token_expires_at == NOW + timedelta(days=60)
    assert acc.token_refreshed_at == NOW


def test_connect_token_long_lived_skips_exchange(db, monkeypatch):
    acc = make_account(db, access_token=None, threads_user_id=None)
    monkeypatch.setattr(auth, "exchange_long_lived", lambda t: pytest.fail("không được đổi"))
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "agent"))
    svc, _ = make_service(db)
    svc.connect_token(acc.id, "LONG", long_lived=True)
    assert acc.access_token == "LONG"
    assert acc.token_expires_at == NOW + timedelta(days=60)


def test_connect_oauth(db, monkeypatch):
    acc = make_account(db, access_token=None, threads_user_id=None)
    monkeypatch.setattr(auth, "verify_state", lambda s: acc.id)
    monkeypatch.setattr(auth, "exchange_code", lambda c: TokenInfo(access_token="LONG", expires_at=NOW + timedelta(days=60), user_id="U9"))
    monkeypatch.setattr(auth, "fetch_me", lambda t: ("U9", "agent"))
    svc, _ = make_service(db)
    assert svc.connect_oauth("st", "code").access_token == "LONG"


def test_factory_cookie_not_supported(db):
    acc = make_account(db, backend="cookie")
    with pytest.raises(CapabilityNotSupported):
        factory.get_publisher(acc)


def test_factory_official(db):
    from src.publisher.official.publisher import OfficialPublisher
    assert isinstance(factory.get_publisher(make_account(db)), OfficialPublisher)
