"""Bộ tool của persona agent. Mọi tool ghi public đều qua guard cứng trước khi chạm Threads.

Mỗi lần gọi mở session riêng; lỗi publisher được bắt bên ngoài `with` (session rollback)
và trả về chuỗi "ERROR (...)" để LLM đọc. Không bao giờ trả hay log access_token.
"""
import json
import math
import random
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime

from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.core.database import db_session
from src.models import AgentAction, ApprovalItem, Persona
from src.persona_agent import budget, guards, memory
from src.persona_agent.approvals import ApprovalService
from src.persona_agent.timeutil import as_utc, in_active_hours, local_now
from src.publisher.base import PublisherError, RateLimited, ThreadsApiError, ThreadsPost
from src.publisher.service import PublisherService

NOTES_CHANGES_PER_DAY = 3
INBOX_RECENT_POSTS = 5
SEARCH_LIMIT = 10


@dataclass
class ToolContext:
    persona_id: int
    gap_minutes: float
    rng: random.Random
    now: Callable[[], datetime]
    session_factory: Callable[[], AbstractContextManager[Session]] = db_session
    service_factory: Callable[[Session], PublisherService] = PublisherService
    inbox_ids: set[str] = field(default_factory=set)
    seen_posts: dict[str, ThreadsPost] = field(default_factory=dict)
    publisher_errors: list[PublisherError] = field(default_factory=list)
    api_error_streak: int = 0
    ended: bool = False


def _post_json(p: ThreadsPost) -> dict:
    return {"id": p.id, "username": p.username, "text": p.text,
            "timestamp": p.timestamp.isoformat() if p.timestamp else None, "root_post_id": p.root_post_id}


def _dump(data) -> str:
    return json.dumps(data, ensure_ascii=False)


def _same_user(a: str | None, b: str | None) -> bool:
    return bool(a) and bool(b) and a.lower() == b.lower()


def fetch_inbox(ctx: ToolContext) -> list[ThreadsPost]:
    """Mentions + reply vào 5 bài gần nhất, bỏ bài của chính mình và mục đã xử lý."""
    with ctx.session_factory() as db:
        persona = db.get(Persona, ctx.persona_id)
        me = persona.account.username
        pub = ctx.service_factory(db).for_account(persona.account_id)
        candidates: dict[str, ThreadsPost] = {}
        for p in pub.get_mentions().items:
            candidates.setdefault(p.id, p)
        for mine in pub.get_my_posts(INBOX_RECENT_POSTS).items:
            for p in pub.get_replies(mine.id).items:
                candidates.setdefault(p.id, p)
        candidates = {k: v for k, v in candidates.items() if not _same_user(v.username, me)}
        handled = memory.handled_post_ids(db, persona.id, candidates)
        inbox = [p for k, p in candidates.items() if k not in handled]
    for p in inbox:
        ctx.inbox_ids.add(p.id)
        ctx.seen_posts[p.id] = p
    return inbox


