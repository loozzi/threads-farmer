"""Bộ nhớ persona: nhật ký hành động, tương tác, self_notes, pause."""
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models import AgentAction, ApprovalItem, Interaction, Persona, PersonaNotesHistory
from src.persona_agent.timeutil import as_utc, local_day_bounds


def record_action(db: Session, persona_id: int, kind: str, *, now: datetime, **fields) -> AgentAction:
    fields.setdefault("detail", {})
    a = AgentAction(persona_id=persona_id, kind=kind, created_at=as_utc(now), **fields)
    db.add(a)
    db.flush()
    return a


def record_interaction(db: Session, persona_id: int, *, counterpart_username, their_post_id, their_text,
                       our_post_id, our_text, now: datetime) -> Interaction:
    i = Interaction(persona_id=persona_id, counterpart_username=counterpart_username,
                    their_post_id=their_post_id, their_text=their_text, our_post_id=our_post_id,
                    our_text=our_text, created_at=as_utc(now))
    db.add(i)
    db.flush()
    return i


def recall(db: Session, persona_id: int, username: str, limit: int = 10) -> list[Interaction]:
    return list(db.scalars(
        select(Interaction)
        .where(Interaction.persona_id == persona_id,
               func.lower(Interaction.counterpart_username) == (username or "").lower())
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .limit(limit)
    ).all())


def handled_post_ids(db: Session, persona_id: int, ids: Iterable[str]) -> set[str]:
    ids = [i for i in ids if i]
    if not ids:
        return set()
    seen = set(db.scalars(select(Interaction.their_post_id).where(
        Interaction.persona_id == persona_id, Interaction.their_post_id.in_(ids))).all())
    seen |= set(db.scalars(select(ApprovalItem.target_post_id).where(
        ApprovalItem.persona_id == persona_id, ApprovalItem.status == "pending",
        ApprovalItem.target_post_id.in_(ids))).all())
    return seen


def notes_changes_today(db: Session, persona: Persona, now: datetime) -> int:
    start, end = local_day_bounds(now, persona.timezone)
    return db.scalar(select(func.count(AgentAction.id)).where(
        AgentAction.persona_id == persona.id, AgentAction.kind == "notes",
        AgentAction.created_at >= start, AgentAction.created_at < end)) or 0


def set_self_notes(db: Session, persona: Persona, notes: str, source: str, now: datetime) -> None:
    """Lưu bản *trước khi đổi* vào lịch sử rồi ghi đè."""
    db.add(PersonaNotesHistory(persona_id=persona.id, notes=persona.self_notes or "", source=source,
                               created_at=as_utc(now)))
    persona.self_notes = notes
    db.flush()


def revert_self_notes(db: Session, persona: Persona, history_id: int, now: datetime) -> None:
    h = db.get(PersonaNotesHistory, history_id)
    if h is None or h.persona_id != persona.id:
        raise LookupError(f"history {history_id} không thuộc persona {persona.id}")
    set_self_notes(db, persona, h.notes, "revert", now)


def pause_persona(db: Session, persona: Persona, reason: str) -> None:
    persona.paused = True
    persona.pause_reason = reason
    db.flush()


def resume_persona(db: Session, persona: Persona) -> None:
    persona.paused = False
    persona.pause_reason = None
    db.flush()
