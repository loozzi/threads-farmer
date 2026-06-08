from datetime import datetime
from typing import List

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    image_candidates: Mapped[List[str]] = mapped_column(
        JSON, nullable=True
    )  # Store as JSON string
    product_url: Mapped[str] = mapped_column(String(2048), nullable=True)

    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    scores: Mapped[dict] = mapped_column(JSON, nullable=True)  # Store as JSON string

    is_executed: Mapped[bool] = mapped_column(nullable=False, default=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    product_id: Mapped[str] = mapped_column(String(255), nullable=True)
