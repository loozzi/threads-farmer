from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from src.models import ApprovalItem, PersonaNotesHistory
from src.persona_agent import memory
from tests.persona_agent.fakes import make_persona

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


def _history(db, persona_id):
    return db.scalars(
        select(PersonaNotesHistory).where(PersonaNotesHistory.persona_id == persona_id)
        .order_by(PersonaNotesHistory.id)
    ).all()


def test_set_self_notes_keeps_previous(db):
    p = make_persona(db, self_notes="a")
    memory.set_self_notes(db, p, "b", "agent", NOW)
    assert p.self_notes == "b"
    h = _history(db, p.id)
    assert len(h) == 1 and h[0].notes == "a" and h[0].source == "agent"


def test_revert(db):
    p = make_persona(db, self_notes="a")
    memory.set_self_notes(db, p, "b", "agent", NOW)
    first = _history(db, p.id)[0]
    memory.revert_self_notes(db, p, first.id, NOW)
    assert p.self_notes == "a"
    latest = _history(db, p.id)[-1]
    assert latest.notes == "b" and latest.source == "revert"


def test_revert_foreign_history_raises(db):
    p1 = make_persona(db, "p1", self_notes="a")
    p2 = make_persona(db, "p2")
    memory.set_self_notes(db, p1, "b", "agent", NOW)
    h = _history(db, p1.id)[0]
    with pytest.raises(LookupError):
        memory.revert_self_notes(db, p2, h.id, NOW)


def test_recall_case_insensitive_newest_first(db):
    p = make_persona(db)
    memory.record_interaction(db, p.id, counterpart_username="Lan", their_post_id="T1", their_text="1",
                              our_post_id="O1", our_text="a", now=NOW - timedelta(hours=2))
    memory.record_interaction(db, p.id, counterpart_username="lan", their_post_id="T2", their_text="2",
                              our_post_id="O2", our_text="b", now=NOW)
    memory.record_interaction(db, p.id, counterpart_username="khac", their_post_id="T3", their_text="3",
                              our_post_id="O3", our_text="c", now=NOW)
    got = memory.recall(db, p.id, "LAN")
    assert [i.their_post_id for i in got] == ["T2", "T1"]


def test_handled_post_ids(db):
    p = make_persona(db)
    memory.record_interaction(db, p.id, counterpart_username="x", their_post_id="A", their_text="",
                              our_post_id="O", our_text="", now=NOW)
    db.add(ApprovalItem(persona_id=p.id, kind="reply", target_post_id="B", text="t", reason="sensitive",
                        status="pending", expires_at=NOW + timedelta(hours=48)))
    db.flush()
    assert memory.handled_post_ids(db, p.id, ["A", "B", "C"]) == {"A", "B"}


def test_record_action_and_notes_changes_today(db):
    p = make_persona(db)
    a = memory.record_action(db, p.id, "notes", now=NOW)
    assert a.detail == {} and a.id
    memory.record_action(db, p.id, "notes", now=NOW - timedelta(days=1))
    assert memory.notes_changes_today(db, p, NOW) == 1


def test_pause_resume(db):
    p = make_persona(db)
    memory.pause_persona(db, p, "auth hết hạn")
    assert p.paused and p.pause_reason == "auth hết hạn"
    memory.resume_persona(db, p)
    assert not p.paused and p.pause_reason is None
