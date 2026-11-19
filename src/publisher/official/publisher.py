"""Cài đặt `ThreadsPublisher` bằng Threads API chính thức."""

import time
from typing import Callable

from src.publisher.base import (
    CapabilityNotSupported,
    Page,
    PublishedPost,
    PublishingLimit,
    PublisherError,
    ThreadsApiError,
    ThreadsPost,
    ValidationFailed,
)
from src.publisher.official.client import OfficialThreadsClient

MAX_TEXT_LEN = 500
CAROUSEL_MIN, CAROUSEL_MAX = 2, 20
POST_FIELDS = (
    "id,text,username,permalink,timestamp,media_type,media_url,"
    "has_replies,is_reply,hide_status,replied_to,root_post"
)
POST_METRICS = "views,likes,replies,reposts,quotes,shares"
ACCOUNT_METRICS = "views,likes,replies,reposts,quotes,followers_count"


def _check_text(text: str | None, required: bool) -> None:
    if text is None or not text.strip():
        if required:
            raise ValidationFailed("Nội dung không được để trống")
        return
    if len(text) > MAX_TEXT_LEN:
        raise ValidationFailed(f"Nội dung dài {len(text)} ký tự, tối đa {MAX_TEXT_LEN}")


def _to_post(raw: dict) -> ThreadsPost:
    data = {k: v for k, v in raw.items() if k not in ("replied_to", "root_post")}
    if isinstance(raw.get("replied_to"), dict):
        data["replied_to_id"] = raw["replied_to"].get("id")
    if isinstance(raw.get("root_post"), dict):
        data["root_post_id"] = raw["root_post"].get("id")
    return ThreadsPost.model_validate(data)


def _to_page(body: dict) -> Page[ThreadsPost]:
    paging = body.get("paging") or {}
    cursor = (paging.get("cursors") or {}).get("after") if paging.get("next") else None
    return Page[ThreadsPost](items=[_to_post(r) for r in body.get("data", [])], next_cursor=cursor)


