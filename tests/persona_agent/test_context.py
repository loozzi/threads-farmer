import random
from datetime import datetime, timedelta, timezone

from src.models import ApprovalItem
from src.persona_agent import memory
from src.persona_agent.context import build_system_prompt, build_wake_message
from tests.persona_agent.fakes import make_persona

NOW = datetime(2026, 11, 19, 3, tzinfo=timezone.utc)


def test_system_prompt_contains_layers(db):
    p = make_persona(db, core_prompt="Tôi là Mai, mê cà phê", self_notes="hay dậy sớm",
                     niche_keywords=["cà phê", "sách"])
    s = build_system_prompt(p)
    assert "Tôi là Mai, mê cà phê" in s and "hay dậy sớm" in s and "cà phê, sách" in s
    assert "lớp gốc thắng" in s


def _item(db, p, status, decided_at, **kw):
    i = ApprovalItem(persona_id=p.id, kind="post", text=kw.pop("text", "gốc"), reason="affiliate",
                     status=status, decided_at=decided_at, expires_at=NOW + timedelta(hours=48), **kw)
    db.add(i)
    db.flush()
    return i


def test_wake_message_reports_decisions(db):
    p = make_persona(db)
    memory.record_action(db, p.id, "wake", now=NOW - timedelta(hours=1))
    _item(db, p, "approved", NOW - timedelta(minutes=30), text="bản AI", edited_text="bản người sửa")
    _item(db, p, "rejected", NOW - timedelta(minutes=20), text="bị loại")
    _item(db, p, "approved", NOW - timedelta(hours=2), text="cũ lắm rồi")
    memory.record_action(db, p.id, "post", now=NOW - timedelta(hours=3), text="bài hôm qua của tôi")
    msg = build_wake_message(db, p, NOW, inbox_count=None, reflect=False, rng=random.Random(1))
    assert "bản người sửa" in msg and "bị loại" in msg and "rejected" in msg
    assert "cũ lắm rồi" not in msg
    assert "bài hôm qua của tôi" in msg
    assert "?" in msg  # inbox không rõ


def test_wake_message_reflect_section(db):
    p = make_persona(db)
    plain = build_wake_message(db, p, NOW, inbox_count=2, reflect=False, rng=random.Random(1))
    reflect = build_wake_message(db, p, NOW, inbox_count=2, reflect=True, rng=random.Random(1))
    assert "update_self_notes" not in plain or len(reflect) > len(plain)
    assert "NHÌN LẠI" in reflect and "NHÌN LẠI" not in plain
