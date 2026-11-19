"""Tiến trình chạy mọi persona: một task asyncio cho mỗi persona đang hoạt động.

Chạy: `uv run python -m src.persona_agent.runner`. Chỉ một runner được chạy cùng lúc (lock).
"""
import asyncio
import fcntl
import logging
import sys

from sqlalchemy import Engine, select, text

from src.models import Persona
from src.persona_agent.loop import LoopDeps, PersonaLoop

logger = logging.getLogger(__name__)

ADVISORY_LOCK_KEY = 727001


def acquire_runner_lock(engine: Engine, lock_path: str = ".persona_runner.lock"):
    """Giữ lock suốt đời tiến trình. Trả handle (có `.close()`) hoặc None nếu runner khác đang chạy."""
    if engine.dialect.name == "postgresql":
        conn = engine.connect()
        if conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": ADVISORY_LOCK_KEY}).scalar():
            return conn
        conn.close()
        return None
    handle = open(lock_path, "w")  # noqa: SIM115 — giữ mở để giữ lock
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


class Supervisor:
    def __init__(self, deps: LoopDeps, poll_seconds: float = 60):
        self.deps = deps
        self.poll_seconds = poll_seconds
        self.tasks: dict[int, asyncio.Task] = {}

    async def sync_once(self) -> None:
        with self.deps.session_factory() as db:
            wanted = {p.id for p in db.scalars(select(Persona)).all()
                      if not p.paused and p.account.status == "active"}
        for pid, task in list(self.tasks.items()):
            if pid not in wanted or task.done():
                task.cancel()
                del self.tasks[pid]
        for pid in wanted - self.tasks.keys():
            logger.info("Khởi động persona %s", pid)
            self.tasks[pid] = asyncio.create_task(PersonaLoop(pid, self.deps).run_forever())

    async def run(self) -> None:
        try:
            while True:
                try:
                    await self.sync_once()
                except Exception:  # noqa: BLE001
                    logger.exception("Đồng bộ danh sách persona lỗi")
                await asyncio.sleep(self.poll_seconds)
        finally:
            for task in self.tasks.values():
                task.cancel()
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)


def main() -> None:
    from src.core.database import engine

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    lock = acquire_runner_lock(engine)
    if lock is None:
        logger.error("Đã có một persona runner khác đang chạy")
        sys.exit(1)
    try:
        asyncio.run(Supervisor(LoopDeps()).run())
    except KeyboardInterrupt:
        pass
    finally:
        lock.close()


if __name__ == "__main__":
    main()
