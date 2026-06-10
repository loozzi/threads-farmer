from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Float, cast, or_
from sqlalchemy.orm import Session

from src.agents.graphs.planning_graph import graph as planning_graph
from src.agents.nodes.planning.scoring_idea_node import ScoredIdeaItem
from src.agents.schemas import Idea as IdeaSchema
from src.agents.utils.token_tracker import summarize_token_usage, write_token_log
from src.api.deps import get_db
from src.api.schemas.common import Pagination
from src.api.schemas.idea import (
    BulkDeleteRequest,
    GenerateRequest,
    GenerateResponse,
    IdeaResponse,
)
from src.models.idea import Idea as IdeaModel

router = APIRouter(prefix="/ideas", tags=["Ideas"])

SCORE_FIELDS = {
    "relevance_score",
    "tone_score",
    "creativity_score",
    "affiliate_naturalness_score",
    "virality_hook_score",
    "cta_clarity_score",
}


@router.post("/generate", response_model=GenerateResponse)
async def generate_ideas(req: GenerateRequest, db: Session = Depends(get_db)):
    result = await planning_graph.ainvoke({
        "profile_id": req.profile_id,
        "idea_limit": req.idea_limit,
        "idea_style": req.idea_style,
        "selected_post_ids": req.post_ids,
        "token_usage": [],
    })

    ideas: list[IdeaSchema] = result["ideas"]
    scored_ideas: list[ScoredIdeaItem] = result["scored_ideas"]
    token_usage: list[dict] = result.get("token_usage", [])

    write_token_log(req.profile_id, token_usage)

    orm_ideas: list[IdeaModel] = []
    for idea, scored in zip(ideas, scored_ideas):
        scores = (
            {k: v for k, v in scored.items() if k != "idea_title"}
            if isinstance(scored, dict)
            else scored.model_dump(exclude={"idea_title"})
        )
        orm_idea = IdeaModel(
            profile_id=req.profile_id,
            title=idea.title,
            category=idea.category,
            content=idea.content,
            image_candidates=idea.image_candidates,
            product_url=idea.product_url,
            scheduled_at=idea.scheduled_at,
            scores=scores,
        )
        db.add(orm_idea)
        orm_ideas.append(orm_idea)

    db.commit()

    return GenerateResponse(
        generated=len(orm_ideas),
        ideas=[IdeaResponse.model_validate(i) for i in orm_ideas],
        token_summary=summarize_token_usage(token_usage),
    )


@router.get("", response_model=Pagination[IdeaResponse])
def list_ideas(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    profile_id: str | None = None,
    category: Literal["Image", "Text", "Carousel"] | None = None,
    is_executed: bool | None = None,
    search: str | None = None,
    sort_by: str = Query(default="id", description="id | scheduled_at | relevance_score | tone_score | creativity_score | affiliate_naturalness_score | virality_hook_score | cta_clarity_score"),
    order: Literal["asc", "desc"] = "desc",
):
    query = db.query(IdeaModel)

    if profile_id:
        query = query.filter(IdeaModel.profile_id == profile_id)
    if category:
        query = query.filter(IdeaModel.category == category)
    if is_executed is not None:
        query = query.filter(IdeaModel.is_executed == is_executed)
    if search:
        query = query.filter(
            or_(
                IdeaModel.title.ilike(f"%{search}%"),
                IdeaModel.content.ilike(f"%{search}%"),
            )
        )

    if sort_by in SCORE_FIELDS:
        col = cast(IdeaModel.scores[sort_by], Float)
    elif sort_by == "scheduled_at":
        col = IdeaModel.scheduled_at
    else:
        col = IdeaModel.id

    query = query.order_by(col.desc() if order == "desc" else col.asc())

    total = query.count()
    items = query.offset((page - 1) * size).limit(size).all()

    return Pagination(
        items=[IdeaResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.post("/bulk-delete")
def bulk_delete_ideas(req: BulkDeleteRequest, db: Session = Depends(get_db)):
    """Xoá nhiều idea theo danh sách ID. Trả về số bản ghi đã xoá."""
    deleted = (
        db.query(IdeaModel)
        .filter(IdeaModel.id.in_(req.ids))
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"deleted": deleted}


@router.get("/{idea_id}", response_model=IdeaResponse)
def get_idea(idea_id: int, db: Session = Depends(get_db)):
    idea = db.get(IdeaModel, idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    return IdeaResponse.model_validate(idea)


@router.delete("/{idea_id}", status_code=204)
def delete_idea(idea_id: int, db: Session = Depends(get_db)):
    idea = db.get(IdeaModel, idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    db.delete(idea)
    db.commit()


@router.patch("/{idea_id}/execute", response_model=IdeaResponse)
def mark_executed(idea_id: int, db: Session = Depends(get_db)):
    """Đánh dấu idea đã được đăng lên Threads."""
    idea = db.get(IdeaModel, idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    if idea.is_executed:
        raise HTTPException(status_code=409, detail="Idea already marked as executed")
    idea.is_executed = True
    idea.executed_at = datetime.now(timezone.utc)
    db.commit()
    return IdeaResponse.model_validate(idea)
