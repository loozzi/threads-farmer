from pydantic import BaseModel, ConfigDict


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    post_id: str
    username: str
    caption: str
    media_type: int
    likes: int
    replies: int
    reposts: int
    quotes: int
    taken_at: int