def build_persona_tools(ctx: ToolContext) -> list[BaseTool]:
    def track(e: PublisherError) -> str:
        ctx.publisher_errors.append(e)
        if isinstance(e, (RateLimited, ThreadsApiError)):
            ctx.api_error_streak += 1
        return f"ERROR ({type(e).__name__}): {e}"

    def run(body: Callable[[Session, Persona], str]) -> str:
        try:
            with ctx.session_factory() as db:
                return body(db, db.get(Persona, ctx.persona_id))
        except PublisherError as e:
            return track(e)

    def refuse(db: Session, persona: Persona, tool: str, reason: str) -> str:
        memory.record_action(db, persona.id, "refused", now=ctx.now(), detail={"tool": tool, "reason": reason})
        return f"REFUSED: {reason}"

    def common_refusal(db: Session, persona: Persona, kind: str) -> str | None:
        now = ctx.now()
        if persona.paused:
            return "nhân vật đang tạm dừng"
        if not in_active_hours(local_now(now, persona.timezone), persona.active_from, persona.active_to):
            return "ngoài giờ thức"
        ok, wait = guards.gap_ok(db, persona, now, ctx.gap_minutes)
        if not ok:
            return f"cần chờ thêm {math.ceil(wait)} phút sau hành động trước"
        if budget.remaining(db, persona, now, ctx.rng)[kind] <= 0:
            return f"hết lượt {kind} hôm nay"
        return None

    def write(tool: str, kind: str, body: Callable[[Session, Persona], str]) -> str:
        def guarded(db: Session, persona: Persona) -> str:
            reason = common_refusal(db, persona, kind)
            return refuse(db, persona, tool, reason) if reason else body(db, persona)
        return run(guarded)

    def queue(db: Session, persona: Persona, **kw) -> str:
        item = ApprovalService(db, ctx.service_factory(db), ctx.now).enqueue(persona, **kw)
        return f"QUEUED: bản nháp #{item.id} chờ duyệt"

    def published(db: Session, persona: Persona, kind: str, result_id: str, *, text: str,
                  target: ThreadsPost | None = None, product_id: int | None = None, affiliate: bool = False) -> str:
        ctx.api_error_streak = 0
        now = ctx.now()
        memory.record_action(db, persona.id, kind, now=now, text=text, product_id=product_id,
                             result_post_id=result_id, target_post_id=target.id if target else None,
                             counterpart_username=target.username if target else None,
                             detail={"affiliate": affiliate})
        if target is not None:
            memory.record_interaction(db, persona.id, counterpart_username=target.username,
                                      their_post_id=target.id, their_text=target.text,
                                      our_post_id=result_id, our_text=text, now=now)
        return f"OK: đã đăng {result_id}"

    # ---------- đọc ----------

    def check_inbox() -> str:
        """Xem mention và reply mới vào bài của bạn (chưa xử lý). Gọi trước khi reply."""
        try:
            return _dump([_post_json(p) for p in fetch_inbox(ctx)])
        except PublisherError as e:
            return track(e)

    def read_thread(post_id: str) -> str:
        """Đọc cả cuộc hội thoại của một bài."""
        def body(db, persona):
            items = ctx.service_factory(db).for_account(persona.account_id).get_conversation(post_id).items
            for p in items:
                ctx.seen_posts[p.id] = p
            return _dump([_post_json(p) for p in items])
        return run(body)

    def search_posts(keyword: str) -> str:
        """Tìm bài công khai theo từ khoá (để đọc và bình luận)."""
        def body(db, persona):
            items = ctx.service_factory(db).for_account(persona.account_id).search(keyword, SEARCH_LIMIT)
            for p in items:
                ctx.seen_posts[p.id] = p
            return _dump([_post_json(p) for p in items])
        return run(body)

    def recall(username: str) -> str:
        """Nhớ lại các lần bạn đã trò chuyện với một người."""
        def body(db, persona):
            return _dump([{"their_text": i.their_text, "our_text": i.our_text,
                           "at": as_utc(i.created_at).isoformat()} for i in memory.recall(db, persona.id, username)])
        return run(body)

    def list_my_products() -> str:
        """Sản phẩm bạn được phép giới thiệu, kèm lần cuối bạn nhắc tới."""
        def body(db, persona):
            out = []
            for p in persona.products:
                last = db.scalar(select(func.max(AgentAction.created_at)).where(
                    AgentAction.persona_id == persona.id, AgentAction.product_id == p.id,
                    AgentAction.kind != "refused"))
                out.append({"id": p.id, "name": p.name, "price": p.price, "product_url": p.product_url,
                            "last_mentioned_at": as_utc(last).isoformat() if last else None})
            return _dump(out)
        return run(body)

    def get_status() -> str:
        """Giờ địa phương, số lượt còn lại hôm nay, số bản nháp chờ duyệt, số phút cần chờ."""
        def body(db, persona):
            now = ctx.now()
            _, wait = guards.gap_ok(db, persona, now, ctx.gap_minutes)
            pending = db.scalar(select(func.count(ApprovalItem.id)).where(
                ApprovalItem.persona_id == persona.id, ApprovalItem.status == "pending")) or 0
            return _dump({"local_time": local_now(now, persona.timezone).strftime("%Y-%m-%d %H:%M"),
                          "remaining": budget.remaining(db, persona, now, ctx.rng),
                          "pending_approvals": pending, "wait_minutes": math.ceil(wait)})
        return run(body)

    # ---------- ghi ----------

    def publish_post(text: str, product_id: int | None = None, note: str = "") -> str:
        """Đăng bài lên tường. Bài có sản phẩm/link sẽ vào hàng chờ duyệt."""
        def body(db, persona):
            now = ctx.now()
            if product_id is not None and product_id not in {p.id for p in persona.products}:
                return refuse(db, persona, "publish_post", f"sản phẩm #{product_id} không thuộc nhân vật này")
            affiliate = product_id is not None or guards.contains_url(text)
            if affiliate:
                if not guards.affiliate_ratio_ok(db, persona):
                    return refuse(db, persona, "publish_post",
                                  "đã có đủ bài affiliate gần đây, hãy đăng bài thường trước")
                if product_id is not None and not guards.product_cooldown_ok(db, persona, product_id, now):
                    return refuse(db, persona, "publish_post",
                                  f"sản phẩm #{product_id} đã nhắc trong {persona.product_cooldown_days} ngày qua")
                return queue(db, persona, kind="post", text=text, reason="affiliate",
                             product_id=product_id, agent_note=note or None)
            if guards.match_sensitive(text, persona.sensitive_topics):
                return queue(db, persona, kind="post", text=text, reason="sensitive", agent_note=note or None)
            result = ctx.service_factory(db).publish(persona.account_id, text=text)
            return published(db, persona, "post", result.id, text=text)
        return write("publish_post", "post", body)

    def reply(post_id: str, text: str, needs_review: bool = False, note: str = "") -> str:
        """Trả lời một mục trong inbox. needs_review=True nếu bạn muốn người duyệt trước."""
        def body(db, persona):
            if post_id not in ctx.inbox_ids:
                return refuse(db, persona, "reply", "chỉ trả lời mục trong inbox (gọi check_inbox trước)")
            target = ctx.seen_posts.get(post_id) or ThreadsPost(id=post_id)
            reason = None
            if guards.contains_url(text):
                reason = "affiliate"
            elif guards.match_sensitive(text, persona.sensitive_topics):
                reason = "sensitive"
            elif needs_review:
                reason = "agent_flag"
            if reason:
                return queue(db, persona, kind="reply", text=text, reason=reason, target_post_id=post_id,
                             agent_note=note or None, counterpart_username=target.username,
                             their_text=target.text)
            result = ctx.service_factory(db).reply(persona.account_id, post_id, text)
            return published(db, persona, "reply", result.id, text=text, target=target)
        return write("reply", "reply", body)

    def comment(post_id: str, text: str) -> str:
        """Bình luận vào bài của người khác mà bạn đã đọc. Không được chứa link."""
        def body(db, persona):
            if guards.contains_url(text):
                return refuse(db, persona, "comment", "bình luận không được chứa link")
            target = ctx.seen_posts.get(post_id)
            if target is None:
                return refuse(db, persona, "comment", "đọc bài trước (search_posts/read_thread)")
            if post_id in ctx.inbox_ids:
                return refuse(db, persona, "comment", "đây là mục trong inbox, dùng reply")
            if _same_user(target.username, persona.account.username):
                return refuse(db, persona, "comment", "đây là bài của bạn, dùng reply")
            if (target.username or "").lower() in guards.system_usernames(db):
                return refuse(db, persona, "comment", "không bình luận vào nhân vật cùng hệ thống")
            if guards.already_commented(db, persona.id, post_id):
                return refuse(db, persona, "comment", "bạn đã bình luận bài này rồi")
            if guards.match_sensitive(text, persona.sensitive_topics):
                return refuse(db, persona, "comment", "chủ đề nhạy cảm, không bình luận")
            result = ctx.service_factory(db).reply(persona.account_id, post_id, text)
            return published(db, persona, "comment", result.id, text=text, target=target)
        return write("comment", "comment", body)

    def update_self_notes(notes: str) -> str:
        """Ghi đè toàn bộ ghi chú về bản thân (tối đa 3 lần/ngày)."""
        def body(db, persona):
            now = ctx.now()
            if persona.paused:
                return refuse(db, persona, "update_self_notes", "nhân vật đang tạm dừng")
            if len(notes) > persona.self_notes_max_chars:
                return refuse(db, persona, "update_self_notes",
                              f"ghi chú dài quá {persona.self_notes_max_chars} ký tự")
            if memory.notes_changes_today(db, persona, now) >= NOTES_CHANGES_PER_DAY:
                return refuse(db, persona, "update_self_notes", "đã sửa ghi chú đủ 3 lần hôm nay")
            memory.set_self_notes(db, persona, notes, "agent", now)
            memory.record_action(db, persona.id, "notes", now=now, text=notes)
            return "OK"
        return run(body)

    def skip(reason: str) -> str:
        """Kết thúc phiên này (không làm gì thêm)."""
        ctx.ended = True
        return "OK"

    funcs = [check_inbox, read_thread, search_posts, recall, list_my_products, get_status,
             publish_post, reply, comment, update_self_notes]
    # skip kết thúc phiên ngay: agent không được gọi thêm tool sau đó.
    return [StructuredTool.from_function(f) for f in funcs] + [StructuredTool.from_function(skip, return_direct=True)]
