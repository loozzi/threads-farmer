"""Schema quản lý persona và hàng chờ duyệt. Không bao giờ chứa token."""
from datetime import datetime, time
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Range = list[int]


def _check_range(name: str, value: Range) -> None:
    if len(value) != 2 or value[0] < 0 or value[0] > value[1]:
        raise ValueError(f"{name} phải là [min, max] với 0 <= min <= max")


class PersonaSettings(BaseModel):
    """Toàn bộ cấu hình hiệu lực của một persona — dùng để kiểm tra sau khi gộp bản PATCH."""

    core_prompt: str = Field(min_length=1)
    self_notes: str = ""
    self_notes_max_chars: int = Field(default=2000, ge=1)
    timezone: str = "Asia/Ho_Chi_Minh"
    active_from: time = time(7, 0)
    active_to: time = time(23, 0)
    wake_min: int = Field(default=20, ge=1)
    wake_max: int = Field(default=90, ge=1)
    gap_min: int = Field(default=10, ge=0)
    gap_max: int = Field(default=45, ge=0)
    daily_posts: Range = Field(default_factory=lambda: [1, 3])
    daily_replies: Range = Field(default_factory=lambda: [5, 20])
    daily_comments: Range = Field(default_factory=lambda: [5, 15])
    affiliate_window: int = Field(default=5, ge=1)
    affiliate_max_in_window: int = Field(default=1, ge=0)
    product_cooldown_days: int = Field(default=7, ge=0)
    sensitive_topics: list[str] = Field(default_factory=list)
    niche_keywords: list[str] = Field(default_factory=list)
    max_steps: int = Field(default=15, ge=1, le=50)
    reflect_hour: int = Field(default=22, ge=0, le=23)
    llm_model: str | None = None

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"timezone không hợp lệ: {v}") from e
        return v

    @model_validator(mode="after")
    def _ranges(self):
        if self.wake_min > self.wake_max:
            raise ValueError("wake_min phải <= wake_max")
        if self.gap_min > self.gap_max:
            raise ValueError("gap_min phải <= gap_max")
        for name in ("daily_posts", "daily_replies", "daily_comments"):
            _check_range(name, getattr(self, name))
        if len(self.self_notes) > self.self_notes_max_chars:
            raise ValueError("self_notes vượt quá self_notes_max_chars")
        return self


SETTINGS_FIELDS = tuple(PersonaSettings.model_fields)


class PersonaCreate(PersonaSettings):
    account_id: int


class PersonaUpdate(BaseModel):
    """Partial update: chỉ field được gửi mới đổi; kiểm tra lại sau khi gộp với giá trị hiện tại."""

    core_prompt: str | None = None
    self_notes: str | None = None
    self_notes_max_chars: int | None = None
    timezone: str | None = None
    active_from: time | None = None
    active_to: time | None = None
    wake_min: int | None = None
    wake_max: int | None = None
    gap_min: int | None = None
    gap_max: int | None = None
    daily_posts: Range | None = None
    daily_replies: Range | None = None
    daily_comments: Range | None = None
    affiliate_window: int | None = None
    affiliate_max_in_window: int | None = None
    product_cooldown_days: int | None = None
    sensitive_topics: list[str] | None = None
    niche_keywords: list[str] | None = None
    max_steps: int | None = None
    reflect_hour: int | None = None
    llm_model: str | None = None
    paused: bool | None = None


class PersonaOut(PersonaSettings):
    id: int
    account_id: int
    username: str
    paused: bool
    pause_reason: str | None = None
    product_ids: list[int]
    created_at: datetime


class ProductIds(BaseModel):
    product_ids: list[int]


class NotesHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notes: str
    source: str
    created_at: datetime


class ActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    target_post_id: str | None = None
    counterpart_username: str | None = None
    text: str | None = None
    product_id: int | None = None
    result_post_id: str | None = None
    detail: dict
    created_at: datetime


ApprovalStatus = Literal["pending", "approved", "rejected", "expired", "failed"]


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    persona_id: int
    kind: str
    target_post_id: str | None = None
    text: str
    edited_text: str | None = None
    product_id: int | None = None
    reason: str
    agent_note: str | None = None
    status: str
    result_post_id: str | None = None
    error: str | None = None
    decided_at: datetime | None = None
    expires_at: datetime
    created_at: datetime


class ApproveRequest(BaseModel):
    edited_text: str | None = Field(default=None, min_length=1)
