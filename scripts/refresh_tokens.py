"""Gia hạn long-lived token Threads sắp hết hạn.

Chạy định kỳ (ví dụ cron mỗi ngày):
    uv run python -m scripts.refresh_tokens
"""
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from src.core.database import db_session
from src.models.account import Account
from src.publisher.base import PublisherError
from src.publisher.service import PublisherService

logger = logging.getLogger(__name__)


def refresh_all(db: Session, *, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(timezone.utc)
    service = PublisherService(db, now=lambda: now)
    counts = {"refreshed": 0, "skipped": 0, "failed": 0}
    accounts = (
        db.query(Account)
        .filter(Account.backend == "official", Account.access_token.is_not(None))
        .order_by(Account.id)
        .all()
    )
    for account in accounts:
        before = account.token_refreshed_at
        try:
            service.ensure_token(account, strict=True)
        except PublisherError as e:
            counts["failed"] += 1
            logger.warning("Không gia hạn được token @%s: %s (%s)", account.username, type(e).__name__, e)
            continue
        if account.token_refreshed_at != before:
            counts["refreshed"] += 1
            logger.info("Đã gia hạn token @%s, hết hạn %s", account.username, account.token_expires_at)
        else:
            counts["skipped"] += 1
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with db_session() as db:
        result = refresh_all(db)
    print(result)


if __name__ == "__main__":
    main()
