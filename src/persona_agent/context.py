"""Dựng prompt hệ thống và tin nhắn "thức dậy" cho mỗi phiên của persona."""
import random
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.prompts.prompt_manager import load_prompt
from src.models import AgentAction, ApprovalItem, Persona
from src.persona_agent import budget
from src.persona_agent.timeutil import as_utc, local_now

RECENT_POSTS = 5
NO_PREVIOUS_WAKE_LOOKBACK = timedelta(hours=24)


def build_system_prompt(persona: Persona) -> str:
    return load_prompt("persona", "persona_system_prompt").format(
        core_prompt=persona.core_prompt.strip(),
        self_notes=(persona.self_notes or "").strip() or "(chưa có)",
        niche_keywords=", ".join(persona.niche_keywords or []) or "(tự do)",
    )


def _previous_wake_at(db: Session, persona_id: int, now: datetime) -> datetime | None:
    wakes = db.scalars(select(AgentAction).where(AgentAction.persona_id == persona_id,
                                                  AgentAction.kind == "wake")).all()
    times = [as_utc(w.created_at) for w in wakes if as_utc(w.created_at) < now]
    return max(times) if times else None


def _decisions(db: Session, persona_id: int, now: datetime) -> str:
    since = _previous_wake_at(db, persona_id, now) or now - NO_PREVIOUS_WAKE_LOOKBACK
    items = db.scalars(select(ApprovalItem).where(ApprovalItem.persona_id == persona_id,
                                                  ApprovalItem.decided_at.is_not(None))).all()
    items = sorted((i for i in items if since < as_utc(i.decided_at) <= now), key=lambda i: as_utc(i.decided_at))
    lines = []
    for i in items:
        line = f"- #{i.id} ({i.kind}) {i.status}: {i.text}"
        if i.edited_text and i.edited_text != i.text:
            line += f"\n  → người duyệt sửa thành: {i.edited_text}"
        lines.append(line)
    return "\n".join(lines) or "(không có)"


def _recent_posts(db: Session, persona_id: int) -> str:
    posts = db.scalars(select(AgentAction).where(AgentAction.persona_id == persona_id,
                                                 AgentAction.kind == "post")).all()
    posts = sorted(posts, key=lambda a: as_utc(a.created_at), reverse=True)[:RECENT_POSTS]
    return "\n".join(f"- {as_utc(a.created_at):%Y-%m-%d %H:%M} UTC: {a.text}" for a in posts) or "(chưa có)"


def build_wake_message(db: Session, persona: Persona, now: datetime, *, inbox_count: int | None,
                       reflect: bool, rng: random.Random) -> str:
    now = as_utc(now)
    left = budget.remaining(db, persona, now, rng)
    msg = load_prompt("persona", "persona_wake_prompt").format(
        local_time=f"{local_now(now, persona.timezone):%H:%M %A %d/%m/%Y}",
        remaining_post=left["post"], remaining_reply=left["reply"], remaining_comment=left["comment"],
        inbox_count="?" if inbox_count is None else inbox_count,
        decisions=_decisions(db, persona.id, now),
        recent_posts=_recent_posts(db, persona.id),
    )
    if reflect:
        msg += load_prompt("persona", "persona_reflect_prompt")
    return msg
