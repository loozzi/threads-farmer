from datetime import datetime, timedelta, timezone
from typing import List, Literal

from sqlalchemy.orm import Session

from src.agents.schemas import PlanningState, Post
from src.core.database import db_session
from src.models import Post as PostModel

MEDIA_TYPE_MAP = {"Image": 1, "Carousel": 8, "Text": 19}


def get_posts(
    db: Session,
    limit: int = 80,
    like_ge: int = 10,
    days_back: int = 30,
    post_type: Literal["Image", "Text", "Carousel", "All"] = "All",
) -> List[Post]:
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=days_back)
    cutoff_ts = int(cutoff.timestamp())

    query = db.query(PostModel).filter(
        PostModel.likes >= like_ge,
        PostModel.taken_at >= cutoff_ts,
    )
    if post_type != "All":
        query = query.filter(PostModel.media_type == MEDIA_TYPE_MAP[post_type])

    # Weight replies and reposts higher than likes — they signal deeper resonance
    rows = query.order_by(
        PostModel.replies.desc(),
        PostModel.reposts.desc(),
        PostModel.likes.desc(),
        PostModel.taken_at.desc(),
    ).limit(limit).all()
    return [Post.model_validate(row.__dict__) for row in rows]


def get_posts_by_ids(db: Session, ids: list[int]) -> List[Post]:
    rows = db.query(PostModel).filter(PostModel.id.in_(ids)).all()
    return [Post.model_validate(row.__dict__) for row in rows]


def get_posts_node(state: PlanningState) -> dict:
    selected_ids = state.get("selected_post_ids") or []
    with db_session() as db:
        posts = get_posts_by_ids(db, selected_ids) if selected_ids else get_posts(db)
    return {"raw_posts": posts}