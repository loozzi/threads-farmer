from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.common import Pagination
from src.api.schemas.post import PostResponse
from src.models.post import Post as PostModel

router = APIRouter(prefix="/posts", tags=["Posts"])

_SORTABLE = {"likes", "replies", "reposts", "quotes", "taken_at", "id"}


@router.get("", response_model=Pagination[PostResponse])
def list_posts(
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    username: str | None = None,
    sort_by: str = Query(default="taken_at", description="id | taken_at | likes | replies | reposts | quotes"),
    order: Literal["asc", "desc"] = "desc",
):
    query = db.query(PostModel)
    if username:
        query = query.filter(PostModel.username == username)

    col = getattr(PostModel, sort_by if sort_by in _SORTABLE else "taken_at")
    query = query.order_by(col.desc() if order == "desc" else col.asc())

    total = query.count()
    items = query.offset((page - 1) * size).limit(size).all()

    return Pagination(
        items=[PostResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )
