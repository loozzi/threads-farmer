"""Guard cứng chống spam: URL, chủ đề nhạy cảm, tỷ lệ affiliate, cooldown, khoảng cách."""
import re
import unicodedata
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import Account, AgentAction, ApprovalItem, Persona
from src.persona_agent.timeutil import as_utc

from src.persona_agent.budget import PUBLIC_KINDS  # noqa: E402

_TLDS = ("com", "vn", "net", "org", "io", "co", "me", "ly", "shop", "store", "link",
         "app", "xyz", "info", "biz", "site", "online")
_URL_RE = re.compile(
    r"(https?://\S+|www\.\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:" + "|".join(_TLDS) + r")\b(?:/\S*)?)",
    re.IGNORECASE,
)


def contains_url(text: str) -> bool:
    return bool(_URL_RE.search(text or ""))


def normalize(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def match_sensitive(text: str, topics: list[str]) -> str | None:
    """Trả topic đầu tiên khớp (chuỗi con sau khi bỏ dấu).

    Bỏ dấu nên chấp nhận false positive (vd "dang dở" khớp "đảng") — an toàn hơn bỏ sót,
    vì kết quả chỉ là đưa vào hàng duyệt.
    """
    norm = normalize(text)
    for topic in topics or []:
        key = normalize(topic).strip()
        if key and key in norm:
            return topic
    return None


def is_affiliate_action(a: AgentAction) -> bool:
    return a.product_id is not None or bool((a.detail or {}).get("affiliate"))


def affiliate_ratio_ok(db: Session, persona: Persona) -> bool:
    recent = db.scalars(
        select(AgentAction)
        .where(AgentAction.persona_id == persona.id, AgentAction.kind == "post")
        .order_by(AgentAction.created_at.desc(), AgentAction.id.desc())
        .limit(persona.affiliate_window)
    ).all()
    count = sum(1 for a in recent if is_affiliate_action(a))
    count += len(db.scalars(
        select(ApprovalItem.id).where(
            ApprovalItem.persona_id == persona.id, ApprovalItem.kind == "post",
            ApprovalItem.reason == "affiliate", ApprovalItem.status == "pending",
        )
    ).all())
    return count < persona.affiliate_max_in_window


def product_cooldown_ok(db: Session, persona: Persona, product_id: int, now: datetime) -> bool:
    since = as_utc(now) - timedelta(days=persona.product_cooldown_days)
    action = db.scalars(
        select(AgentAction.id).where(
            AgentAction.persona_id == persona.id, AgentAction.product_id == product_id,
            AgentAction.kind.in_(("post", "reply")), AgentAction.created_at >= since,
        ).limit(1)
    ).first()
    if action is not None:
        return False
    item = db.scalars(
        select(ApprovalItem.id).where(
            ApprovalItem.persona_id == persona.id, ApprovalItem.product_id == product_id,
            ApprovalItem.status.in_(("pending", "approved")), ApprovalItem.created_at >= since,
        ).limit(1)
    ).first()
    return item is None


def gap_ok(db: Session, persona: Persona, now: datetime, gap_minutes: float) -> tuple[bool, float]:
    last = db.scalars(
        select(AgentAction.created_at)
        .where(AgentAction.persona_id == persona.id, AgentAction.kind.in_(PUBLIC_KINDS))
        .order_by(AgentAction.created_at.desc())
        .limit(1)
    ).first()
    if last is None:
        return True, 0.0
    elapsed = (as_utc(now) - as_utc(last)).total_seconds() / 60
    if elapsed >= gap_minutes:
        return True, 0.0
    return False, round(gap_minutes - elapsed, 2)


def system_usernames(db: Session) -> set[str]:
    return {u.lower() for u in db.scalars(select(Account.username)).all() if u}


def already_commented(db: Session, persona_id: int, post_id: str) -> bool:
    return db.scalars(
        select(AgentAction.id).where(
            AgentAction.persona_id == persona_id, AgentAction.target_post_id == post_id,
            AgentAction.kind.in_(("comment", "reply")),
        ).limit(1)
    ).first() is not None
