"""Lớp nghiệp vụ dùng chung cho API, agent tools và script.

Gắn tài khoản trong DB với publisher: kiểm tra trạng thái, token, hạn mức,
và ghi lại kết quả (post_count, idea đã đăng).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import update
from sqlalchemy.orm import Session

from src.models.account import Account
from src.models.idea import Idea
from src.publisher.base import (
    AccountInactive,
    AccountNotFound,
    AuthExpired,
    IdeaAlreadyExecuted,
    IdeaNotFound,
    PublishedPost,
    PublisherError,
    RateLimited,
    ThreadsPublisher,
    ValidationFailed,
)
from src.publisher.factory import get_publisher
from src.publisher.official import auth

LONG_LIVED_TTL = timedelta(days=60)

logger = logging.getLogger(__name__)


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _norm_username(name: str | None) -> str:
    return (name or "").strip().lstrip("@").lower()


class PublisherService:
    def __init__(
        self,
        db: Session,
        *,
        publisher_factory: Callable[[Account], ThreadsPublisher] = get_publisher,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self.db = db
        self.publisher_factory = publisher_factory
        self.now = now

    # --- tài khoản & token -------------------------------------------------
    def get_account(self, account_id: int) -> Account:
        account = self.db.get(Account, account_id)
        if account is None:
            raise AccountNotFound(f"Không tìm thấy tài khoản {account_id}")
        return account

    def ensure_token(self, account: Account, *, strict: bool = False) -> None:
        """strict=True: lỗi refresh được raise (dùng cho script gia hạn)."""
        if not account.access_token or not account.threads_user_id:
            raise AuthExpired("Tài khoản chưa kết nối Threads")
        now = self.now()
        if account.token_expires_at is not None and _utc(account.token_expires_at) <= _utc(now):
            raise AuthExpired("Token đã hết hạn, cần kết nối lại")
        if auth.needs_refresh(account.token_expires_at, account.token_refreshed_at, now):
            try:
                info = auth.refresh(account.access_token)
            except PublisherError as e:
                if strict:
                    raise
                # Token hiện tại vẫn còn hạn → dùng tiếp, lần sau thử refresh lại.
                logger.warning("Refresh token @%s thất bại, dùng token cũ: %s (%s)",
                               account.username, type(e).__name__, e)
                return
            account.access_token = info.access_token
            account.token_expires_at = info.expires_at
            account.token_refreshed_at = now
            self.db.flush()

    def for_account(self, account_id: int) -> ThreadsPublisher:
        account = self.get_account(account_id)
        if account.status != "active":
            raise AccountInactive(f"Tài khoản {account_id} đang ở trạng thái {account.status}")
        self.ensure_token(account)
        return self.publisher_factory(account)

    # --- đăng bài ----------------------------------------------------------
    def publish(
        self,
        account_id: int,
        *,
        text: str | None = None,
        image_urls: list[str] | None = None,
        link_attachment: str | None = None,
    ) -> PublishedPost:
        publisher = self.for_account(account_id)
        if publisher.get_publishing_limit().posts_left <= 0:
            raise RateLimited("Đã hết hạn mức đăng bài trong 24 giờ")
        images = image_urls or []
        if not images:
            result = publisher.publish_text(text, link_attachment)
        elif len(images) == 1:
            result = publisher.publish_image(images[0], text)
        else:
            result = publisher.publish_carousel(images, text)
        account = self.get_account(account_id)
        account.post_count = (account.post_count or 0) + 1
        self.db.flush()
        return result

    def quote(self, account_id: int, post_id: str, text: str) -> PublishedPost:
        publisher = self.for_account(account_id)
        if publisher.get_publishing_limit().posts_left <= 0:
            raise RateLimited("Đã hết hạn mức đăng bài trong 24 giờ")
        result = publisher.quote(post_id, text)
        account = self.get_account(account_id)
        account.post_count = (account.post_count or 0) + 1
        self.db.flush()
        return result

    def reply(self, account_id: int, to_post_id: str, text: str, image_url: str | None = None) -> PublishedPost:
        publisher = self.for_account(account_id)
        if publisher.get_publishing_limit().replies_left <= 0:
            raise RateLimited("Đã hết hạn mức trả lời trong 24 giờ")
        return publisher.reply(to_post_id, text, image_url)

    def publish_idea(self, account_id: int, idea_id: int) -> PublishedPost:
        idea = self.db.get(Idea, idea_id)
        if idea is None:
            raise IdeaNotFound(f"Không tìm thấy idea {idea_id}")
        # image_candidates thường là mô tả ảnh (do LLM sinh), chỉ URL mới đăng được.
        candidates = idea.image_candidates or []
        urls = [c for c in candidates if isinstance(c, str) and c.startswith(("http://", "https://"))]
        if candidates and not urls:
            raise ValidationFailed(f"Idea {idea_id} chưa có URL ảnh (image_candidates chỉ là mô tả)")
        self.get_account(account_id)
        # Claim nguyên tử: UPDATE ... WHERE is_executed = false giữ khoá dòng tới khi commit,
        # nên request song song sẽ thấy rowcount 0. Đăng lỗi → exception → rollback trả lại claim.
        executed_at = _utc(self.now()).replace(tzinfo=None)  # cột DateTime không tz → UTC naive
        claimed = self.db.execute(
            update(Idea)
            .where(Idea.id == idea_id, Idea.is_executed.is_(False))
            .values(is_executed=True, executed_at=executed_at)
            .execution_options(synchronize_session=False)
        ).rowcount
        if claimed != 1:
            raise IdeaAlreadyExecuted(f"Idea {idea_id} đã được đăng")
        result = self.publish(account_id, text=idea.content, image_urls=urls[:1])
        idea.is_executed = True
        idea.executed_at = executed_at
        self.db.flush()
        return result

    # --- kết nối -----------------------------------------------------------
    def connect_token(self, account_id: int, access_token: str, long_lived: bool = False) -> Account:
        account = self.get_account(account_id)
        if long_lived:
            info = auth.TokenInfo(access_token=access_token, expires_at=self.now() + LONG_LIVED_TTL)
        else:
            info = auth.exchange_long_lived(access_token)
        return self._save_token(account, info)

    def connect_oauth(self, state: str, code: str) -> Account:
        account_id = auth.verify_state(state)
        account = self.get_account(account_id)
        info = auth.exchange_code(code)
        return self._save_token(account, info)

    def _save_token(self, account: Account, info: "auth.TokenInfo") -> Account:
        user_id, username = auth.fetch_me(info.access_token)
        if _norm_username(username) != _norm_username(account.username):
            raise ValidationFailed(
                f"Token thuộc tài khoản @{_norm_username(username)}, không phải @{_norm_username(account.username)}"
            )
        account.threads_user_id = user_id
        account.access_token = info.access_token
        account.token_expires_at = info.expires_at
        account.token_refreshed_at = self.now()
        self.db.flush()
        return account
