import json
import random
from contextlib import nullcontext
from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import select

from src.models import Account, AgentAction, ApprovalItem, Interaction, Product
from src.persona_agent import memory
from src.persona_agent.tools import ToolContext, build_persona_tools, fetch_inbox
from src.publisher.base import RateLimited, ThreadsPost
from src.publisher.service import PublisherService
from tests.persona_agent.fakes import FixedClock, ScriptedPublisher, make_persona

NOW = datetime(2026, 11, 19, 3, tzinfo=timezone.utc)  # 10:00 giờ VN


@pytest.fixture
def clock():
    return FixedClock(NOW)


@pytest.fixture
def fake():
    return ScriptedPublisher()


@pytest.fixture
def persona(db):
    return make_persona(db, "me", sensitive_topics=["chính trị"])


@pytest.fixture
def ctx(db, fake, clock, persona):
    return ToolContext(
        persona_id=persona.id, gap_minutes=10, rng=random.Random(1), now=clock.now,
        session_factory=lambda: nullcontext(db),
        service_factory=lambda s: PublisherService(s, publisher_factory=lambda a: fake, now=clock.now),
    )


@pytest.fixture
def tools(ctx):
    return {t.name: t for t in build_persona_tools(ctx)}


def call(tools, name, **args):
    return tools[name].invoke(args)


def _post(id, username="lan", text="hi"):
    return ThreadsPost(id=id, username=username, text=text)


def _seen(ctx, *posts):
    for p in posts:
        ctx.seen_posts[p.id] = p


def _product(db, persona=None, name="sp"):
    prod = Product(name=name, price=100, commission_rate=0.1, product_url="https://s.shopee.vn/x")
    db.add(prod)
    db.flush()
    if persona is not None:
        persona.products.append(prod)
        db.flush()
    return prod


def _publishes(fake):
    return [c for c in fake.calls if c[0] in ("publish_text", "reply")]


def _actions(db, kind):
    return db.scalars(select(AgentAction).where(AgentAction.kind == kind)).all()


def test_tool_names(tools):
    assert set(tools) == {
        "check_inbox", "read_thread", "search_posts", "recall", "list_my_products", "get_status",
        "publish_post", "reply", "comment", "update_self_notes", "skip",
    }


# --- comment ---

def test_comment_with_url_refused(tools, ctx, fake, db):
    _seen(ctx, _post("X1"))
    out = call(tools, "comment", post_id="X1", text="xem shopee.vn/abc")
    assert out.startswith("REFUSED") and _publishes(fake) == []
    assert _actions(db, "refused")[0].detail["tool"] == "comment"


def test_comment_on_system_persona_refused(tools, ctx, fake, db):
    db.add(Account(username="Bob"))
    db.flush()
    _seen(ctx, _post("X1", username="bob"))
    assert call(tools, "comment", post_id="X1", text="hay quá").startswith("REFUSED")
    _seen(ctx, _post("X2", username="ME"))
    assert call(tools, "comment", post_id="X2", text="hay quá").startswith("REFUSED")
    assert _publishes(fake) == []


def test_comment_twice_refused(tools, ctx, fake, clock):
    _seen(ctx, _post("X1"))
    assert call(tools, "comment", post_id="X1", text="hay quá").startswith("OK")
    clock.advance(minutes=30)
    assert call(tools, "comment", post_id="X1", text="lại hay").startswith("REFUSED")
    assert len(_publishes(fake)) == 1


def test_comment_requires_seen_post(tools, fake):
    out = call(tools, "comment", post_id="X9", text="hay quá")
    assert out.startswith("REFUSED") and "đọc bài trước" in out
    assert _publishes(fake) == []


def test_comment_sensitive_refused(tools, ctx, fake, db):
    _seen(ctx, _post("X1"))
    assert call(tools, "comment", post_id="X1", text="chuyện CHINH TRI").startswith("REFUSED")
    assert _publishes(fake) == [] and db.scalars(select(ApprovalItem)).all() == []


def test_comment_ok_records_action_and_interaction(tools, ctx, fake, db):
    _seen(ctx, _post("X1", text="bài của lan"))
    out = call(tools, "comment", post_id="X1", text="hay quá")
    assert out == "OK: đã đăng P1"
    assert fake.calls[-1][:3] == ("reply", "X1", "hay quá")
    a = _actions(db, "comment")[0]
    assert a.result_post_id == "P1" and a.counterpart_username == "lan" and a.target_post_id == "X1"
    i = db.scalars(select(Interaction)).one()
    assert i.their_text == "bài của lan" and i.our_text == "hay quá"


# --- reply ---

def test_reply_requires_inbox(tools, ctx, fake):
    _seen(ctx, _post("T1"))
    out = call(tools, "reply", post_id="T1", text="cảm ơn")
    assert out.startswith("REFUSED") and "check_inbox" in out
    assert _publishes(fake) == []


