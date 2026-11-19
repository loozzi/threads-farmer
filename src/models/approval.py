from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class ApprovalItem(Base):
    """Bản nháp chờ người duyệt (affiliate / nhạy cảm / agent tự đánh dấu)."""

    __tablename__ = "approval_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    persona_id: Mapped[int] = mapped_column(
        ForeignKey("personas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # post | reply
    target_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(20), nullable=False)  # affiliate | sensitive | agent_flag
    agent_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # pending | approved | rejected | expired | failed
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending", index=True)
    edited_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Các cặp "<chat_id>:<message_id>" ngăn bằng dấu phẩy (gửi tới mọi admin chat).
    telegram_message_id: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Lúc tin Telegram đã được sửa thành kết quả cuối (để đồng bộ quyết định từ API/hết hạn).
    telegram_finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
