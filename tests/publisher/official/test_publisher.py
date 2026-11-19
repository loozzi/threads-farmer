from urllib.parse import parse_qs

import httpx
import pytest
import respx

from src.publisher.base import (
    CapabilityNotSupported,
    PublishedPost,
    PublishingLimit,
    ThreadsApiError,
    ValidationFailed,
)
from src.publisher.official.client import OfficialThreadsClient
from src.publisher.official.publisher import OfficialPublisher

BASE = "https://graph.threads.net/v1.0"


def form(call) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(call.request.content.decode()).items()}


@pytest.fixture
def pub():
    client = OfficialThreadsClient("TKN")
    yield OfficialPublisher(client, "U", sleep=lambda s: None)
    client.close()


@pytest.fixture
def mock():
    with respx.mock(base_url=BASE, assert_all_called=False) as m:
        yield m


def _publish_routes(mock, container_id="C1", post_id="P1"):
    container = mock.post("/U/threads").respond(200, json={"id": container_id})
    publish = mock.post("/U/threads_publish").respond(200, json={"id": post_id})
    mock.get(f"/{post_id}").respond(200, json={"id": post_id, "permalink": f"https://threads.net/p/{post_id}"})
    return container, publish


def test_publish_text_two_steps(pub, mock):
    container, publish = _publish_routes(mock)
    status = mock.get("/C1")
    out = pub.publish_text("xin chào")
    assert out == PublishedPost(id="P1", permalink="https://threads.net/p/P1")
    body = form(container.calls.last)
    assert body["media_type"] == "TEXT"
    assert body["text"] == "xin chào"
    assert form(publish.calls.last)["creation_id"] == "C1"
    assert not status.called


def test_publish_text_link_attachment(pub, mock):
    container, _ = _publish_routes(mock)
    pub.publish_text("hi", link_attachment="https://shope.ee/x")
    assert form(container.calls.last)["link_attachment"] == "https://shope.ee/x"


def test_permalink_failure_ignored(pub, mock):
    mock.post("/U/threads").respond(200, json={"id": "C1"})
    mock.post("/U/threads_publish").respond(200, json={"id": "P1"})
    mock.get("/P1").respond(500, text="x")
    assert pub.publish_text("hi") == PublishedPost(id="P1", permalink=None)


def test_reply_sets_reply_to_id(pub, mock):
    container, _ = _publish_routes(mock)
    pub.reply("P0", "hi")
    assert form(container.calls.last)["reply_to_id"] == "P0"


def test_quote_sets_quote_post_id(pub, mock):
    container, _ = _publish_routes(mock)
    pub.quote("P0", "hay quá")
    assert form(container.calls.last)["quote_post_id"] == "P0"


def test_publish_image_polls_until_finished(pub, mock):
    _, publish = _publish_routes(mock)
    status = mock.get("/C1").mock(side_effect=[
        httpx.Response(200, json={"status": "IN_PROGRESS"}),
        httpx.Response(200, json={"status": "FINISHED"}),
    ])
    pub.publish_image("https://img/1.jpg", "caption")
    assert status.call_count == 2
    assert publish.call_count == 1


def test_publish_image_error_status(pub, mock):
    _, publish = _publish_routes(mock)
    mock.get("/C1").respond(200, json={"status": "ERROR", "error_message": "bad image"})
    with pytest.raises(ThreadsApiError, match="bad image"):
        pub.publish_image("https://img/1.jpg")
    assert not publish.called


def test_publish_image_timeout(mock):
    client = OfficialThreadsClient("TKN")
    pub = OfficialPublisher(client, "U", sleep=lambda s: None, poll_timeout=0.0)
    _, publish = _publish_routes(mock)
    mock.get("/C1").respond(200, json={"status": "IN_PROGRESS"})
    with pytest.raises(ThreadsApiError):
        pub.publish_image("https://img/1.jpg")
    assert not publish.called


