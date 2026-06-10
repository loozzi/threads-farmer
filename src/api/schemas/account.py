from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AccountStatus = Literal["active", "inactive", "banned"]


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str | None = None
    cookie: str | None = None
    added_at: datetime
    post_count: int
    style: str | None = None
    status: str


class CreateAccountRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    display_name: str | None = Field(default=None, max_length=255)
    cookie: str | None = None
    post_count: int = Field(default=0, ge=0)
    style: str | None = None
    status: AccountStatus = "active"


class UpdateAccountRequest(BaseModel):
    """Chỉ các field được gửi lên mới bị thay đổi (partial update)."""

    username: str | None = Field(default=None, min_length=1, max_length=255)
    display_name: str | None = Field(default=None, max_length=255)
    cookie: str | None = None
    post_count: int | None = Field(default=None, ge=0)
    style: str | None = None
    status: AccountStatus | None = None
