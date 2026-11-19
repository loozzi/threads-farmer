"""Kiểu dữ liệu, exceptions và interface chung cho mọi backend đăng bài Threads.

`ThreadsPost` ở đây là kiểu thứ tư tên gần giống `Post` — không nhầm với
`src/crawler/threads/schemas/threads.py`, `src/agents/schemas/post.py`, `src/models/post.py`.
"""

from datetime import datetime
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ThreadsPost(BaseModel):
    id: str
    text: str | None = None
    username: str | None = None
    permalink: str | None = None
    timestamp: datetime | None = None
    media_type: str | None = None
    media_url: str | None = None
    has_replies: bool | None = None
    replied_to_id: str | None = None
    root_post_id: str | None = None
    is_reply: bool | None = None
    hide_status: str | None = None


class PublishedPost(BaseModel):
    id: str
    permalink: str | None = None


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None


class PublishingLimit(BaseModel):
    post_used: int
    post_total: int
    reply_used: int
    reply_total: int

    @property
    def posts_left(self) -> int:
        return max(self.post_total - self.post_used, 0)

    @property
    def replies_left(self) -> int:
        return max(self.reply_total - self.reply_used, 0)


# ── Exceptions ────────────────────────────────────────────────────────────────
class PublisherError(Exception):
    """Lỗi gốc của publisher."""


class AuthExpired(PublisherError):
    """Tài khoản chưa kết nối hoặc token không còn hợp lệ."""


class RateLimited(PublisherError):
    """Vượt hạn mức của Threads."""


class CapabilityNotSupported(PublisherError):
    """Backend không hỗ trợ thao tác này."""


class ThreadsApiError(PublisherError):
    def __init__(self, code: int | None, message: str):
        super().__init__(f"[{code}] {message}" if code is not None else message)
        self.code = code
        self.message = message


class AccountNotFound(PublisherError):
    pass


class AccountInactive(PublisherError):
    pass


class IdeaNotFound(PublisherError):
    pass


class IdeaAlreadyExecuted(PublisherError):
    pass


class ValidationFailed(PublisherError):
    pass


# ── Interface ────────────────────────────────────────────────────────────────
class ThreadsPublisher(Protocol):
    def publish_text(self, text: str, link_attachment: str | None = None) -> PublishedPost: ...
    def publish_image(self, image_url: str, text: str | None = None) -> PublishedPost: ...
    def publish_carousel(self, image_urls: list[str], text: str | None = None) -> PublishedPost: ...
    def reply(self, to_post_id: str, text: str, image_url: str | None = None) -> PublishedPost: ...
    def quote(self, post_id: str, text: str) -> PublishedPost: ...
    def repost(self, post_id: str) -> PublishedPost: ...
    def delete(self, post_id: str) -> None: ...

    def get_my_posts(self, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]: ...
    def get_replies(self, post_id: str, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]: ...
    def get_conversation(self, post_id: str, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]: ...
    def hide_reply(self, reply_id: str, hide: bool = True) -> None: ...
    def get_mentions(self, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]: ...
    def search(self, query: str, limit: int = 25) -> list[ThreadsPost]: ...

    def get_post_insights(self, post_id: str) -> dict[str, int]: ...
    def get_account_insights(self) -> dict[str, int]: ...
    def get_publishing_limit(self) -> PublishingLimit: ...

    def like(self, post_id: str) -> None: ...
    def follow(self, user_id: str) -> None: ...
