import operator
from typing import Annotated, Any, List

from langgraph.graph import MessagesState

from src.agents.schemas.idea import Idea
from src.agents.schemas.post import Post
from src.agents.schemas.product import Product
from src.agents.schemas.scored_idea import ScoredIdea


class PlanningState(MessagesState):
    profile_id: str
    idea_limit: int
    idea_style: str
    selected_post_ids: List[int]

    raw_posts: List[Post]
    raw_products: List[Product]
    profile_posts: List[Post]

    profile_insight: str | None
    social_insight: str | None

    ideas: List[Idea]
    scored_ideas: List[ScoredIdea]

    token_usage: Annotated[List[dict], operator.add]
