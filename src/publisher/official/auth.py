"""OAuth và quản lý access token cho Threads API chính thức."""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel

from src.core.config import settings
from src.publisher.base import ThreadsApiError, ValidationFailed
from src.publisher.official.client import GRAPH_ROOT, OfficialThreadsClient, raise_for_meta_error

AUTHORIZE_URL = "https://threads.net/oauth/authorize"
SCOPES: list[str] = [
    "threads_basic",
    "threads_content_publish",
    "threads_manage_replies",
    "threads_read_replies",
    "threads_manage_mentions",
    "threads_manage_insights",
    "threads_keyword_search",
    "threads_delete",
]
REFRESH_BEFORE = timedelta(days=7)
MIN_TOKEN_AGE = timedelta(hours=24)


class TokenInfo(BaseModel):
    access_token: str
    expires_at: datetime
    user_id: str | None = None


def _require_config() -> None:
    if not settings.THREADS_APP_ID or not settings.THREADS_APP_SECRET:
        raise ValidationFailed("Chưa cấu hình THREADS_APP_ID/THREADS_APP_SECRET")


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _sig(account_id: int) -> str:
    return hmac.new(settings.THREADS_APP_SECRET.encode(), str(account_id).encode(), hashlib.sha256).hexdigest()


def sign_state(account_id: int) -> str:
    _require_config()
    return f"{account_id}.{_sig(account_id)}"


def verify_state(state: str) -> int:
    _require_config()
    try:
        raw_id, sig = state.split(".", 1)
        account_id = int(raw_id)
    except ValueError as e:
        raise ValueError("state không hợp lệ") from e
    if not hmac.compare_digest(sig, _sig(account_id)):
        raise ValueError("state không hợp lệ")
    return account_id


def build_authorize_url(account_id: int) -> str:
    _require_config()
    params = {
        "client_id": settings.THREADS_APP_ID,
        "redirect_uri": settings.THREADS_REDIRECT_URI,
        "scope": ",".join(SCOPES),
        "response_type": "code",
        "state": sign_state(account_id),
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def _call(method: str, path: str, **kwargs) -> dict:
    try:
        response = httpx.request(method, f"{GRAPH_ROOT}{path}", timeout=30.0, **kwargs)
    except httpx.TransportError as e:
        raise ThreadsApiError(None, f"Lỗi kết nối Threads API: {e}") from e
    raise_for_meta_error(response)
    return response.json()


def _token_info(body: dict, user_id: str | None = None) -> TokenInfo:
    return TokenInfo(
        access_token=body["access_token"],
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=int(body.get("expires_in", 0))),
        user_id=user_id,
    )


def exchange_code(code: str) -> TokenInfo:
    _require_config()
    body = _call("POST", "/oauth/access_token", data={
        "client_id": settings.THREADS_APP_ID,
        "client_secret": settings.THREADS_APP_SECRET,
        "grant_type": "authorization_code",
        "redirect_uri": settings.THREADS_REDIRECT_URI,
        "code": code,
    })
    info = exchange_long_lived(body["access_token"])
    info.user_id = str(body["user_id"]) if body.get("user_id") is not None else None
    return info


def exchange_long_lived(short_token: str) -> TokenInfo:
    _require_config()
    body = _call("GET", "/access_token", params={
        "grant_type": "th_exchange_token",
        "client_secret": settings.THREADS_APP_SECRET,
        "access_token": short_token,
    })
    return _token_info(body)


def refresh(long_token: str) -> TokenInfo:
    body = _call("GET", "/refresh_access_token", params={
        "grant_type": "th_refresh_token",
        "access_token": long_token,
    })
    return _token_info(body)


def fetch_me(access_token: str) -> tuple[str, str]:
    with OfficialThreadsClient(access_token) as client:
        me = client.get("/me", {"fields": "id,username"})
    return str(me["id"]), me.get("username", "")


def needs_refresh(expires_at: datetime | None, refreshed_at: datetime | None, now: datetime) -> bool:
    if expires_at is None:
        return False
    now = _as_utc(now)
    if _as_utc(expires_at) - now >= REFRESH_BEFORE:
        return False
    return refreshed_at is None or now - _as_utc(refreshed_at) >= MIN_TOKEN_AGE
