from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class IdeaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_id: str
    title: str
    category: str
    content: str
    image_candidates: list[str] | None = None
    product_url: str | None = None
    scheduled_at: datetime | None = None
    scores: dict | None = None
    is_executed: bool
    executed_at: datetime | None = None
    product_id: str | None = None


class GenerateRequest(BaseModel):
    profile_id: str
    idea_limit: int = Field(default=10, ge=1, le=30)
    idea_style: str = ""
    post_ids: list[int] = Field(
        default_factory=list,
        description="DB IDs của posts muốn phân tích. Để trống = tự động chọn theo engagement.",
    )


class BulkDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1)


class GenerateResponse(BaseModel):
    generated: int
    ideas: list[IdeaResponse]
    token_summary: str
