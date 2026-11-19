from pydantic import BaseModel, Field


class CreatePostRequest(BaseModel):
    text: str | None = Field(default=None, description="Tối đa 500 ký tự")
    image_urls: list[str] = Field(default_factory=list, description="0 = text, 1 = ảnh, 2–20 = carousel")
    link_attachment: str | None = Field(default=None, description="Link preview (chỉ bài text)")


class TextRequest(BaseModel):
    text: str = Field(..., min_length=1)


class HideReplyRequest(BaseModel):
    hide: bool = True


class ConnectTokenRequest(BaseModel):
    access_token: str = Field(..., min_length=1)
    long_lived: bool = False


class AuthUrlResponse(BaseModel):
    url: str