def _to_metrics(body: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for m in body.get("data", []):
        if m.get("total_value"):
            out[m["name"]] = m["total_value"].get("value", 0)
        elif m.get("values"):
            out[m["name"]] = m["values"][0].get("value", 0)
    return out


class OfficialPublisher:
    def __init__(
        self,
        client: OfficialThreadsClient,
        user_id: str,
        *,
        poll_interval: float = 3.0,
        poll_timeout: float = 60.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._c = client
        self._uid = user_id
        self._poll_interval = poll_interval
        self._poll_timeout = poll_timeout
        self._sleep = sleep

    # ── Đăng bài ──────────────────────────────────────────────────────────────
    def _create_container(self, **fields) -> str:
        data = {k: v for k, v in fields.items() if v is not None}
        return self._c.post(f"/{self._uid}/threads", data)["id"]

    def _wait_ready(self, container_id: str) -> None:
        waited = 0.0
        while True:
            body = self._c.get(f"/{container_id}", {"fields": "status,error_message"})
            status = body.get("status")
            if status in ("FINISHED", "PUBLISHED"):
                return
            if status in ("ERROR", "EXPIRED"):
                raise ThreadsApiError(None, body.get("error_message") or f"Container {status}")
            if waited >= self._poll_timeout:
                raise ThreadsApiError(None, f"container timeout sau {self._poll_timeout:.0f}s")
            self._sleep(self._poll_interval)
            waited += self._poll_interval

    def _publish(self, container_id: str) -> PublishedPost:
        post_id = self._c.post(f"/{self._uid}/threads_publish", {"creation_id": container_id})["id"]
        permalink = None
        try:
            permalink = self._c.get(f"/{post_id}", {"fields": "permalink"}).get("permalink")
        except PublisherError:
            pass
        return PublishedPost(id=post_id, permalink=permalink)

    def _post(self, *, text: str | None, image_url: str | None = None, **extra) -> PublishedPost:
        media_type = "IMAGE" if image_url else "TEXT"
        cid = self._create_container(media_type=media_type, text=text, image_url=image_url, **extra)
        if image_url:
            self._wait_ready(cid)
        return self._publish(cid)

    def publish_text(self, text: str, link_attachment: str | None = None) -> PublishedPost:
        _check_text(text, required=True)
        return self._post(text=text, link_attachment=link_attachment)

    def publish_image(self, image_url: str, text: str | None = None) -> PublishedPost:
        _check_text(text, required=False)
        return self._post(text=text, image_url=image_url)

    def publish_carousel(self, image_urls: list[str], text: str | None = None) -> PublishedPost:
        if not CAROUSEL_MIN <= len(image_urls) <= CAROUSEL_MAX:
            raise ValidationFailed(f"Carousel cần {CAROUSEL_MIN}–{CAROUSEL_MAX} ảnh, nhận {len(image_urls)}")
        _check_text(text, required=False)
        children = [
            self._create_container(media_type="IMAGE", image_url=url, is_carousel_item="true")
            for url in image_urls
        ]
        for cid in children:
            self._wait_ready(cid)
        parent = self._create_container(media_type="CAROUSEL", children=",".join(children), text=text)
        self._wait_ready(parent)
        return self._publish(parent)

    def reply(self, to_post_id: str, text: str, image_url: str | None = None) -> PublishedPost:
        _check_text(text, required=True)
        return self._post(text=text, image_url=image_url, reply_to_id=to_post_id)

    def quote(self, post_id: str, text: str) -> PublishedPost:
        _check_text(text, required=True)
        return self._post(text=text, quote_post_id=post_id)

    def repost(self, post_id: str) -> PublishedPost:
        return PublishedPost(id=self._c.post(f"/{post_id}/repost")["id"])

    def delete(self, post_id: str) -> None:
        self._c.delete(f"/{post_id}")

    # ── Đọc ───────────────────────────────────────────────────────────────────
    def _page(self, path: str, limit: int, cursor: str | None, **params) -> Page[ThreadsPost]:
        query = {"fields": POST_FIELDS, "limit": limit, **params}
        if cursor:
            query["after"] = cursor
        return _to_page(self._c.get(path, query))

    def get_my_posts(self, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]:
        return self._page(f"/{self._uid}/threads", limit, cursor)

    def get_replies(self, post_id: str, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]:
        return self._page(f"/{post_id}/replies", limit, cursor)

    def get_conversation(self, post_id: str, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]:
        return self._page(f"/{post_id}/conversation", limit, cursor)

    def get_mentions(self, limit: int = 25, cursor: str | None = None) -> Page[ThreadsPost]:
        return self._page(f"/{self._uid}/mentions", limit, cursor)

    def search(self, query: str, limit: int = 25) -> list[ThreadsPost]:
        return self._page("/keyword_search", limit, None, q=query, search_type="TOP").items

    def hide_reply(self, reply_id: str, hide: bool = True) -> None:
        self._c.post(f"/{reply_id}/manage_reply", {"hide": "true" if hide else "false"})

    def get_post_insights(self, post_id: str) -> dict[str, int]:
        return _to_metrics(self._c.get(f"/{post_id}/insights", {"metric": POST_METRICS}))

    def get_account_insights(self) -> dict[str, int]:
        return _to_metrics(self._c.get(f"/{self._uid}/threads_insights", {"metric": ACCOUNT_METRICS}))

    def get_publishing_limit(self) -> PublishingLimit:
        body = self._c.get(
            f"/{self._uid}/threads_publishing_limit",
            {"fields": "quota_usage,config,reply_quota_usage,reply_config"},
        )
        d = (body.get("data") or [{}])[0]
        return PublishingLimit(
            post_used=d.get("quota_usage", 0),
            post_total=(d.get("config") or {}).get("quota_total", 250),
            reply_used=d.get("reply_quota_usage", 0),
            reply_total=(d.get("reply_config") or {}).get("quota_total", 1000),
        )

    # ── Không hỗ trợ ─────────────────────────────────────────────────────────
    def like(self, post_id: str) -> None:
        raise CapabilityNotSupported("Threads API chính thức không hỗ trợ like/follow")

    def follow(self, user_id: str) -> None:
        raise CapabilityNotSupported("Threads API chính thức không hỗ trợ like/follow")
