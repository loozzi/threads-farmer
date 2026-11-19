from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.persona import ApprovalOut, ApprovalStatus, ApproveRequest
from src.persona_agent.approvals import ApprovalNotFound, ApprovalNotPending, ApprovalService
from src.publisher.service import PublisherService

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def get_approval_service(db: Session = Depends(get_db)) -> ApprovalService:
    return ApprovalService(db, PublisherService(db, now=_now), now=_now)


def _raise(e: Exception):
    if isinstance(e, ApprovalNotFound):
        raise HTTPException(404, str(e)) from e
    raise HTTPException(409, str(e)) from e


@router.get("", response_model=list[ApprovalOut])
def list_approvals(status: ApprovalStatus | None = "pending", persona_id: int | None = None,
                   svc: ApprovalService = Depends(get_approval_service)):
    return svc.list(status=status, persona_id=persona_id)


@router.post("/{item_id}/approve", response_model=ApprovalOut)
def approve(item_id: int, body: ApproveRequest | None = None, svc: ApprovalService = Depends(get_approval_service)):
    try:
        # Lỗi Meta không phải lỗi HTTP: trả 200 với status="failed" và error.
        return svc.approve(item_id, edited_text=body.edited_text if body else None).item
    except (ApprovalNotFound, ApprovalNotPending) as e:
        _raise(e)


@router.post("/{item_id}/reject", response_model=ApprovalOut)
def reject(item_id: int, svc: ApprovalService = Depends(get_approval_service)):
    try:
        return svc.reject(item_id)
    except (ApprovalNotFound, ApprovalNotPending) as e:
        _raise(e)
