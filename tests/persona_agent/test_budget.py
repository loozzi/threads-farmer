import random
from datetime import datetime, timedelta, timezone

from src.models import AgentAction
from src.persona_agent import budget
from tests.persona_agent.fakes import FixedClock, make_persona

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


def test_get_budget_draws_once(db):
    p = make_persona(db)
    clock = FixedClock(NOW)
    b1 = budget.get_budget(db, p, clock.now(), random.Random(1))
    b2 = budget.get_budget(db, p, clock.now(), random.Random(99))
    assert b1.id == b2.id
    assert 1 <= b1.posts <= 3 and 5 <= b1.replies <= 20 and 5 <= b1.comments <= 15
    clock.advance(days=1)
    b3 = budget.get_budget(db, p, clock.now(), random.Random(1))
    assert b3.id != b1.id


def test_used_today_counts_queued_not_double(db):
    p = make_persona(db)
    db.add_all([
        AgentAction(persona_id=p.id, kind="post", created_at=NOW),
        AgentAction(persona_id=p.id, kind="queued", detail={"queue_kind": "reply"}, created_at=NOW),
        AgentAction(persona_id=p.id, kind="reply", detail={"from_queue": 7}, created_at=NOW),
        AgentAction(persona_id=p.id, kind="refused", created_at=NOW),
    ])
    db.flush()
    assert budget.used_today(db, p, NOW) == {"post": 1, "reply": 1, "comment": 0}


def test_used_today_timezone_boundary(db):
    p = make_persona(db)
    db.add(AgentAction(persona_id=p.id, kind="post", created_at=datetime(2026, 11, 19, 16, 30, tzinfo=timezone.utc)))
    db.flush()
    assert budget.used_today(db, p, datetime(2026, 11, 19, 16, 50, tzinfo=timezone.utc))["post"] == 1
    assert budget.used_today(db, p, datetime(2026, 11, 19, 17, 10, tzinfo=timezone.utc))["post"] == 0


def test_remaining_never_negative(db):
    p = make_persona(db, daily_posts=[1, 1])
    db.add_all([AgentAction(persona_id=p.id, kind="post", created_at=NOW) for _ in range(3)])
    db.flush()
    rem = budget.remaining(db, p, NOW, random.Random(1))
    assert rem["post"] == 0
    assert rem["reply"] >= 5