def _inbox(ctx, post):
    _seen(ctx, post)
    ctx.inbox_ids.add(post.id)


def test_reply_with_url_queued(tools, ctx, fake, db):
    _inbox(ctx, _post("T1"))
    out = call(tools, "reply", post_id="T1", text="link nè https://s.shopee.vn/x")
    assert out.startswith("QUEUED") and _publishes(fake) == []
    item = db.scalars(select(ApprovalItem)).one()
    assert item.reason == "affiliate" and item.kind == "reply" and item.target_post_id == "T1"


def test_reply_needs_review_queued(tools, ctx, fake, db):
    _inbox(ctx, _post("T1"))
    out = call(tools, "reply", post_id="T1", text="để mình xem", needs_review=True, note="khó")
    assert out.startswith("QUEUED") and _publishes(fake) == []
    item = db.scalars(select(ApprovalItem)).one()
    assert item.reason == "agent_flag" and item.agent_note == "khó"


def test_reply_ok_records_interaction(tools, ctx, fake, db):
    _inbox(ctx, _post("T1", text="bạn ơi"))
    assert call(tools, "reply", post_id="T1", text="dạ") == "OK: đã đăng P1"
    assert fake.calls[-1][:3] == ("reply", "T1", "dạ")
    i = db.scalars(select(Interaction)).one()
    assert (i.counterpart_username, i.their_text, i.our_post_id) == ("lan", "bạn ơi", "P1")
    assert _actions(db, "reply")[0].result_post_id == "P1"


# --- publish_post ---

def test_publish_ok(tools, fake, db):
    assert call(tools, "publish_post", text="sáng nay trời đẹp") == "OK: đã đăng P1"
    assert fake.calls[-1] == ("publish_text", "sáng nay trời đẹp", None)
    assert _actions(db, "post")[0].detail.get("affiliate") is False


def test_publish_sensitive_queued(tools, fake, db):
    out = call(tools, "publish_post", text="bàn chuyện chính trị")
    assert out.startswith("QUEUED") and _publishes(fake) == []
    assert db.scalars(select(ApprovalItem)).one().reason == "sensitive"


def test_publish_with_product_queued(tools, fake, db, persona):
    prod = _product(db, persona)
    out = call(tools, "publish_post", text="em này xài ổn", product_id=prod.id)
    assert out.startswith("QUEUED") and _publishes(fake) == []
    item = db.scalars(select(ApprovalItem)).one()
    assert item.reason == "affiliate" and item.product_id == prod.id


def test_publish_product_not_assigned_refused(tools, fake, db):
    prod = _product(db)
    out = call(tools, "publish_post", text="x", product_id=prod.id)
    assert out.startswith("REFUSED") and _publishes(fake) == []
    assert db.scalars(select(ApprovalItem)).all() == []


def test_publish_affiliate_ratio_refused(tools, db, persona):
    prod = _product(db, persona)
    memory.record_action(db, persona.id, "post", now=NOW - timedelta(days=1), detail={"affiliate": True})
    out = call(tools, "publish_post", text="xem www.shop.com")
    assert out.startswith("REFUSED") and "affiliate" in out
    out = call(tools, "publish_post", text="em này", product_id=prod.id)
    assert out.startswith("REFUSED") and "affiliate" in out


def test_publish_product_cooldown_refused(tools, db, persona):
    prod = _product(db, persona)
    memory.record_action(db, persona.id, "post", now=NOW - timedelta(days=3), product_id=prod.id)
    for i in range(5):
        memory.record_action(db, persona.id, "post", now=NOW - timedelta(days=2, minutes=i))
    out = call(tools, "publish_post", text="em này", product_id=prod.id)
    assert out.startswith("REFUSED") and "ngày" in out


# --- guard chung ---

def test_budget_exhausted_refused(db, fake, clock):
    p = make_persona(db, "b1", daily_posts=[1, 1])
    ctx = ToolContext(persona_id=p.id, gap_minutes=10, rng=random.Random(1), now=clock.now,
                      session_factory=lambda: nullcontext(db),
                      service_factory=lambda s: PublisherService(s, publisher_factory=lambda a: fake, now=clock.now))
    tools = {t.name: t for t in build_persona_tools(ctx)}
    memory.record_action(db, p.id, "post", now=NOW - timedelta(hours=1))
    out = call(tools, "publish_post", text="nữa")
    assert out == "REFUSED: hết lượt post hôm nay"


