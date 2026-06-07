import time
from typing import List

from sqlalchemy.dialects.postgresql import insert

from src.core.database import db_session
from src.core.logger import get_logger
from src.crawler.threads.core.threads_crawler import ThreadsCrawler
from src.crawler.threads.schemas.threads import Post
from src.crawler.threads.schemas.utils import Cookies
from src.models.post import Post as PostORM

logger = get_logger(__name__)

DELAY_BETWEEN_REQUESTS = 1  # seconds


def _to_orm_dict(post: Post) -> dict:
    return {
        "post_id": post.post_id,
        "code": post.code,
        "username": post.username,
        "user_pk": post.user_pk,
        "is_verified": post.is_verified,
        "caption": post.caption,
        "accessibility_caption": post.accessibility_caption,
        "media_type": post.media_type,
        "image_url": post.image_url,
        "carousel_media": post.carousel_media,
        "likes": post.likes,
        "replies": post.replies,
        "reposts": post.reposts,
        "quotes": post.quotes,
        "reshares": post.reshares,
        "thread_info": post.thread_info.model_dump(),
        "taken_at": post.taken_at,
    }


def store_posts(posts: List[Post]) -> int:
    if not posts:
        return 0

    # dedup by post_id — PostgreSQL raises CardinalityViolation if same key appears twice
    seen: dict[str, dict] = {}
    for p in posts:
        seen[p.post_id] = _to_orm_dict(p)
    rows = list(seen.values())

    with db_session() as db:
        stmt = insert(PostORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=["post_id"],
            set_={
                "likes": stmt.excluded.likes,
                "replies": stmt.excluded.replies,
                "reposts": stmt.excluded.reposts,
                "quotes": stmt.excluded.quotes,
                "reshares": stmt.excluded.reshares,
                "caption": stmt.excluded.caption,
            },
        )
        result = db.execute(stmt)

    inserted = result.rowcount
    logger.info("store_posts: upserted %d rows", inserted)
    return inserted


def crawl_detail_post(
    crawler: ThreadsCrawler, post_id: str, limit: int = 50
) -> List[Post]:
    results = []
    cursor = None
    for _ in range(20):
        resp = crawler.get_detail_post(post_id, cursor_after=cursor, use_cookies=True)
        results.extend(resp.posts)
        logger.info("Collected %d replies for post %s", len(results), post_id)
        if not resp.has_next_page or len(results) >= limit:
            break
        cursor = resp.end_cursor
    return results


def crawl_and_store(crawler: ThreadsCrawler, num_posts: int) -> int:
    total_stored = 0
    cursor = None

    while True:
        resp = crawler.get_news_feed(cursor_after=cursor)
        logger.info("Page fetched: %d posts", len(resp.posts))

        for post in resp.posts:
            batch: List[Post] = [post]
            time.sleep(DELAY_BETWEEN_REQUESTS)
            replies = crawl_detail_post(
                crawler, post.post_id, limit=min(50, post.replies)
            )
            batch.extend(replies)

            stored = store_posts(batch)
            total_stored += stored
            logger.info(
                "Stored post %s + %d replies (%d total stored)",
                post.post_id,
                len(replies),
                total_stored,
            )

        if not resp.has_next_page or total_stored >= num_posts or len(resp.posts) == 0:
            break
        cursor = resp.end_cursor

    logger.info("Done. Total stored: %d", total_stored)
    return total_stored


if __name__ == "__main__":
    crawler = ThreadsCrawler(
        cookies=Cookies(
            csrftoken="",
            sessionid="",
        )
    )
    crawl_and_store(crawler, num_posts=500)
