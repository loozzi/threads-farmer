from datetime import time

from sqlalchemy import (
    JSON, Boolean, Column, false, ForeignKey, Integer, String, Table, Text, Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.account import Account
from src.models.base import Base
from src.models.product import Product


persona_products = Table(
    "persona_products",
    Base.metadata,
    Column("persona_id", ForeignKey("personas.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
)


class Persona(Base):
    """Nhân vật ảo gắn với đúng một account Threads."""

    __tablename__ = "personas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    core_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    self_notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    self_notes_max_chars: Mapped[int] = mapped_column(Integer, nullable=False, default=2000, server_default="2000")
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Asia/Ho_Chi_Minh", server_default="Asia/Ho_Chi_Minh"
    )
    active_from: Mapped[time] = mapped_column(Time, nullable=False, default=time(7, 0), server_default="07:00:00")
    active_to: Mapped[time] = mapped_column(Time, nullable=False, default=time(23, 0), server_default="23:00:00")
    wake_min: Mapped[int] = mapped_column(Integer, nullable=False, default=20, server_default="20")
    wake_max: Mapped[int] = mapped_column(Integer, nullable=False, default=90, server_default="90")
    gap_min: Mapped[int] = mapped_column(Integer, nullable=False, default=10, server_default="10")
    gap_max: Mapped[int] = mapped_column(Integer, nullable=False, default=45, server_default="45")
    daily_posts: Mapped[list] = mapped_column(JSON, nullable=False, default=lambda: [1, 3])
    daily_replies: Mapped[list] = mapped_column(JSON, nullable=False, default=lambda: [5, 20])
    daily_comments: Mapped[list] = mapped_column(JSON, nullable=False, default=lambda: [5, 15])
    affiliate_window: Mapped[int] = mapped_column(Integer, nullable=False, default=5, server_default="5")
    affiliate_max_in_window: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    product_cooldown_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7, server_default="7")
    sensitive_topics: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    niche_keywords: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=15, server_default="15")
    reflect_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=22, server_default="22")
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    pause_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    account: Mapped[Account] = relationship(lazy="joined")
    products: Mapped[list[Product]] = relationship(secondary=persona_products)


# Alias cho tên trong kế hoạch.
PersonaProduct = persona_products


class PersonaNotesHistory(Base):
    """Bản self_notes **trước** mỗi lần thay đổi."""

    __tablename__ = "persona_notes_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    persona_id: Mapped[int] = mapped_column(
        ForeignKey("personas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False)  # agent | user | revert
