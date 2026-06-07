from typing import Optional
from sqlalchemy import BigInteger, Boolean, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    user_pk: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    caption: Mapped[str] = mapped_column(Text, nullable=False)
    accessibility_caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 1 = image, 8 = carousel, 19 = text only
    media_type: Mapped[int] = mapped_column(Integer, nullable=False, default=19)

    image_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    carousel_media: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    likes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replies: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reposts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quotes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reshares: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=0)

    # Stored as JSON — shape: { reply_count, has_replies, root_post, ... }
    thread_info: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    taken_at: Mapped[int] = mapped_column(BigInteger, nullable=False)

    def __repr__(self) -> str:
        return f"<Post post_id={self.post_id!r} username={self.username!r}>"
