from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.persona import (
    SETTINGS_FIELDS, ActionOut, NotesHistoryOut, PersonaCreate, PersonaOut, PersonaSettings, PersonaUpdate,
    ProductIds,
)
from src.models import Account, AgentAction, Persona, PersonaNotesHistory, Product
from src.persona_agent import memory
from src.persona_agent.timeutil import as_utc

router = APIRouter(prefix="/personas", tags=["Personas"])

ACTIONS_MAX_LIMIT = 200


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _out(p: Persona) -> PersonaOut:
    return PersonaOut(
        **{f: getattr(p, f) for f in SETTINGS_FIELDS},
        id=p.id, account_id=p.account_id, username=p.account.username, paused=p.paused,
        pause_reason=p.pause_reason, product_ids=[x.id for x in p.products], created_at=p.created_at,
    )


def _get(db: Session, persona_id: int) -> Persona:
    p = db.get(Persona, persona_id)
    if p is None:
        raise HTTPException(404, "Persona không tồn tại")
    return p


@router.post("", response_model=PersonaOut, status_code=201)
def create_persona(body: PersonaCreate, db: Session = Depends(get_db)):
    if db.get(Account, body.account_id) is None:
        raise HTTPException(404, "Account không tồn tại")
    if db.scalar(select(Persona.id).where(Persona.account_id == body.account_id)) is not None:
        raise HTTPException(409, "Account đã có persona")
    p = Persona(account_id=body.account_id, **body.model_dump(include=set(SETTINGS_FIELDS)))
    db.add(p)
    db.flush()
    db.refresh(p)
    return _out(p)


@router.get("", response_model=list[PersonaOut])
def list_personas(db: Session = Depends(get_db)):
    return [_out(p) for p in db.scalars(select(Persona).order_by(Persona.id)).unique().all()]


@router.get("/{persona_id}", response_model=PersonaOut)
def get_persona(persona_id: int, db: Session = Depends(get_db)):
    return _out(_get(db, persona_id))


@router.patch("/{persona_id}", response_model=PersonaOut)
def update_persona(persona_id: int, body: PersonaUpdate, db: Session = Depends(get_db)):
    p = _get(db, persona_id)
    changes = body.model_dump(exclude_unset=True)
    paused = changes.pop("paused", None)
    merged = {f: getattr(p, f) for f in SETTINGS_FIELDS} | changes
    try:
        valid = PersonaSettings.model_validate(merged)
    except ValidationError as e:
        raise RequestValidationError(e.errors(include_url=False, include_context=False)) from e
    for field in changes:
        if field != "self_notes":
            setattr(p, field, getattr(valid, field))
    if "self_notes" in changes and valid.self_notes != (p.self_notes or ""):
        memory.set_self_notes(db, p, valid.self_notes, "user", _now())
    if paused is True and not p.paused:
        memory.pause_persona(db, p, "tạm dừng qua API")
    elif paused is False:
        memory.resume_persona(db, p)
    db.flush()
    return _out(p)


@router.delete("/{persona_id}", status_code=204)
def delete_persona(persona_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, persona_id))
    db.flush()
    return Response(status_code=204)


@router.put("/{persona_id}/products", response_model=PersonaOut)
def set_products(persona_id: int, body: ProductIds, db: Session = Depends(get_db)):
    p = _get(db, persona_id)
    ids = list(dict.fromkeys(body.product_ids))
    products = db.scalars(select(Product).where(Product.id.in_(ids))).all() if ids else []
    if len(products) != len(ids):
        missing = sorted(set(ids) - {x.id for x in products})
        raise HTTPException(404, f"Product không tồn tại: {missing}")
    by_id = {x.id: x for x in products}
    p.products = [by_id[i] for i in ids]
    db.flush()
    return _out(p)


@router.get("/{persona_id}/notes-history", response_model=list[NotesHistoryOut])
def notes_history(persona_id: int, db: Session = Depends(get_db)):
    _get(db, persona_id)
    return db.scalars(select(PersonaNotesHistory).where(PersonaNotesHistory.persona_id == persona_id)
                      .order_by(PersonaNotesHistory.id.desc())).all()


@router.post("/{persona_id}/notes-history/{history_id}/revert", response_model=PersonaOut)
def revert_notes(persona_id: int, history_id: int, db: Session = Depends(get_db)):
    p = _get(db, persona_id)
    try:
        memory.revert_self_notes(db, p, history_id, _now())
    except LookupError as e:
        raise HTTPException(404, "Bản ghi lịch sử không tồn tại") from e
    return _out(p)


@router.get("/{persona_id}/actions", response_model=list[ActionOut])
def list_actions(persona_id: int, kind: str | None = None, since: datetime | None = None,
                 limit: int = Query(default=50, ge=1, le=ACTIONS_MAX_LIMIT), db: Session = Depends(get_db)):
    _get(db, persona_id)
    q = select(AgentAction).where(AgentAction.persona_id == persona_id)
    if kind:
        q = q.where(AgentAction.kind == kind)
    actions = db.scalars(q).all()
    if since is not None:
        actions = [a for a in actions if as_utc(a.created_at) >= as_utc(since)]
    actions = sorted(actions, key=lambda a: (as_utc(a.created_at), a.id), reverse=True)
    return actions[:limit]
