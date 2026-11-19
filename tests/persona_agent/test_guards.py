from datetime import datetime, timedelta, timezone

import pytest

from src.models import Account, AgentAction, ApprovalItem, Product
from src.persona_agent import guards
from tests.persona_agent.fakes import FixedClock, make_persona

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)  # 12:00 giờ VN


@pytest.mark.parametrize("text", [
    "https://a.b", "xem www.shop.com", "shopee.vn/abc", "tiki.vn", "bit.ly/x1", "s.shopee.vn/AbC",
    "http://x.y/z",
])
def test_contains_url_true(text):
    assert guards.contains_url(text)


@pytest.mark.parametrize("text", ["giá 3.5tr", "v.v. và", "ok.thanks", "9.9 sale", "chào bạn"])
def test_contains_url_false(text):
    assert not guards.contains_url(text)


def test_match_sensitive_diacritics():
    topics = ["chính trị", "đảng"]
    assert guards.match_sensitive("CHINH TRI hôm nay", topics) == "chính trị"
    assert guards.match_sensitive("Đảng viên", topics) == "đảng"
    assert guards.match_sensitive("bàn chuyện dang dở", topics) == "đảng"
    assert guards.match_sensitive("ăn sáng", topics) is None
    assert guards.match_sensitive("gì cũng được", []) is None


def _action(db, persona, kind, minutes_ago, **kw):
    a = AgentAction(persona_id=persona.id, kind=kind, created_at=NOW - timedelta(minutes=minutes_ago), **kw)
    db.add(a)
    db.flush()
    return a


def _product(db, name="sp"):
    p = Product(name=name, price=1, commission_rate=0.1, product_url="https://shopee.vn/x")
    db.add(p)
    db.flush()
    return p


def test_affiliate_ratio_blocks_when_one_in_window(db):
    p = make_persona(db)
    prod = _product(db)
    for i in range(4):
        _action(db, p, "post", 100 + i)
    _action(db, p, "post", 99, product_id=prod.id)
    assert guards.affiliate_ratio_ok(db, p) is False
    for i in range(5):
        _action(db, p, "post", 10 + i)
    assert guards.affiliate_ratio_ok(db, p) is True


def test_affiliate_ratio_counts_detail_flag(db):
    p = make_persona(db)
    _action(db, p, "post", 10, detail={"affiliate": True})
    assert guards.affiliate_ratio_ok(db, p) is False


def test_affiliate_ratio_counts_pending_queue(db):
    p = make_persona(db)
    db.add(ApprovalItem(persona_id=p.id, kind="post", text="x", reason="affiliate",
                        status="pending", expires_at=NOW + timedelta(hours=48)))
    db.flush()
    assert guards.affiliate_ratio_ok(db, p) is False


def test_product_cooldown(db):
    p = make_persona(db)
    p1, p2 = _product(db, "a"), _product(db, "b")
    a = _action(db, p, "post", 6 * 24 * 60, product_id=p1.id)
    assert guards.product_cooldown_ok(db, p, p1.id, NOW) is False
    assert guards.product_cooldown_ok(db, p, p2.id, NOW) is True
    a.created_at = NOW - timedelta(days=8)
    db.flush()
    assert guards.product_cooldown_ok(db, p, p1.id, NOW) is True


def test_product_cooldown_counts_pending_approval(db):
    p = make_persona(db)
    prod = _product(db)
    db.add(ApprovalItem(persona_id=p.id, kind="post", text="x", reason="affiliate", product_id=prod.id,
                        status="pending", expires_at=NOW + timedelta(hours=48), created_at=NOW))
    db.flush()
    assert guards.product_cooldown_ok(db, p, prod.id, NOW) is False


def test_gap_ok(db):
    p = make_persona(db)
    _action(db, p, "queued", 1)
    _action(db, p, "comment", 5)
    assert guards.gap_ok(db, p, NOW, 10) == (False, 5.0)
    assert guards.gap_ok(db, p, NOW, 4) == (True, 0.0)


def test_gap_ok_no_actions(db):
    p = make_persona(db)
    assert guards.gap_ok(db, p, NOW, 30) == (True, 0.0)


def test_system_usernames_lowercase(db):
    make_persona(db, "Bob")
    db.add(Account(username="Alice"))
    db.flush()
    assert guards.system_usernames(db) == {"bob", "alice"}


def test_already_commented(db):
    p = make_persona(db)
    _action(db, p, "comment", 5, target_post_id="X1")
    assert guards.already_commented(db, p.id, "X1")
    assert not guards.already_commented(db, p.id, "X2")
