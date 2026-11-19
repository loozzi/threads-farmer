from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AgentAction(Base):
    """Nhật ký hành động của persona; cũng là nguồn đếm ngân sách ngày."""

    __tablename__ = "agent_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    persona_id: Mapped[int] = mapped_column(
        ForeignKey("personas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # post | reply | comment | queued | refused | notes | wake | error
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    target_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    counterpart_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    result_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )


class Interaction(Base):
    """Một lượt trao đổi với người khác (reply/comment) — nguồn cho recall."""

    __tablename__ = "interactions"
    __table_args__ = (Index("ix_interactions_persona_user", "persona_id", "counterpart_username"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id", ondelete="CASCADE"), nullable=False)
    counterpart_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    their_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    their_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    our_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    our_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class DailyBudget(Base):
    """Mục tiêu ngày đã rút ngẫu nhiên cho từng loại hành động."""

    __tablename__ = "daily_budgets"
    __table_args__ = (UniqueConstraint("persona_id", "date", name="uq_daily_budgets_persona_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    posts: Mapped[int] = mapped_column(Integer, nullable=False)
    replies: Mapped[int] = mapped_column(Integer, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, nullable=False)
