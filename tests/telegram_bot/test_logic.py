import asyncio
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

import pytest

from src.persona_agent.approvals import ApprovalService
from src.publisher.base import ThreadsApiError
from src.publisher.service import PublisherService
from src.telegram_bot.logic import BotLogic
from tests.persona_agent.fakes import FixedClock, make_persona
from tests.publisher.fakes import FakePublisher

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


class FakeBot:
    def __init__(self):
        self.sent: list[tuple[int, int, str, list | None]] = []
        self.edits: list[tuple[int, int, str, list | None]] = []
        self._next = 0

    async def send(self, chat_id, text, buttons=None):
        self._next += 1
        self.sent.append((chat_id, self._next, text, buttons))
        return self._next

    async def edit(self, chat_id, message_id, text, buttons=None):
        self.edits.append((chat_id, message_id, text, buttons))


class Env:
    def __init__(self, db):
        self.db = db
        self.clock = FixedClock(NOW)
        self.fake = FakePublisher()
        self.bot = FakeBot()
        self.logic = BotLogic(
            self.bot, admin_chat_ids=[1, 2], session_factory=lambda: nullcontext(db),
            approval_factory=lambda s: ApprovalService(
                s, PublisherService(s, publisher_factory=lambda a: self.fake, now=self.clock.now),
                now=self.clock.now),
        )
        self.persona = make_persona(db)
        self.approvals = ApprovalService(db, None, now=self.clock.now)

    def enqueue(self, **kw):
        kw.setdefault("kind", "post")
        kw.setdefault("text", "bản nháp")
        kw.setdefault("reason", "affiliate")
        return self.approvals.enqueue(self.persona, **kw)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def env(db):
    return Env(db)


def test_render_shows_context_and_buttons(env):
    item = env.enqueue(kind="reply", text="trả lời nè", reason="sensitive", target_post_id="T9",
                       counterpart_username="lan", their_text="bạn nghĩ sao?", agent_note="hơi nhạy")
    text, buttons = env.logic.render(item)
    for s in ("p1", "reply", "T9", "bạn nghĩ sao?", "trả lời nè", "sensitive", "hơi nhạy"):
        assert s in text
    assert buttons == [("✅ Duyệt", f"ap:{item.id}"), ("✏️ Sửa", f"ed:{item.id}"), ("🗑 Bỏ", f"rj:{item.id}")]


def test_push_pending_sends_once_to_each_admin(env):
    item = env.enqueue()
    run(env.logic.push_pending())
    run(env.logic.push_pending())
    assert [s[0] for s in env.bot.sent] == [1, 2]
    assert item.telegram_message_id == "1:1,2:2"


def test_approve_callback_publishes_and_edits(env):
    item = env.enqueue(text="mua đi")
    run(env.logic.push_pending())
    reply = run(env.logic.on_callback(1, f"ap:{item.id}"))
    assert env.fake.calls[-1] == ("publish_text", "mua đi", None)
    assert item.status == "approved"
    assert {(e[0], e[1]) for e in env.bot.edits} == {(1, 1), (2, 2)}
    assert all("✅ Đã đăng P1" in e[2] and e[3] is None for e in env.bot.edits)
    assert "P1" in reply


def test_edit_flow(env):
    item = env.enqueue(text="bản cũ")
    run(env.logic.push_pending())
    assert run(env.logic.on_callback(1, f"ed:{item.id}")) == f"Gửi nội dung mới cho bản nháp #{item.id}"
    assert run(env.logic.on_text(1, "bản mới")) == "Đã lưu bản sửa, bấm Duyệt để đăng"
    assert item.edited_text == "bản mới"
    assert "bản mới" in env.bot.sent[-1][2] and env.bot.sent[-1][3] is not None
    assert run(env.logic.on_text(1, "chat bình thường")) is None
    run(env.logic.on_callback(1, f"ap:{item.id}"))
    assert env.fake.calls[-1][1] == "bản mới"


