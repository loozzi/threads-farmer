from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.threads import CreatePostRequest, HideReplyRequest, TextRequest
from src.publisher.base import (
    AccountInactive,
    AccountNotFound,
    AuthExpired,
    CapabilityNotSupported,
    IdeaAlreadyExecuted,
    IdeaNotFound,
    Page,
    PublishedPost,
    PublisherError,
    PublishingLimit,
    RateLimited,
    ThreadsApiError,
    ThreadsPost,
    ValidationFailed,
)
from src.publisher.service import PublisherService

router = APIRouter(prefix="/threads/{account_id}", tags=["Threads"])

LIMIT = Query(default=25, ge=1, le=100)


def get_service(db: Session = Depends(get_db)) -> PublisherService:
    return PublisherService(db)


# Thứ tự quan trọng: lớp con trước, PublisherError cuối cùng.
_STATUS: list[tuple[type[PublisherError], int]] = [
    (AccountNotFound, 404),
    (IdeaNotFound, 404),
    (AccountInactive, 409),
    (IdeaAlreadyExecuted, 409),
    (ValidationFailed, 422),
    (AuthExpired, 401),
    (RateLimited, 429),
    (CapabilityNotSupported, 501),
    (ThreadsApiError, 502),
]


def _status_for(exc: PublisherError) -> int:
    for cls, status in _STATUS:
        if isinstance(exc, cls):
            return status
    return 400


def register_publisher_error_handlers(app: FastAPI) -> None:
    async def handler(request: Request, exc: PublisherError) -> JSONResponse:
        return JSONResponse(status_code=_status_for(exc), content={"detail": str(exc)})

    app.add_exception_handler(PublisherError, handler)


# --- đăng bài ---------------------------------------------------------------
@router.post("/posts", response_model=PublishedPost)
def create_post(account_id: int, body: CreatePostRequest, svc: PublisherService = Depends(get_service)):
    return svc.publish(account_id, text=body.text, image_urls=body.image_urls, link_attachment=body.link_attachment)


@router.post("/posts/{post_id}/reply", response_model=PublishedPost)
def reply_post(account_id: int, post_id: str, body: TextRequest, svc: PublisherService = Depends(get_service)):
    return svc.reply(account_id, post_id, body.text)


@router.post("/posts/{post_id}/quote", response_model=PublishedPost)
def quote_post(account_id: int, post_id: str, body: TextRequest, svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).quote(post_id, body.text)


@router.post("/posts/{post_id}/repost", response_model=PublishedPost)
def repost_post(account_id: int, post_id: str, svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).repost(post_id)


@router.delete("/posts/{post_id}")
def delete_post(account_id: int, post_id: str, svc: PublisherService = Depends(get_service)):
    svc.for_account(account_id).delete(post_id)
    return {"deleted": post_id}


@router.post("/publish-idea/{idea_id}", response_model=PublishedPost)
def publish_idea(account_id: int, idea_id: int, svc: PublisherService = Depends(get_service)):
    return svc.publish_idea(account_id, idea_id)


# --- đọc --------------------------------------------------------------------
@router.get("/posts", response_model=Page[ThreadsPost])
def list_my_posts(account_id: int, limit: int = LIMIT, cursor: str | None = None,
                  svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_my_posts(limit, cursor)


@router.get("/posts/{post_id}/replies", response_model=Page[ThreadsPost])
def list_replies(account_id: int, post_id: str, limit: int = LIMIT, cursor: str | None = None,
                 svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_replies(post_id, limit, cursor)


@router.get("/posts/{post_id}/conversation", response_model=Page[ThreadsPost])
def list_conversation(account_id: int, post_id: str, limit: int = LIMIT, cursor: str | None = None,
                      svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_conversation(post_id, limit, cursor)


@router.post("/replies/{reply_id}/hide")
def hide_reply(account_id: int, reply_id: str, body: HideReplyRequest,
               svc: PublisherService = Depends(get_service)):
    svc.for_account(account_id).hide_reply(reply_id, body.hide)
    return {"reply_id": reply_id, "hidden": body.hide}


@router.get("/mentions", response_model=Page[ThreadsPost])
def list_mentions(account_id: int, limit: int = LIMIT, cursor: str | None = None,
                  svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_mentions(limit, cursor)


@router.get("/search", response_model=list[ThreadsPost])
def search(account_id: int, q: str = Query(..., min_length=1), limit: int = LIMIT,
           svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).search(q, limit)


@router.get("/posts/{post_id}/insights", response_model=dict[str, int])
def post_insights(account_id: int, post_id: str, svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_post_insights(post_id)


@router.get("/insights", response_model=dict[str, int])
def account_insights(account_id: int, svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_account_insights()


@router.get("/publishing-limit", response_model=PublishingLimit)
def publishing_limit(account_id: int, svc: PublisherService = Depends(get_service)):
    return svc.for_account(account_id).get_publishing_limit()
