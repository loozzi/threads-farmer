from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Idea(BaseModel):
    title: str = Field(
        ...,
        max_length=512,
        description="A concise and catchy title for the content idea.",
    )
    category: Literal["Image", "Text", "Carousel"] = Field(
        ..., description="The type of content idea."
    )
    content: str = Field(..., description="The main content of the idea.")
    image_candidates: List[str] | None = Field(
        None,
        description="A list of candidate image accessibility options for the idea.",
    )
    product_url: Optional[str] = Field(
        None, description="The URL of the product being promoted."
    )
    scheduled_at: Optional[datetime] = Field(
        None, description="The time at which the idea is scheduled to be published."
    )
