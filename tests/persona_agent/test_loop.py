import asyncio
import random
from contextlib import nullcontext
from datetime import datetime, time, timezone

import pytest
from sqlalchemy import select

from langchain_core.messages import AIMessage

from src.models import AgentAction
from src.persona_agent.loop import LoopDeps, PersonaLoop
from src.publisher.base import AuthExpired, RateLimited
from src.publisher.service import PublisherService
from tests.persona_agent.fakes import FixedClock, ScriptedChatModel, ScriptedPublisher, make_persona, tool_call

NOW = datetime(2026, 11, 19, 3, tzinfo=timezone.utc)  # 10:00 VN


class Env:
    def __init__(self, db, script=None, error=None):
        self.clock = FixedClock(NOW)
        self.fake = ScriptedPublisher()
        self.sleeps: list[float] = []
        self.alerts: list[str] = []
        self.llm_calls = 0
        self.script = script or (lambda: [])
        self.error = error

        async def sleep(s):
            self.sleeps.append(s)

        def llm_factory(persona):
            self.llm_calls += 1
            return ScriptedChatModel(responses=self.script(), error=self.error)

        self.deps = LoopDeps(
            session_factory=lambda: nullcontext(db),
            service_factory=lambda s: PublisherService(s, publisher_factory=lambda a: self.fake, now=self.clock.now),
            llm_factory=llm_factory, now=self.clock.now, sleep=sleep, rng=random.Random(1),
            alert=self.alerts.append,
        )


def _actions(db, kind):
    return db.scalars(select(AgentAction).where(AgentAction.kind == kind).order_by(AgentAction.id)).all()


def wake(loop):
    return asyncio.run(loop.wake_once())


def test_wake_runs_scripted_tools(db):
    p = make_persona(db)
    env = Env(db, lambda: [tool_call("check_inbox", "c1"), tool_call("publish_post", "c2", text="chào"),
                           AIMessage("xong")])
    assert wake(PersonaLoop(p.id, env.deps)) == "done"
    assert ("publish_text", "chào", None) in env.fake.calls
    assert len(_actions(db, "wake")) == 1 and len(_actions(db, "post")) == 1


def test_reflect_only_once_per_day(db):
    p = make_persona(db)
    env = Env(db)
    env.clock.dt = datetime(2026, 11, 19, 15, 5, tzinfo=timezone.utc)  # 22:05 VN
    loop = PersonaLoop(p.id, env.deps)
    wake(loop)
    env.clock.advance(minutes=40)
    wake(loop)
    wakes = _actions(db, "wake")
    assert [w.detail.get("reflect") for w in wakes] == [True, False]


def test_auth_expired_pauses(db):
    p = make_persona(db)
    env = Env(db, lambda: [tool_call("publish_post", "c1", text="chào")])
    env.fake.raise_on["publish_text"] = AuthExpired("x")
    wake(PersonaLoop(p.id, env.deps))
    assert p.paused is True
    assert len(env.alerts) == 1 and "SECRET_TKN" not in env.alerts[0] and "p1" in env.alerts[0]


def test_three_rate_limits_across_wakes_pause(db):
    p = make_persona(db)
    env = Env(db, lambda: [tool_call("publish_post", "c1", text="chào")])
    env.fake.raise_on["publish_text"] = RateLimited("x")
    loop = PersonaLoop(p.id, env.deps)
    for i in range(2):
        wake(loop)
        assert p.paused is False
        env.clock.advance(minutes=30)
    wake(loop)
    assert p.paused is True and len(env.alerts) == 1


def test_five_llm_errors_pause(db):
    p = make_persona(db)
    env = Env(db, error=RuntimeError("boom"))
    loop = PersonaLoop(p.id, env.deps)
    results = []
    for i in range(5):
        results.append(wake(loop))
        if i < 4:
            assert p.paused is False
    assert results == ["error"] * 5
    assert len(_actions(db, "error")) == 5 and p.paused is True


def test_success_resets_failures(db):
    p = make_persona(db)
    env = Env(db, error=RuntimeError("boom"))
    loop = PersonaLoop(p.id, env.deps)
    wake(loop)
    assert loop.consecutive_failures == 1
    env.error = None
    wake(loop)
    assert loop.consecutive_failures == 0


def test_next_sleep_seconds(db):
    p = make_persona(db)
    env = Env(db)
    loop = PersonaLoop(p.id, env.deps)
    for _ in range(20):
        s = loop.next_sleep_seconds(p, NOW)
        assert p.wake_min * 60 <= s <= p.wake_max * 60
    night = datetime(2026, 11, 19, 20, tzinfo=timezone.utc)  # 03:00 VN
    assert loop.next_sleep_seconds(p, night) >= 4 * 3600


def test_paused_persona_skips_llm(db):
    p = make_persona(db, paused=True)
    env = Env(db)
    assert wake(PersonaLoop(p.id, env.deps)) == "paused"
    assert env.llm_calls == 0


def test_asleep_skips_llm(db):
    p = make_persona(db)
    env = Env(db)
    env.clock.dt = datetime(2026, 11, 19, 20, tzinfo=timezone.utc)
    assert wake(PersonaLoop(p.id, env.deps)) == "asleep"
    assert env.llm_calls == 0


def test_run_forever_exits_on_cancel(db):
    p = make_persona(db)
    env = Env(db)

    async def main():
        hang = asyncio.Event()

        async def sleep(s):
            env.sleeps.append(s)
            await hang.wait()

        env.deps.sleep = sleep
        task = asyncio.create_task(PersonaLoop(p.id, env.deps).run_forever())
        await asyncio.sleep(0)
        task.cancel()
        await task  # không raise
        return env.sleeps

    sleeps = asyncio.run(main())
    assert len(sleeps) == 1 and 0 <= sleeps[0] <= 90 * 60


def test_skip_ends_session(db):
    p = make_persona(db)
    env = Env(db, lambda: [tool_call("skip", "c1", reason="mệt"), tool_call("publish_post", "c2", text="chào")])
    assert wake(PersonaLoop(p.id, env.deps)) == "done"
    assert not any(c[0] == "publish_text" for c in env.fake.calls)
    assert _actions(db, "post") == []


def test_run_forever_stops_when_persona_deleted_before_start(db):
    p = make_persona(db)
    env = Env(db)
    db.delete(p)
    db.flush()
    asyncio.run(PersonaLoop(p.id, env.deps).run_forever())  # không AttributeError
    assert env.sleeps == []


def test_run_forever_stops_when_persona_deleted_while_sleeping(db):
    p = make_persona(db)
    env = Env(db)

    async def sleep(s):
        env.sleeps.append(s)
        if len(env.sleeps) == 1:
            db.delete(db.get(type(p), p.id))
            db.flush()

    env.deps.sleep = sleep
    asyncio.run(PersonaLoop(p.id, env.deps).run_forever())
    assert len(env.sleeps) == 1


def test_default_llm_uses_persona_temperature(db, monkeypatch):
    from src.core.config import settings
    from src.persona_agent import loop as loop_mod

    calls = []
    monkeypatch.setattr(loop_mod, "get_llm", lambda **kw: calls.append(kw) or "llm")
    monkeypatch.setattr(settings, "PERSONA_LLM_TEMPERATURE", 0.65)
    assert loop_mod._default_llm(make_persona(db)) == "llm"
    assert calls[0]["temperature"] == 0.65
