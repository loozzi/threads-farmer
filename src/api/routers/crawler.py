from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel, Field

from src.crawler.threads.core.threads_crawler import ThreadsCrawler
from src.crawler.threads.schemas.utils import Cookies
from src.crawler.threads_scraper import crawl_and_store

router = APIRouter(prefix="/crawler", tags=["Crawler"])


class CrawlerRunRequest(BaseModel):
    num_posts: int = Field(default=500, ge=1, le=10_000)
    csrftoken: str = ""
    sessionid: str = ""


def _run_crawl(num_posts: int, csrftoken: str, sessionid: str) -> None:
    crawler = ThreadsCrawler(cookies=Cookies(csrftoken=csrftoken, sessionid=sessionid))
    crawl_and_store(crawler, num_posts=num_posts)


@router.post("/run", status_code=202)
def trigger_crawler(req: CrawlerRunRequest, background_tasks: BackgroundTasks):
    """Trigger crawler chạy nền. Yêu cầu PostgreSQL (upsert ON CONFLICT)."""
    background_tasks.add_task(_run_crawl, req.num_posts, req.csrftoken, req.sessionid)
    return {"status": "started", "num_posts": req.num_posts}