def test_carousel_children(pub, mock):
    container = mock.post("/U/threads").mock(side_effect=[
        httpx.Response(200, json={"id": "I1"}),
        httpx.Response(200, json={"id": "I2"}),
        httpx.Response(200, json={"id": "C1"}),
    ])
    mock.get(path__regex=r"/(I1|I2|C1)$").respond(200, json={"status": "FINISHED"})
    mock.post("/U/threads_publish").respond(200, json={"id": "P1"})
    mock.get("/P1").respond(200, json={"id": "P1"})
    pub.publish_carousel(["https://a", "https://b"], "two")
    items = [form(c) for c in container.calls]
    assert items[0]["is_carousel_item"] == "true" and items[0]["media_type"] == "IMAGE"
    assert items[1]["image_url"] == "https://b"
    assert items[2]["media_type"] == "CAROUSEL"
    assert items[2]["children"] == "I1,I2"


@pytest.mark.parametrize("call", [
    lambda p: p.publish_text("a" * 501),
    lambda p: p.publish_text(""),
    lambda p: p.reply("P0", "   "),
    lambda p: p.publish_carousel(["https://a"]),
    lambda p: p.publish_carousel([f"https://{i}" for i in range(21)]),
])
def test_validation(pub, mock, call):
    with pytest.raises(ValidationFailed):
        call(pub)
    assert len(mock.calls) == 0


def test_text_500_vietnamese_ok(pub, mock):
    _publish_routes(mock)
    pub.publish_text("ạ" * 500)


def test_get_replies_maps_page(pub, mock):
    route = mock.get("/P1/replies").respond(200, json={
        "data": [{"id": "R1", "text": "hey", "replied_to": {"id": "P1"}, "root_post": {"id": "P1"}}],
        "paging": {"cursors": {"after": "A"}, "next": "https://next"},
    })
    page = pub.get_replies("P1", limit=5)
    assert page.items[0].replied_to_id == "P1"
    assert page.items[0].root_post_id == "P1"
    assert page.next_cursor == "A"
    assert route.calls.last.request.url.params["limit"] == "5"


def test_page_without_next_has_no_cursor(pub, mock):
    mock.get("/U/threads").respond(200, json={"data": [], "paging": {"cursors": {"after": "A"}}})
    assert pub.get_my_posts().next_cursor is None


def test_cursor_passed_as_after(pub, mock):
    route = mock.get("/U/mentions").respond(200, json={"data": []})
    pub.get_mentions(cursor="XYZ")
    assert route.calls.last.request.url.params["after"] == "XYZ"


def test_search(pub, mock):
    route = mock.get("/keyword_search").respond(200, json={"data": [{"id": "S1"}]})
    assert [p.id for p in pub.search("skincare")] == ["S1"]
    assert route.calls.last.request.url.params["q"] == "skincare"


def test_insights_map(pub, mock):
    mock.get("/P1/insights").respond(200, json={"data": [
        {"name": "views", "values": [{"value": 10}]},
        {"name": "likes", "total_value": {"value": 3}},
    ]})
    assert pub.get_post_insights("P1") == {"views": 10, "likes": 3}


def test_account_insights(pub, mock):
    mock.get("/U/threads_insights").respond(200, json={"data": [{"name": "followers_count", "total_value": {"value": 42}}]})
    assert pub.get_account_insights() == {"followers_count": 42}


def test_publishing_limit(pub, mock):
    mock.get("/U/threads_publishing_limit").respond(200, json={"data": [{
        "quota_usage": 5, "config": {"quota_total": 250},
        "reply_quota_usage": 2, "reply_config": {"quota_total": 1000},
    }]})
    assert pub.get_publishing_limit() == PublishingLimit(post_used=5, post_total=250, reply_used=2, reply_total=1000)


def test_hide_reply_sends_flag(pub, mock):
    route = mock.post("/R1/manage_reply").respond(200, json={"success": True})
    pub.hide_reply("R1", hide=False)
    assert form(route.calls.last)["hide"] == "false"


def test_repost_and_delete(pub, mock):
    mock.post("/P1/repost").respond(200, json={"id": "RP1"})
    d = mock.delete("/P1").respond(200, json={"success": True})
    assert pub.repost("P1").id == "RP1"
    pub.delete("P1")
    assert d.called


def test_like_follow_not_supported(pub):
    with pytest.raises(CapabilityNotSupported):
        pub.like("P1")
    with pytest.raises(CapabilityNotSupported):
        pub.follow("U2")
