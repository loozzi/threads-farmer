"""Fakes dùng chung cho test persona agent."""
from datetime import datetime, timedelta, timezone

from src.models import Account, Persona


def make_persona(db, username: str = "p1", **overrides) -> Persona:
    now = datetime.now(timezone.utc)
    acc = Account(
        username=username, access_token="SECRET_TKN", threads_user_id="U1",
        token_expires_at=now + timedelta(days=50), token_refreshed_at=now - timedelta(days=1),
    )
    db.add(acc)
    db.flush()
    data = dict(account_id=acc.id, core_prompt="Tôi là " + username)
    data.update(overrides)
    p = Persona(**data)
    db.add(p)
    db.flush()
    db.refresh(p)
    return p


class FixedClock:
    def __init__(self, dt: datetime):
        self.dt = dt

    def now(self) -> datetime:
        return self.dt

    def advance(self, **kw) -> None:
        self.dt = self.dt + timedelta(**kw)
