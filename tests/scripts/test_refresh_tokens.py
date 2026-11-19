from datetime import datetime, timedelta, timezone

from scripts.refresh_tokens import refresh_all
from src.models.account import Account
from src.publisher.base import ThreadsApiError
from src.publisher.official import auth
from src.publisher.official.auth import TokenInfo

NOW = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)


def _acc(db, username, expires_in_days, **kw):
    acc = Account(
        username=username, access_token=f"T_{username}", threads_user_id="U",
        token_expires_at=NOW + timedelta(days=expires_in_days),
        token_refreshed_at=NOW - timedelta(days=30), **kw,
    )
    db.add(acc)
    db.flush()
    return acc


def test_refresh_all_counts(db, monkeypatch, caplog):
    due = _acc(db, "due", 3)
    _acc(db, "fresh", 40)
    _acc(db, "expired", -1)
    _acc(db, "no_token", 3, ).access_token = None
    _acc(db, "cookie_acc", 3, backend="cookie")
    db.flush()
    monkeypatch.setattr(auth, "refresh", lambda t: TokenInfo(access_token="NEW", expires_at=NOW + timedelta(days=60)))
    with caplog.at_level("INFO"):
        assert refresh_all(db, now=NOW) == {"refreshed": 1, "skipped": 1, "failed": 1}
    assert due.access_token == "NEW"
    assert "expired" in caplog.text
    assert "T_expired" not in caplog.text


def test_refresh_api_error_counts_as_failed(db, monkeypatch):
    _acc(db, "due", 3)

    def boom(t):
        raise ThreadsApiError(1, "fail")

    monkeypatch.setattr(auth, "refresh", boom)
    assert refresh_all(db, now=NOW) == {"refreshed": 0, "skipped": 0, "failed": 1}
