"""LangChain tools cho phép agent đăng bài và tương tác trên Threads.

Mỗi tool gắn cố định với một `account_id`, mở session DB riêng cho mỗi lần gọi,
và trả về chuỗi (JSON hoặc "ERROR (...)") để LLM đọc được.
"""
import json
from typing import Any, Callable, ContextManager

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.core.database import db_session
from src.publisher.base import PublisherError
from src.publisher.service import PublisherService


def _to_json(result: Any) -> str:
    if result is None:
        return "OK"
    if isinstance(result, BaseModel):
        data = result.model_dump(mode="json")
    elif isinstance(result, list):
        data = [r.model_dump(mode="json") if isinstance(r, BaseModel) else r for r in result]
    else:
        data = result
    return json.dumps(data, ensure_ascii=False)


def build_threads_tools(
    account_id: int,
    *,
    session_factory: Callable[[], ContextManager[Session]] = db_session,
    service_factory: Callable[[Session], PublisherService] = PublisherService,
) -> list[BaseTool]:
    def run(action: Callable[[PublisherService], Any]) -> str:
        # Bắt lỗi bên ngoài `with` để session rollback khi thao tác thất bại.
        try:
            with session_factory() as db:
                return _to_json(action(service_factory(db)))
        except PublisherError as e:
            return f"ERROR ({type(e).__name__}): {e}"

    def pub(svc: PublisherService):
        return svc.for_account(account_id)

    def threads_publish_post(text: str, image_urls: list[str] | None = None, link_attachment: str | None = None) -> str:
        return run(lambda s: s.publish(account_id, text=text, image_urls=image_urls, link_attachment=link_attachment))

    def threads_reply(post_id: str, text: str) -> str:
        return run(lambda s: s.reply(account_id, post_id, text))

    def threads_quote(post_id: str, text: str) -> str:
        return run(lambda s: s.quote(account_id, post_id, text))

    def threads_repost(post_id: str) -> str:
        return run(lambda s: pub(s).repost(post_id))

    def threads_get_my_posts(limit: int = 10, cursor: str | None = None) -> str:
        return run(lambda s: pub(s).get_my_posts(limit, cursor))

    def threads_get_replies(post_id: str, limit: int = 25, cursor: str | None = None) -> str:
        return run(lambda s: pub(s).get_replies(post_id, limit, cursor))

    def threads_get_mentions(limit: int = 25, cursor: str | None = None) -> str:
        return run(lambda s: pub(s).get_mentions(limit, cursor))

    def threads_search(query: str, limit: int = 10) -> str:
        return run(lambda s: pub(s).search(query, limit))

    def threads_get_insights(post_id: str | None = None) -> str:
        if post_id is None:
            return run(lambda s: pub(s).get_account_insights())
        return run(lambda s: pub(s).get_post_insights(post_id))

    def threads_hide_reply(reply_id: str, hide: bool = True) -> str:
        return run(lambda s: pub(s).hide_reply(reply_id, hide))

    def threads_get_publishing_limit() -> str:
        return run(lambda s: pub(s).get_publishing_limit())

    specs: list[tuple[Callable, str]] = [
        (threads_publish_post,
         "Publish a new Threads post as yourself. Text max 500 characters. "
         "image_urls: 0 = text post, 1 = image post, 2-20 = carousel (public URLs). "
         "link_attachment adds a link preview (text posts only)."),
        (threads_reply, "Reply to a Threads post or reply by its id. Text max 500 characters."),
        (threads_quote, "Quote-post an existing Threads post with your own commentary. Text max 500 characters."),
        (threads_repost, "Repost (share) an existing Threads post by id."),
        (threads_get_my_posts, "List your own recent posts, newest first. Use cursor from the previous result to page."),
        (threads_get_replies, "List direct replies to a post (yours or others'). Use cursor to page."),
        (threads_get_mentions, "List recent posts that mention you. Use cursor to page."),
        (threads_search, "Search public Threads posts by keyword (top results)."),
        (threads_get_insights,
         "Get engagement metrics. With post_id: views/likes/replies/reposts/quotes of that post. "
         "Without post_id: account-level metrics such as followers_count."),
        (threads_hide_reply, "Hide (hide=true) or unhide (hide=false) a reply under one of your posts."),
        (threads_get_publishing_limit, "Check how many posts and replies you can still publish in the last 24 hours."),
    ]
    return [StructuredTool.from_function(func=f, name=f.__name__, description=d) for f, d in specs]
