"""Vòng lặp sống của một persona: ngủ ngẫu nhiên → thức → để agent tự quyết trong một phiên."""
import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime, timezone

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.errors import GraphRecursionError
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.config import settings
from src.core.database import db_session
from src.models import AgentAction, Persona
from src.persona_agent import memory
from src.persona_agent.context import build_system_prompt, build_wake_message
from src.persona_agent.timeutil import as_utc, in_active_hours, local_day_bounds, local_now, seconds_until_active
from src.persona_agent.tools import ToolContext, build_persona_tools, fetch_inbox
from src.publisher.base import AccountInactive, AuthExpired
from src.publisher.service import PublisherService
from src.telegram_bot import notify
from src.third_party.llm_factory import get_llm

logger = logging.getLogger(__name__)

API_ERROR_STREAK_LIMIT = 3
FAILURE_LIMIT = 5
ERROR_REPR_MAX = 300


def _default_llm(persona: Persona) -> BaseChatModel:
    return get_llm(provider=settings.PERSONA_LLM_PROVIDER, model=persona.llm_model or settings.PERSONA_LLM_MODEL,
                   temperature=settings.PERSONA_LLM_TEMPERATURE)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class LoopDeps:
    session_factory: Callable[[], AbstractContextManager[Session]] = db_session
    service_factory: Callable[[Session], PublisherService] = PublisherService
    llm_factory: Callable[[Persona], BaseChatModel] = _default_llm
    now: Callable[[], datetime] = _utcnow
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    rng: random.Random = field(default_factory=random.Random)
    alert: Callable[[str], None] = notify.send_admin_alert


class PersonaLoop:
    def __init__(self, persona_id: int, deps: LoopDeps):
        self.persona_id = persona_id
        self.deps = deps
        self.consecutive_failures = 0
        self.api_error_streak = 0

    def next_sleep_seconds(self, persona: Persona, now: datetime) -> float:
        rng = self.deps.rng
        local = local_now(as_utc(now), persona.timezone)
        if not in_active_hours(local, persona.active_from, persona.active_to):
            return seconds_until_active(local, persona.active_from, persona.active_to) \
                + rng.uniform(0, persona.wake_min * 60)
        return rng.uniform(persona.wake_min, persona.wake_max) * 60

    def _pause(self, reason: str) -> None:
        with self.deps.session_factory() as db:
            persona = db.get(Persona, self.persona_id)
            memory.pause_persona(db, persona, reason)
            username = persona.account.username
        logger.warning("Tạm dừng persona %s: %s", username, reason)
        self.deps.alert(f"⏸ {username}: {reason}")

    def _reflect_due(self, db: Session, persona: Persona, now: datetime) -> bool:
        if local_now(now, persona.timezone).hour < persona.reflect_hour:
            return False
        start, end = local_day_bounds(now, persona.timezone)
        wakes = db.scalars(select(AgentAction).where(AgentAction.persona_id == persona.id,
                                                     AgentAction.kind == "wake")).all()
        return not any(start <= as_utc(w.created_at) < end and (w.detail or {}).get("reflect") for w in wakes)

    async def wake_once(self) -> str:
        deps = self.deps
        now = as_utc(deps.now())
        with deps.session_factory() as db:
            persona = db.get(Persona, self.persona_id)
            if persona is None or persona.paused:
                return "paused"
            if not in_active_hours(local_now(now, persona.timezone), persona.active_from, persona.active_to):
                return "asleep"
            gap = deps.rng.uniform(persona.gap_min, persona.gap_max)
            reflect = self._reflect_due(db, persona, now)
            memory.record_action(db, persona.id, "wake", now=now, detail={"reflect": reflect, "gap_minutes": gap})
            max_steps = persona.max_steps

        ctx = ToolContext(persona_id=self.persona_id, gap_minutes=gap, rng=deps.rng, now=deps.now,
                          session_factory=deps.session_factory, service_factory=deps.service_factory,
                          api_error_streak=self.api_error_streak)
        try:
            try:
                inbox_count: int | None = len(fetch_inbox(ctx))
            except Exception as e:  # noqa: BLE001 — inbox lỗi không chặn phiên
                logger.info("Không lấy được inbox: %s", type(e).__name__)
                inbox_count = None
            with deps.session_factory() as db:
                persona = db.get(Persona, self.persona_id)
                system = build_system_prompt(persona)
                message = build_wake_message(db, persona, now, inbox_count=inbox_count, reflect=reflect, rng=deps.rng)
                llm = deps.llm_factory(persona)
            agent = create_agent(llm, build_persona_tools(ctx), system_prompt=system)
            try:
                await agent.ainvoke({"messages": [HumanMessage(message)]}, {"recursion_limit": 2 * max_steps + 1})
            except GraphRecursionError:
                logger.info("Persona %s dùng hết số bước trong phiên", self.persona_id)
        except Exception as e:  # noqa: BLE001 — lỗi LLM/agent: ghi lại, đếm, không làm sập vòng lặp
            self.api_error_streak = ctx.api_error_streak
            self.consecutive_failures += 1
            with deps.session_factory() as db:
                memory.record_action(db, self.persona_id, "error", now=as_utc(deps.now()),
                                     detail={"error": repr(e)[:ERROR_REPR_MAX]})
            if self._check_publisher_errors(ctx):
                return "error"
            if self.consecutive_failures >= FAILURE_LIMIT:
                self._pause(f"{self.consecutive_failures} lượt lỗi liên tiếp ({type(e).__name__})")
            return "error"

        self.consecutive_failures = 0
        self.api_error_streak = ctx.api_error_streak
        self._check_publisher_errors(ctx)
        return "done"

    def _check_publisher_errors(self, ctx: ToolContext) -> bool:
        """Pause nếu token hỏng/account khoá hoặc lỗi API lặp lại. Trả True nếu đã pause."""
        fatal = next((e for e in ctx.publisher_errors if isinstance(e, (AuthExpired, AccountInactive))), None)
        if fatal is not None:
            self._pause(f"cần kết nối lại tài khoản ({type(fatal).__name__})")
            return True
        if self.api_error_streak >= API_ERROR_STREAK_LIMIT:
            self._pause(f"{self.api_error_streak} lỗi Threads API liên tiếp")
            self.api_error_streak = 0
            return True
        return False

    async def run_forever(self) -> None:
        deps = self.deps
        try:
            with deps.session_factory() as db:
                persona = db.get(Persona, self.persona_id)
                if persona is None:
                    logger.info("Persona %s không còn tồn tại, dừng vòng lặp", self.persona_id)
                    return
                wake_max = persona.wake_max
            await deps.sleep(deps.rng.uniform(0, wake_max * 60))
            while True:
                try:
                    await self.wake_once()
                except Exception:  # noqa: BLE001
                    logger.exception("Lượt thức của persona %s lỗi ngoài dự kiến", self.persona_id)
                with deps.session_factory() as db:
                    persona = db.get(Persona, self.persona_id)
                    if persona is None:
                        logger.info("Persona %s đã bị xoá, dừng vòng lặp", self.persona_id)
                        return
                    seconds = self.next_sleep_seconds(persona, deps.now())
                await deps.sleep(seconds)
        except asyncio.CancelledError:
            logger.info("Dừng vòng lặp persona %s", self.persona_id)
