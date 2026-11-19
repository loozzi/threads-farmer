"""Hàng chờ duyệt: bài affiliate / nhạy cảm chờ người quyết trước khi đăng."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import AgentAction, ApprovalItem, Persona
from src.persona_agent import memory
from src.persona_agent.timeutil import as_utc
from src.publisher.base import PublisherError
from src.publisher.service import PublisherService

EXPIRY = {"post": timedelta(hours=48), "reply": timedelta(hours=12)}


class ApprovalError(Exception):
    pass


class ApprovalNotFound(ApprovalError):
    pass


class ApprovalNotPending(ApprovalError):
    pass


@dataclass
class DecisionResult:
    item: ApprovalItem
    error: str | None = None


class ApprovalService:
    """Người duyệt bỏ qua guard gap/giờ thức/ngân sách — người đã quyết."""

    def __init__(self, db: Session, service: PublisherService, now: Callable[[], datetime]):
        self.db = db
        self.service = service
        self.now = now

    def _get(self, item_id: int) -> ApprovalItem:
        # FOR UPDATE: API và Telegram duyệt cùng lúc thì một bên chờ rồi thấy status != pending
        item = self.db.get(ApprovalItem, item_id, with_for_update=True)
        if item is None:
            raise ApprovalNotFound(f"approval {item_id} không tồn tại")
        return item

    def _pending(self, item_id: int) -> ApprovalItem:
        item = self._get(item_id)
        if item.status != "pending":
            raise ApprovalNotPending(f"approval {item_id} đang ở trạng thái {item.status}")
        if as_utc(item.expires_at) <= as_utc(self.now()):
            item.status = "expired"
            self.db.flush()
            raise ApprovalNotPending(f"approval {item_id} đã hết hạn")
        return item

    def enqueue(self, persona: Persona, *, kind: str, text: str, reason: str, target_post_id=None,
                product_id=None, agent_note=None, counterpart_username=None, their_text=None) -> ApprovalItem:
        now = as_utc(self.now())
        item = ApprovalItem(persona_id=persona.id, kind=kind, text=text, reason=reason,
                            target_post_id=target_post_id, product_id=product_id, agent_note=agent_note,
                            status="pending", expires_at=now + EXPIRY[kind], created_at=now)
        self.db.add(item)
        self.db.flush()
        memory.record_action(self.db, persona.id, "queued", now=now, target_post_id=target_post_id,
                             counterpart_username=counterpart_username, text=text, product_id=product_id,
                             detail={"queue_kind": kind, "approval_id": item.id, "reason": reason,
                                     "affiliate": reason == "affiliate",
                                     "counterpart_username": counterpart_username, "their_text": their_text})
        return item

    def set_edit(self, item_id: int, text: str) -> ApprovalItem:
        item = self._pending(item_id)
        item.edited_text = text
        self.db.flush()
        return item

    def _queued_detail(self, item: ApprovalItem) -> dict:
        for a in self.db.scalars(select(AgentAction).where(
                AgentAction.persona_id == item.persona_id, AgentAction.kind == "queued")).all():
            if (a.detail or {}).get("approval_id") == item.id:
                return a.detail
        return {}

    def approve(self, item_id: int, edited_text: str | None = None) -> DecisionResult:
        item = self._pending(item_id)
        text = edited_text or item.edited_text or item.text
        account_id = self.db.get(Persona, item.persona_id).account_id
        try:
            if item.kind == "reply":
                published = self.service.reply(account_id, item.target_post_id, text)
            else:
                published = self.service.publish(account_id, text=text)
        except PublisherError as e:
            item.status = "failed"
            item.error = f"{type(e).__name__}: {e}"
            item.decided_at = as_utc(self.now())
            self.db.flush()
            return DecisionResult(item=item, error=item.error)

        now = as_utc(self.now())
        item.status = "approved"
        item.result_post_id = published.id
        item.decided_at = now
        if edited_text:
            item.edited_text = edited_text
        queued = self._queued_detail(item)
        memory.record_action(self.db, item.persona_id, item.kind, now=now, target_post_id=item.target_post_id,
                             counterpart_username=queued.get("counterpart_username"), text=text,
                             product_id=item.product_id, result_post_id=published.id,
                             detail={"from_queue": item.id, "affiliate": item.reason == "affiliate"})
        if item.kind == "reply":
            memory.record_interaction(self.db, item.persona_id,
                                      counterpart_username=queued.get("counterpart_username"),
                                      their_post_id=item.target_post_id, their_text=queued.get("their_text"),
                                      our_post_id=published.id, our_text=text, now=now)
        self.db.flush()
        return DecisionResult(item=item)

    def reject(self, item_id: int) -> ApprovalItem:
        item = self._pending(item_id)
        item.status = "rejected"
        item.decided_at = as_utc(self.now())
        self.db.flush()
        return item

    def expire_due(self) -> list[ApprovalItem]:
        now = as_utc(self.now())
        due = [i for i in self.db.scalars(select(ApprovalItem).where(ApprovalItem.status == "pending")).all()
               if as_utc(i.expires_at) <= now]
        for i in due:
            i.status = "expired"
        self.db.flush()
        return due

    def list(self, status: str | None = "pending", persona_id: int | None = None) -> list[ApprovalItem]:
        q = select(ApprovalItem).order_by(ApprovalItem.created_at, ApprovalItem.id)
        if status is not None:
            q = q.where(ApprovalItem.status == status)
        if persona_id is not None:
            q = q.where(ApprovalItem.persona_id == persona_id)
        return list(self.db.scalars(q).all())