def test_queued_counts_toward_budget(db, fake, clock):
    p = make_persona(db, "b2", daily_posts=[1, 1], sensitive_topics=["chính trị"])
    ctx = ToolContext(persona_id=p.id, gap_minutes=10, rng=random.Random(1), now=clock.now,
                      session_factory=lambda: nullcontext(db),
                      service_factory=lambda s: PublisherService(s, publisher_factory=lambda a: fake, now=clock.now))
    tools = {t.name: t for t in build_persona_tools(ctx)}
    assert call(tools, "publish_post", text="chính trị").startswith("QUEUED")
    clock.advance(minutes=30)
    assert call(tools, "publish_post", text="bài thường") == "REFUSED: hết lượt post hôm nay"


def test_gap_refused(tools, db, persona, fake):
    memory.record_action(db, persona.id, "comment", now=NOW - timedelta(minutes=5))
    out = call(tools, "publish_post", text="x")
    assert out == "REFUSED: cần chờ thêm 5 phút sau hành động trước"
    assert _publishes(fake) == []


def test_outside_active_hours_refused(tools, clock, fake):
    clock.dt = datetime(2026, 11, 19, 20, tzinfo=timezone.utc)  # 03:00 VN
    assert call(tools, "publish_post", text="x") == "REFUSED: ngoài giờ thức"
    assert _publishes(fake) == []


def test_paused_refused(tools, db, persona, fake):
    memory.pause_persona(db, persona, "test")
    assert call(tools, "publish_post", text="x") == "REFUSED: nhân vật đang tạm dừng"
    assert call(tools, "update_self_notes", notes="y").startswith("REFUSED")
    assert _publishes(fake) == []


# --- self notes ---

def test_update_self_notes_too_long(tools, db, persona):
    persona.self_notes_max_chars = 5
    out = call(tools, "update_self_notes", notes="123456")
    assert out.startswith("REFUSED") and persona.self_notes == ""


def test_update_self_notes_limit_3_per_day(tools, persona):
    for i in range(3):
        assert call(tools, "update_self_notes", notes=f"n{i}").startswith("OK")
    assert call(tools, "update_self_notes", notes="n3").startswith("REFUSED")
    assert persona.self_notes == "n2"


# --- lỗi publisher ---

def test_publisher_error_tracked(tools, ctx, fake):
    fake.raise_on["publish_text"] = RateLimited("x")
    out = call(tools, "publish_post", text="bình thường")
    assert out.startswith("ERROR (RateLimited)")
    assert ctx.api_error_streak == 1 and len(ctx.publisher_errors) == 1
    del fake.raise_on["publish_text"]
    assert call(tools, "publish_post", text="lại").startswith("OK")
    assert ctx.api_error_streak == 0


# --- đọc ---

def test_fetch_inbox_filters_handled_and_self(ctx, fake, db, persona):
    fake.pages["get_my_posts"] = [_post("M1", "me"), _post("M2", "me")]
    fake.pages["get_replies:M1"] = [_post("R1", "lan"), _post("R2", "me")]
    fake.pages["get_replies:M2"] = [_post("R3", "hoa")]
    fake.pages["get_mentions"] = [_post("N1", "khoa")]
    memory.record_interaction(db, persona.id, counterpart_username="hoa", their_post_id="R3", their_text="",
                              our_post_id="O", our_text="", now=NOW)
    got = fetch_inbox(ctx)
    assert sorted(p.id for p in got) == ["N1", "R1"]
    assert ctx.inbox_ids == {"N1", "R1"} and set(ctx.seen_posts) >= {"N1", "R1"}
    assert ("get_my_posts", 5, None) in fake.calls


def test_check_inbox_and_read_tools_return_json(tools, ctx, fake):
    fake.pages["get_mentions"] = [_post("N1", "khoa", "chào")]
    data = json.loads(call(tools, "check_inbox"))
    assert data[0]["id"] == "N1" and data[0]["username"] == "khoa"
    fake.pages["search"] = [_post("S1")]
    call(tools, "search_posts", keyword="cà phê")
    fake.pages["get_conversation:S1"] = [_post("C1")]
    call(tools, "read_thread", post_id="S1")
    assert {"S1", "C1"} <= set(ctx.seen_posts)


def test_get_status_and_products(tools, db, persona):
    _product(db, persona, "áo")
    status = json.loads(call(tools, "get_status"))
    assert set(status) == {"local_time", "remaining", "pending_approvals", "wait_minutes"}
    assert status["pending_approvals"] == 0
    prods = json.loads(call(tools, "list_my_products"))
    assert prods[0]["name"] == "áo" and prods[0]["last_mentioned_at"] is None


def test_skip_ends(tools, ctx):
    assert call(tools, "skip", reason="mệt") == "OK"
    assert ctx.ended is True


def test_comment_on_inbox_item_refused(tools, ctx, fake):
    _inbox(ctx, _post("R1", text="trả lời bài của bạn"))
    out = call(tools, "comment", post_id="R1", text="hay quá")
    assert out.startswith("REFUSED") and "reply" in out
    assert _publishes(fake) == []
