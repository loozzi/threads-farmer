from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.account import (
    AccountResponse,
    CreateAccountRequest,
    UpdateAccountRequest,
)
from src.api.schemas.common import Pagination
from src.models.account import Account as AccountModel

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("", response_model=Pagination[AccountResponse])
def list_accounts(
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    status: Literal["active", "inactive", "banned"] | None = None,
):
    query = db.query(AccountModel)
    if search:
        query = query.filter(
            or_(
                AccountModel.username.ilike(f"%{search}%"),
                AccountModel.display_name.ilike(f"%{search}%"),
            )
        )
    if status:
        query = query.filter(AccountModel.status == status)

    total = query.count()
    items = query.order_by(AccountModel.id).offset((page - 1) * size).limit(size).all()

    return Pagination(
        items=[AccountResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.get("/{account_id}", response_model=AccountResponse)
def get_account(account_id: int, db: Session = Depends(get_db)):
    account = db.get(AccountModel, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return AccountResponse.model_validate(account)


@router.post("", response_model=AccountResponse, status_code=201)
def create_account(req: CreateAccountRequest, db: Session = Depends(get_db)):
    exists = db.query(AccountModel).filter(AccountModel.username == req.username).first()
    if exists:
        raise HTTPException(status_code=409, detail=f"Username '{req.username}' đã tồn tại")
    account = AccountModel(**req.model_dump())
    db.add(account)
    db.commit()
    return AccountResponse.model_validate(account)


@router.put("/{account_id}", response_model=AccountResponse)
def update_account(account_id: int, req: UpdateAccountRequest, db: Session = Depends(get_db)):
    account = db.get(AccountModel, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    data = req.model_dump(exclude_unset=True)
    if "username" in data and data["username"] != account.username:
        exists = db.query(AccountModel).filter(AccountModel.username == data["username"]).first()
        if exists:
            raise HTTPException(status_code=409, detail=f"Username '{data['username']}' đã tồn tại")

    for key, value in data.items():
        setattr(account, key, value)
    db.commit()
    return AccountResponse.model_validate(account)


@router.delete("/{account_id}", status_code=204)
def delete_account(account_id: int, db: Session = Depends(get_db)):
    account = db.get(AccountModel, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    db.delete(account)
    db.commit()
