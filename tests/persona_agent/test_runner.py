import asyncio
import random
from contextlib import nullcontext
from datetime import datetime, timezone

from sqlalchemy import create_engine

from src.persona_agent import memory
from src.persona_agent.loop import LoopDeps
from src.persona_agent.runner import Supervisor, acquire_runner_lock
from tests.persona_agent.fakes import make_persona


def test_lock_second_acquire_fails(tmp_path):
    engine = create_engine("sqlite://")
    path = str(tmp_path / "runner.lock")
    first = acquire_runner_lock(engine, path)
    assert first is not None
    assert acquire_runner_lock(engine, path) is None
    first.close()
    again = acquire_runner_lock(engine, path)
    assert again is not None
    again.close()


def test_supervisor_sync_starts_and_cancels(db):
    p1 = make_persona(db, "a")
    p2 = make_persona(db, "b")

    async def main():
        hang = asyncio.Event()

        async def sleep(s):
            await hang.wait()

        deps = LoopDeps(session_factory=lambda: nullcontext(db), sleep=sleep, rng=random.Random(1),
                        now=lambda: datetime(2026, 11, 19, 3, tzinfo=timezone.utc), alert=lambda s: None)
        sup = Supervisor(deps, poll_seconds=0.01)
        await sup.sync_once()
        first = len(sup.tasks)
        memory.pause_persona(db, p1, "test")
        await sup.sync_once()
        await asyncio.sleep(0)
        second = set(sup.tasks)
        for t in sup.tasks.values():
            t.cancel()
        await asyncio.gather(*sup.tasks.values(), return_exceptions=True)
        return first, second

    first, second = asyncio.run(main())
    assert first == 2 and second == {p2.id}
