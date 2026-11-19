from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from src.models import AgentAction, Interaction
from src.persona_agent.approvals import EXPIRY, ApprovalNotFound, ApprovalNotPending, ApprovalService
from src.publisher.base import ThreadsApiError
from src.publisher.service import PublisherService
from tests.persona_agent.fakes import FixedClock, make_persona
from tests.publisher.fakes import FakePublisher

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


@pytest.fixture
def clock():
    return FixedClock(NOW)


@pytest.fixture
def fake():
    return FakePublisher()


@pytest.fixture
def svc(db, fake, clock):
    pub = PublisherService(db, publisher_factory=lambda a: fake, now=clock.now)
    return ApprovalService(db, pub, now=clock.now)


def _actions(db, kind):
    return db.scalars(select(AgentAction).where(AgentAction.kind == kind)).all()


def test_enqueue_sets_expiry_and_action(db, svc):
    p = make_persona(db)
    post = svc.enqueue(p, kind="post", text="t", reason="affiliate", product_id=None)
    reply = svc.enqueue(p, kind="reply", text="r", reason="sensitive", target_post_id="X",
                        counterpart_username="lan", their_text="hỏi")
    assert post.status == "pending"
    assert post.expires_at == NOW + EXPIRY["post"] == NOW + timedelta(hours=48)
    assert reply.expires_at == NOW + timedelta(hours=12)
    q = _actions(db, "queued")
    assert sorted(a.detail["queue_kind"] for a in q) == ["post", "reply"]
    by_id = {a.detail["approval_id"]: a for a in q}
    assert by_id[post.id].detail["affiliate"] is True
    assert by_id[reply.id].detail["counterpart_username"] == "lan"


def test_approve_post_uses_edited_text(db, svc, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="cũ", reason="affiliate")
    svc.set_edit(item.id, "mới")
    res = svc.approve(item.id)
    assert res.error is None
    assert fake.calls[-1] == ("publish_text", "mới", None)
    assert item.status == "approved" and item.result_post_id == "P1" and item.decided_at == NOW
    posts = _actions(db, "post")
    assert len(posts) == 1 and posts[0].detail["from_queue"] == item.id and posts[0].detail["affiliate"]


def test_approve_explicit_text_wins(db, svc, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="cũ", reason="sensitive")
    svc.set_edit(item.id, "sửa")
    svc.approve(item.id, edited_text="cuối")
    assert fake.calls[-1] == ("publish_text", "cuối", None)


def test_approve_reply_records_interaction(db, svc, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="reply", text="đáp", reason="sensitive", target_post_id="T9",
                       counterpart_username="lan", their_text="hỏi gì")
    svc.approve(item.id)
    assert fake.calls[-1][:3] == ("reply", "T9", "đáp")
    i = db.scalars(select(Interaction)).one()
    assert (i.counterpart_username, i.their_post_id, i.their_text, i.our_post_id, i.our_text) == (
        "lan", "T9", "hỏi gì", "P1", "đáp")


def test_approve_twice_raises_not_pending(db, svc, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="t", reason="affiliate")
    svc.approve(item.id)
    with pytest.raises(ApprovalNotPending):
        svc.approve(item.id)
    assert len(fake.calls) == 1


def test_approve_unknown_raises_not_found(svc):
    with pytest.raises(ApprovalNotFound):
        svc.approve(999)


def test_approve_meta_error_marks_failed(db, svc, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="t", reason="affiliate")
    fake.raise_on["publish_text"] = ThreadsApiError(100, "bad")
    res = svc.approve(item.id)
    assert res.error.startswith("ThreadsApiError")
    assert item.status == "failed" and item.error == res.error
    assert _actions(db, "post") == []


def test_approve_expired_item(db, svc, clock, fake):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="t", reason="affiliate")
    clock.advance(hours=49)
    with pytest.raises(ApprovalNotPending):
        svc.approve(item.id)
    assert item.status == "expired" and fake.calls == []


def test_expire_due(db, svc, clock):
    p = make_persona(db)
    post = svc.enqueue(p, kind="post", text="t", reason="affiliate")
    reply = svc.enqueue(p, kind="reply", text="r", reason="sensitive", target_post_id="X")
    clock.advance(hours=13)
    expired = svc.expire_due()
    assert [i.id for i in expired] == [reply.id]
    assert reply.status == "expired" and post.status == "pending"


def test_reject(db, svc):
    p = make_persona(db)
    item = svc.enqueue(p, kind="post", text="t", reason="affiliate")
    svc.reject(item.id)
    assert item.status == "rejected" and item.decided_at == NOW
    with pytest.raises(ApprovalNotPending):
        svc.reject(item.id)
    with pytest.raises(ApprovalNotPending):
        svc.set_edit(item.id, "x")


def test_list_filters(db, svc):
    p1, p2 = make_persona(db, "a"), make_persona(db, "b")
    i1 = svc.enqueue(p1, kind="post", text="t", reason="affiliate")
    i2 = svc.enqueue(p2, kind="post", text="t", reason="affiliate")
    svc.reject(i2.id)
    assert [i.id for i in svc.list()] == [i1.id]
    assert [i.id for i in svc.list(status=None, persona_id=p2.id)] == [i2.id]


def test_decisions_lock_the_row(db, svc, monkeypatch):
    """Duyệt đồng thời từ API và Telegram không được đăng hai lần: phải SELECT ... FOR UPDATE."""
    item = svc.enqueue(make_persona(db), kind="post", text="t", reason="affiliate")
    seen = []
    real_get = db.get

    def spy(entity, ident, **kw):
        seen.append((entity.__name__, kw.get("with_for_update")))
        return real_get(entity, ident, **kw)

    monkeypatch.setattr(db, "get", spy)
    svc.approve(item.id)
    assert ("ApprovalItem", True) in seen
