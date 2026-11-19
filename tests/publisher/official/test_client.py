import logging

import httpx
import pytest
import respx

from src.publisher.base import AuthExpired, RateLimited, ThreadsApiError
from src.publisher.official.client import OfficialThreadsClient, redact

BASE = "https://graph.threads.net/v1.0"


@pytest.fixture
def client():
    c = OfficialThreadsClient("TKN")
    yield c
    c.close()


def test_get_sends_token(client):
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/me").respond(200, json={"id": "1"})
        assert client.get("/me", {"fields": "id"}) == {"id": "1"}
        req = route.calls.last.request
        assert req.url.params["access_token"] == "TKN"
        assert req.url.params["fields"] == "id"


def test_post_sends_form_data(client):
    with respx.mock(base_url=BASE) as mock:
        route = mock.post("/u/threads").respond(200, json={"id": "C1"})
        assert client.post("/u/threads", {"text": "hi"}) == {"id": "C1"}
        assert b"text=hi" in route.calls.last.request.content


def test_error_190_raises_auth_expired(client):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(400, json={"error": {"code": 190, "message": "expired"}})
        with pytest.raises(AuthExpired):
            client.get("/me")


@pytest.mark.parametrize("code", [4, 17, 32, 613])
def test_rate_limit_codes(client, code):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(400, json={"error": {"code": code, "message": "slow"}})
        with pytest.raises(RateLimited):
            client.get("/me")


def test_http_429_rate_limited(client):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(429, text="too many")
        with pytest.raises(RateLimited):
            client.get("/me")


def test_other_error(client):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(400, json={"error": {"code": 100, "message": "bad"}})
        with pytest.raises(ThreadsApiError) as ei:
            client.get("/me")
        assert ei.value.code == 100
        assert ei.value.message == "bad"


def test_non_json_error(client):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(500, text="oops")
        with pytest.raises(ThreadsApiError):
            client.get("/me")


def test_transport_error(client):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").mock(side_effect=httpx.ConnectError("x"))
        with pytest.raises(ThreadsApiError):
            client.get("/me")


def test_redact():
    out = redact("https://x/me?fields=id&access_token=SECRET")
    assert "SECRET" not in out
    assert "access_token=***" in out


def test_token_not_in_logs(client, caplog):
    caplog.set_level(logging.DEBUG)
    with respx.mock(base_url=BASE) as mock:
        mock.get("/me").respond(200, json={"id": "1"})
        client.get("/me")
    assert "TKN" not in caplog.text
