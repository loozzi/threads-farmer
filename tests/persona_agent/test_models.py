from datetime import time

import pytest
from sqlalchemy.exc import IntegrityError

from src.core.config import Settings
from src.models import Account, Persona, Product


def _acc(db, name="a"):
    acc = Account(username=name)
    db.add(acc)
    db.flush()
    return acc


def test_persona_defaults(db):
    acc = _acc(db)
    p = Persona(account_id=acc.id, core_prompt="x")
    db.add(p)
    db.flush()
    db.refresh(p)
    assert p.self_notes == ""
    assert p.self_notes_max_chars == 2000
    assert p.timezone == "Asia/Ho_Chi_Minh"
    assert p.active_from == time(7, 0)
    assert p.active_to == time(23, 0)
    assert (p.wake_min, p.wake_max) == (20, 90)
    assert (p.gap_min, p.gap_max) == (10, 45)
    assert p.daily_posts == [1, 3]
    assert p.daily_replies == [5, 20]
    assert p.daily_comments == [5, 15]
    assert p.affiliate_window == 5
    assert p.affiliate_max_in_window == 1
    assert p.product_cooldown_days == 7
    assert p.sensitive_topics == []
    assert p.niche_keywords == []
    assert p.max_steps == 15
    assert p.reflect_hour == 22
    assert p.llm_model is None
    assert p.paused is False
    assert p.account.username == "a"


def test_persona_account_unique(db):
    acc = _acc(db)
    db.add(Persona(account_id=acc.id, core_prompt="x"))
    db.flush()
    db.add(Persona(account_id=acc.id, core_prompt="y"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_persona_products_relationship(db):
    acc = _acc(db)
    prods = [Product(name=f"p{i}", price=1, commission_rate=0.1, product_url="u") for i in range(2)]
    p = Persona(account_id=acc.id, core_prompt="x", products=prods)
    db.add(p)
    db.flush()
    db.refresh(p)
    assert len(p.products) == 2


def test_settings_telegram_token_hidden():
    s = Settings(TELEGRAM_BOT_TOKEN="abc123", TELEGRAM_ADMIN_CHAT_IDS=[1, 2])
    assert "abc123" not in repr(s)
    assert s.TELEGRAM_BOT_TOKEN.get_secret_value() == "abc123"
    assert s.TELEGRAM_ADMIN_CHAT_IDS == [1, 2]
    assert s.PERSONA_LLM_MODEL == "gemini-advanced"
