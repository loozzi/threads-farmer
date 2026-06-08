from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Post(BaseModel):
    post_id: str = Field(..., description="Post id")
    code: str = Field(..., description="Post code")
    username: str = Field(..., description="Username")
    user_pk: str = Field(..., description="User primary key")
    is_verified: bool = Field(..., description="Verified status")
    caption: str = Field(..., description="Caption of post")
    accessibility_caption: Optional[str] = None
    media_type: Literal[1, 8, 19] = 19
    # 1 = image, 8 = carousel, 19 = text only
    image_url: Optional[str] = None
    carousel_media: List[dict] = []
    likes: int = 0
    replies: int = 0
    reposts: int = 0
    quotes: int = 0
    reshares: Optional[int] = 0
    thread_info: dict = Field(default_factory=dict)
    taken_at: int = Field(..., description="Time post thread")
