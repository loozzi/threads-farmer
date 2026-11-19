from fastapi import APIRouter, Depends, HTTPException

from src.api.routers.threads import get_service
from src.api.schemas.account import AccountResponse
from src.api.schemas.threads import AuthUrlResponse, ConnectTokenRequest
from src.publisher.official import auth
from src.publisher.service import PublisherService

router = APIRouter(prefix="/threads/auth", tags=["Threads Auth"])


@router.get("/callback", response_model=AccountResponse)
def oauth_callback(code: str, state: str, svc: PublisherService = Depends(get_service)):
    try:
        auth.verify_state(state)
    except ValueError:
        raise HTTPException(status_code=400, detail="state không hợp lệ")
    return svc.connect_oauth(state, code)


@router.get("/{account_id}/url", response_model=AuthUrlResponse)
def authorize_url(account_id: int, svc: PublisherService = Depends(get_service)):
    svc.get_account(account_id)
    return {"url": auth.build_authorize_url(account_id)}


@router.post("/{account_id}/token", response_model=AccountResponse)
def connect_token(account_id: int, body: ConnectTokenRequest, svc: PublisherService = Depends(get_service)):
    return svc.connect_token(account_id, body.access_token, body.long_lived)
