from pydantic import BaseModel, Field


class ScoredIdea(BaseModel):
    relevance_score: float = Field(
        ..., ge=0.0, le=1.0, description="Caption relevance with product? natural?"
    )
    tone_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Is the tone of the idea positive and engaging?",
    )
    creativity_score: float = Field(
        ..., ge=0.0, le=1.0, description="How creative and unique is the idea?"
    )
    affiliate_naturalness_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Does the idea naturally incorporate the product without feeling forced?",
    )
    virality_hook_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Does the idea have a strong hook that can capture attention within the first few seconds?",
    )
    cta_clarity_score: float = Field(
        ..., ge=0.0, le=1.0, description="Is the call-to-action clear and compelling?"
    )
