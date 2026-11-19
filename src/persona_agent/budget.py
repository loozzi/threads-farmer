"""Ngân sách hành động mỗi ngày (theo ngày địa phương của persona)."""
import random
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import AgentAction, DailyBudget, Persona
from src.persona_agent.timeutil import local_day_bounds, local_now

PUBLIC_KINDS = ("post", "reply", "comment")
_FIELD = {"post": "posts", "reply": "replies", "comment": "comments"}
_RANGE = {"post": "daily_posts", "reply": "daily_replies", "comment": "daily_comments"}


def get_budget(db: Session, persona: Persona, now: datetime, rng: random.Random) -> DailyBudget:
    day = local_now(now, persona.timezone).date()
    row = db.scalars(
        select(DailyBudget).where(DailyBudget.persona_id == persona.id, DailyBudget.date == day)
    ).first()
    if row is None:
        values = {_FIELD[k]: rng.randint(*getattr(persona, _RANGE[k])) for k in PUBLIC_KINDS}
        row = DailyBudget(persona_id=persona.id, date=day, **values)
        db.add(row)
        db.flush()
    return row


def used_today(db: Session, persona: Persona, now: datetime) -> dict[str, int]:
    start, end = local_day_bounds(now, persona.timezone)
    actions = db.scalars(
        select(AgentAction).where(
            AgentAction.persona_id == persona.id,
            AgentAction.created_at >= start, AgentAction.created_at < end,
        )
    ).all()
    used = dict.fromkeys(PUBLIC_KINDS, 0)
    for a in actions:
        detail = a.detail or {}
        if a.kind in PUBLIC_KINDS and not detail.get("from_queue"):
            used[a.kind] += 1
        elif a.kind == "queued" and detail.get("queue_kind") in used:
            used[detail["queue_kind"]] += 1
    return used


def remaining(db: Session, persona: Persona, now: datetime, rng: random.Random) -> dict[str, int]:
    b = get_budget(db, persona, now, rng)
    used = used_today(db, persona, now)
    return {k: max(0, getattr(b, _FIELD[k]) - used[k]) for k in PUBLIC_KINDS}
