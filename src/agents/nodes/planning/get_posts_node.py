from typing import List, Literal
from sqlalchemy.orm import Session

from src.agents.schemas import PlanningState, Post
from src.core.database import db_session
from src.models import Post as PostModel

MEDIA_TYPE_MAP = {"Image": 1, "Carousel": 8, "Text": 19}

def get_posts(db: Session, limit: int = 100, like_ge: int = 100, post_type: Literal['Image', 'Text', 'Carousel', 'All'] = 'All') -> List[Post]:
    query = db.query(PostModel).filter(PostModel.likes >= like_ge)
    if post_type != 'All':
        query = query.filter(PostModel.media_type == MEDIA_TYPE_MAP[post_type])
    rows = query.order_by(
        PostModel.likes.desc(),
        PostModel.reposts.desc(),
        PostModel.reshares.desc(),
        PostModel.replies.desc(),
        PostModel.taken_at.desc(),
    ).limit(limit).all()
    return [Post.model_validate(row.__dict__) for row in rows]

def get_posts_node(state: PlanningState) -> dict:
    with db_session() as db:
        posts = get_posts(db, limit=50, like_ge=10)

    # TODO: Handle LLM self query datbase to get data
    return {"raw_posts": posts}