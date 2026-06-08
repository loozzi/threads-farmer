from src.agents.schemas import PlanningState, Post
from src.crawler.threads.core.threads_crawler import ThreadsCrawler
from src.core.logger import get_logger


logger = get_logger(__name__)

def get_profile_node(state: PlanningState) -> dict:
    username = state['profile_id']
    crawler = ThreadsCrawler()

    user_id = crawler.get_user_id(username)

    limit_post = 10
    profile_posts = []
    if user_id:
        cursor = None
        has_next_page = True
        while True:
            resp = crawler.get_user_info(user_id, cursor_after=cursor)
            profile_posts.extend(resp.posts)
            has_next_page = resp.has_next_page
            if not has_next_page or len(profile_posts) >= limit_post:
                break
            cursor = resp.end_cursor

    logger.info(f"Crawled {len(profile_posts)} posts from account {username}")

    return {"profile_posts": profile_posts}