def test_reject_callback(env):
    item = env.enqueue()
    run(env.logic.push_pending())
    run(env.logic.on_callback(2, f"rj:{item.id}"))
    assert item.status == "rejected" and env.fake.calls == []
    assert len(env.bot.edits) == 2 and all("🗑" in e[2] for e in env.bot.edits)


def test_double_approve_reports_not_pending(env):
    item = env.enqueue()
    run(env.logic.on_callback(1, f"ap:{item.id}"))
    assert run(env.logic.on_callback(2, f"ap:{item.id}")) == "Bản nháp không còn chờ duyệt"
    assert len(env.fake.calls) == 1


def test_approve_meta_error_shows_error(env):
    item = env.enqueue()
    run(env.logic.push_pending())
    env.fake.raise_on["publish_text"] = ThreadsApiError(100, "hỏng rồi")
    reply = run(env.logic.on_callback(1, f"ap:{item.id}"))
    assert item.status == "failed"
    assert "❌ Lỗi" in reply and all("❌ Lỗi" in e[2] for e in env.bot.edits)


def test_non_admin_ignored(env):
    item = env.enqueue()
    assert run(env.logic.on_callback(99, f"ap:{item.id}")) == "Không có quyền"
    assert run(env.logic.on_command(99, "status", [])) == "Không có quyền"
    assert run(env.logic.on_text(99, "x")) is None
    assert env.fake.calls == [] and item.status == "pending"


def test_bad_callback_data(env):
    assert run(env.logic.on_callback(1, "ap:abc")) == "Bản nháp không còn chờ duyệt"
    assert run(env.logic.on_callback(1, "ap:999")) == "Bản nháp không còn chờ duyệt"


def test_expire_job_edits_messages(env):
    item = env.enqueue(kind="reply", target_post_id="T1")
    run(env.logic.push_pending())
    env.clock.advance(hours=13)
    run(env.logic.expire_job())
    assert item.status == "expired"
    assert len(env.bot.edits) == 2 and all("⌛ Hết hạn" in e[2] for e in env.bot.edits)


def test_pause_resume_status_commands(env):
    p = env.persona
    env.enqueue()
    assert run(env.logic.on_command(1, "pause", ["P1"])) and p.paused is True
    status = run(env.logic.on_command(1, "status", []))
    assert "p1" in status and "tạm dừng" in status and "1 chờ duyệt" in status
    run(env.logic.on_command(1, "resume", ["p1"]))
    assert p.paused is False
    assert run(env.logic.on_command(1, "pause", ["ai_do"])) == "Không tìm thấy nhân vật"
    assert run(env.logic.on_command(1, "pause", [])) == "Không tìm thấy nhân vật"


def test_sync_decided_edits_messages_after_api_decision(env):
    a = env.enqueue(text="duyệt qua API")
    b = env.enqueue(text="bỏ qua API")
    run(env.logic.push_pending())
    api = env.logic.approval_factory(env.db)
    api.approve(a.id)
    api.reject(b.id)

    run(env.logic.sync_decided())
    texts = {(c, m): t for c, m, t, _ in env.bot.edits}
    assert len(env.bot.edits) == 4  # 2 bản nháp × 2 admin
    assert all(btn is None for *_, btn in env.bot.edits)
    assert sum("✅ Đã đăng" in t for t in texts.values()) == 2
    assert sum("🗑 Đã bỏ" in t for t in texts.values()) == 2

    run(env.logic.sync_decided())
    assert len(env.bot.edits) == 4  # không sửa lại lần nữa


def test_sync_decided_skips_items_finalized_by_bot(env):
    item = env.enqueue()
    run(env.logic.push_pending())
    run(env.logic.on_callback(1, f"rj:{item.id}"))
    n = len(env.bot.edits)
    run(env.logic.sync_decided())
    assert len(env.bot.edits) == n
