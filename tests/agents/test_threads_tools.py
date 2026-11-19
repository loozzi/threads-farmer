import json
from contextlib import nullcontext

from src.agents.tools import build_threads_tools
from src.publisher.base import PublishedPost, RateLimited
from tests.publisher.fakes import FakePublisher

NAMES = {
    "threads_publish_post", "threads_reply", "threads_quote", "threads_repost",
    "threads_get_my_posts", "threads_get_replies", "threads_get_mentions", "threads_search",
    "threads_get_insights", "threads_hide_reply", "threads_get_publishing_limit",
}


class FakeService:
    def __init__(self, db):
        self.publisher = FakePublisher()
        self.raise_on: dict[str, Exception] = {}
        self.calls: list[tuple] = []

    def publish(self, account_id, *, text=None, image_urls=None, link_attachment=None):
        if "publish" in self.raise_on:
            raise self.raise_on["publish"]
        self.calls.append(("publish", account_id, text, image_urls, link_attachment))
        return PublishedPost(id="P1", permalink="https://threads.net/p/1")

    def reply(self, account_id, to_post_id, text, image_url=None):
        self.calls.append(("reply", account_id, to_post_id, text))
        return PublishedPost(id="R1")

    def for_account(self, account_id):
        return self.publisher


def _tools(svc=None):
    svc = svc or FakeService(None)
    tools = build_threads_tools(7, session_factory=lambda: nullcontext(None), service_factory=lambda db: svc)
    return {t.name: t for t in tools}, svc


def test_tool_names():
    tools, _ = _tools()
    assert set(tools) == NAMES
    assert not any(w in n for n in tools for w in ("delete", "like", "follow"))


def test_publish_returns_json():
    tools, svc = _tools()
    out = tools["threads_publish_post"].invoke({"text": "xin chào"})
    assert json.loads(out)["id"] == "P1"
    assert svc.calls == [("publish", 7, "xin chào", None, None)]


def test_error_returned_as_text():
    svc = FakeService(None)
    svc.raise_on["publish"] = RateLimited("hết quota")
    tools, _ = _tools(svc)
    out = tools["threads_publish_post"].invoke({"text": "a"})
    assert out.startswith("ERROR (RateLimited)")
    assert "hết quota" in out


def test_insights_switch():
    tools, svc = _tools()
    assert json.loads(tools["threads_get_insights"].invoke({})) == {"followers_count": 2}
    assert json.loads(tools["threads_get_insights"].invoke({"post_id": "P9"})) == {"views": 1}
    assert [c[0] for c in svc.publisher.calls] == ["get_account_insights", "get_post_insights"]


def test_none_result_returns_ok():
    tools, svc = _tools()
    assert tools["threads_hide_reply"].invoke({"reply_id": "R1"}) == "OK"
    assert svc.publisher.calls == [("hide_reply", "R1", True)]


def test_list_and_page_results_are_json():
    tools, _ = _tools()
    assert json.loads(tools["threads_search"].invoke({"query": "x"}))[0]["id"] == "R1"
    page = json.loads(tools["threads_get_my_posts"].invoke({}))
    assert page["items"][0]["id"] == "R1"
    limit = json.loads(tools["threads_get_publishing_limit"].invoke({}))
    assert limit["post_total"] == 250


def test_publish_description_mentions_limit():
    tools, _ = _tools()
    assert "500" in tools["threads_publish_post"].description
