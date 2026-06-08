from src.agents.schemas import PlanningState
from src.crawler.threads.core.threads_crawler import ThreadsCrawler
from src.core.logger import get_logger


logger = get_logger(__name__)

PROFILE_POST_LIMIT = 25


def get_profile_node(state: PlanningState) -> dict:
    username = state["profile_id"]
    crawler = ThreadsCrawler()

    user_id = crawler.get_user_id(username)
    if not user_id:
        logger.warning(f"Could not resolve user_id for @{username}, returning empty profile posts")
        return {"profile_posts": []}

    profile_posts = []
    cursor = None
    while len(profile_posts) < PROFILE_POST_LIMIT:
        resp = crawler.get_user_info(user_id, cursor_after=cursor)
        profile_posts.extend(resp.posts)
        if not resp.has_next_page:
            break
        cursor = resp.end_cursor

    profile_posts = profile_posts[:PROFILE_POST_LIMIT]
    logger.info(f"Crawled {len(profile_posts)} posts from @{username}")

    return {"profile_posts": profile_posts}