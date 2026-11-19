"""Logic của bot duyệt bản nháp, tách khỏi python-telegram-bot để test được."""
import logging
import random
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timezone
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models import AgentAction, ApprovalItem, Account, Persona, Product
from src.persona_agent import budget, memory
from src.persona_agent.approvals import ApprovalError, ApprovalService

logger = logging.getLogger(__name__)

Buttons = list[tuple[str, str]]


class BotPort(Protocol):
    async def send(self, chat_id: int, text: str, buttons: Buttons | None = None) -> int: ...

    async def edit(self, chat_id: int, message_id: int, text: str, buttons: Buttons | None = None) -> None: ...


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _message_refs(item: ApprovalItem) -> list[tuple[int, int]]:
    refs = []
    for part in (item.telegram_message_id or "").split(","):
        if ":" in part:
            chat, msg = part.split(":", 1)
            refs.append((int(chat), int(msg)))
    return refs


def _status_line(item: ApprovalItem) -> str:
    return {
        "approved": f"✅ Đã đăng {item.result_post_id}",
        "failed": f"❌ Lỗi: {item.error}",
        "rejected": "🗑 Đã bỏ",
        "expired": "⌛ Hết hạn",
    }.get(item.status, item.status)


class BotLogic:
    def __init__(self, bot: BotPort, *, admin_chat_ids: list[int],
                 session_factory: Callable[[], AbstractContextManager[Session]],
                 approval_factory: Callable[[Session], ApprovalService],
                 now: Callable[[], datetime] = _utcnow, rng: random.Random | None = None):
        self.bot = bot
        self.admins = set(admin_chat_ids)
        self.session_factory = session_factory
        self.approval_factory = approval_factory
        self.now = now
        self.rng = rng or random.Random()
        self.editing: dict[int, int] = {}

    # ---- hiển thị ----
    def render(self, item: ApprovalItem, db: Session | None = None) -> tuple[str, Buttons]:
        with (self.session_factory() if db is None else _same(db)) as s:
            persona = s.get(Persona, item.persona_id)
            queued = next((a.detail for a in s.scalars(select(AgentAction).where(
                AgentAction.persona_id == item.persona_id, AgentAction.kind == "queued")).all()
                if (a.detail or {}).get("approval_id") == item.id), {}) or {}
            product = s.get(Product, item.product_id) if item.product_id else None
            lines = [f"📝 Bản nháp #{item.id} — {persona.account.username} ({item.kind})",
                     f"Lý do: {item.reason}"]
            if item.target_post_id:
                who = queued.get("counterpart_username")
                lines.append(f"Trả lời bài {item.target_post_id}" + (f" của @{who}" if who else ""))
                if queued.get("their_text"):
                    lines.append(f"» {queued['their_text']}")
            if product is not None:
                lines.append(f"Sản phẩm: {product.name}")
            lines.append("")
            lines.append(item.edited_text or item.text)
            if item.edited_text:
                lines.append("(đã sửa)")
            if item.agent_note:
                lines.append(f"\nGhi chú của agent: {item.agent_note}")
        buttons = [("✅ Duyệt", f"ap:{item.id}"), ("✏️ Sửa", f"ed:{item.id}"), ("🗑 Bỏ", f"rj:{item.id}")]
        return "\n".join(lines), buttons

    async def _finalize(self, item: ApprovalItem, status_line: str, db: Session) -> None:
        text, _ = self.render(item, db)
        for chat_id, msg_id in _message_refs(item):
            try:
                await self.bot.edit(chat_id, msg_id, f"{text}\n\n{status_line}", None)
            except Exception as e:  # noqa: BLE001 — sửa tin lỗi không được chặn quyết định
                logger.warning("Không sửa được tin Telegram: %s", type(e).__name__)
        item.telegram_finalized_at = self.now()
        db.flush()

    # ---- việc định kỳ ----
    async def push_pending(self) -> None:
        with self.session_factory() as db:
            items = [i for i in self.approval_factory(db).list("pending") if not i.telegram_message_id]
            for item in items:
                text, buttons = self.render(item, db)
                refs = []
                for chat_id in sorted(self.admins):
                    try:
                        refs.append(f"{chat_id}:{await self.bot.send(chat_id, text, buttons)}")
                    except Exception as e:  # noqa: BLE001
                        logger.warning("Không gửi được bản nháp tới Telegram: %s", type(e).__name__)
                if refs:
                    item.telegram_message_id = ",".join(refs)
                    db.flush()

    async def sync_decided(self) -> None:
        """Sửa tin Telegram của bản nháp đã được quyết ở nơi khác (REST API)."""
        with self.session_factory() as db:
            items = db.scalars(select(ApprovalItem).where(
                ApprovalItem.status != "pending", ApprovalItem.telegram_message_id.is_not(None),
                ApprovalItem.telegram_finalized_at.is_(None)).order_by(ApprovalItem.id)).all()
            for item in items:
                await self._finalize(item, _status_line(item), db)

    async def expire_job(self) -> None:
        with self.session_factory() as db:
            for item in self.approval_factory(db).expire_due():
                await self._finalize(item, _status_line(item), db)

    # ---- tương tác ----
    async def on_callback(self, chat_id: int, data: str) -> str:
        if chat_id not in self.admins:
            return "Không có quyền"
        action, _, raw_id = data.partition(":")
        try:
            item_id = int(raw_id)
        except ValueError:
            return "Bản nháp không còn chờ duyệt"
        with self.session_factory() as db:
            approvals = self.approval_factory(db)
            try:
                if action == "ap":
                    res = approvals.approve(item_id)
                    line = _status_line(res.item)
                    await self._finalize(res.item, line, db)
                    return line
                if action == "rj":
                    item = approvals.reject(item_id)
                    line = _status_line(item)
                    await self._finalize(item, line, db)
                    return line
                if action == "ed":
                    approvals._pending(item_id)
                    self.editing[chat_id] = item_id
                    return f"Gửi nội dung mới cho bản nháp #{item_id}"
            except ApprovalError:
                return "Bản nháp không còn chờ duyệt"
        return "Không rõ thao tác"

    async def on_text(self, chat_id: int, text: str) -> str | None:
        if chat_id not in self.admins or chat_id not in self.editing:
            return None
        item_id = self.editing.pop(chat_id)
        with self.session_factory() as db:
            try:
                item = self.approval_factory(db).set_edit(item_id, text.strip())
            except ApprovalError:
                return "Bản nháp không còn chờ duyệt"
            body, buttons = self.render(item, db)
        await self.bot.send(chat_id, body, buttons)
        return "Đã lưu bản sửa, bấm Duyệt để đăng"

    async def on_command(self, chat_id: int, command: str, args: list[str]) -> str:
        if chat_id not in self.admins:
            return "Không có quyền"
        with self.session_factory() as db:
            if command == "status":
                return self._status(db)
            if command in ("pause", "resume"):
                persona = self._find(db, args[0]) if args else None
                if persona is None:
                    return "Không tìm thấy nhân vật"
                if command == "pause":
                    memory.pause_persona(db, persona, "tạm dừng qua Telegram")
                    return f"⏸ Đã tạm dừng {persona.account.username}"
                memory.resume_persona(db, persona)
                return f"▶️ Đã chạy lại {persona.account.username}"
        return "Lệnh không hỗ trợ"

    def _find(self, db: Session, username: str) -> Persona | None:
        return db.scalars(select(Persona).join(Account, Persona.account_id == Account.id)
                          .where(func.lower(Account.username) == username.lstrip("@").lower())).first()

    def _status(self, db: Session) -> str:
        now = self.now()
        pending: dict[int, int] = {}
        for i in db.scalars(select(ApprovalItem).where(ApprovalItem.status == "pending")).all():
            pending[i.persona_id] = pending.get(i.persona_id, 0) + 1
        lines = []
        for p in db.scalars(select(Persona).order_by(Persona.id)).all():
            state = f"tạm dừng ({p.pause_reason})" if p.paused else "đang chạy"
            left = budget.remaining(db, p, now, self.rng)
            lines.append(f"• {p.account.username}: {state} — còn bài {left['post']}, trả lời {left['reply']}, "
                         f"bình luận {left['comment']}; {pending.get(p.id, 0)} chờ duyệt")
        return "\n".join(lines) or "Chưa có nhân vật nào"


class _same:
    """Context manager trả lại session sẵn có (không commit/đóng)."""

    def __init__(self, db: Session):
        self.db = db

    def __enter__(self) -> Session:
        return self.db

    def __exit__(self, *exc) -> None:
        return None
