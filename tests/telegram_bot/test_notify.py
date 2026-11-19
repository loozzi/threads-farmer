import json
import logging

import httpx
import pytest
import respx
from pydantic import SecretStr

from src.core.config import settings
from src.telegram_bot import notify

URL = "https://api.telegram.org/botabc123/sendMessage"


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", SecretStr("abc123"))
    monkeypatch.setattr(settings, "TELEGRAM_ADMIN_CHAT_IDS", [11, 22])


@respx.mock
def test_alert_posts_to_each_admin(configured):
    route = respx.post(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    notify.send_admin_alert("⏸ p1: lỗi")
    assert route.call_count == 2
    bodies = [json.loads(c.request.content) for c in route.calls]
    assert [b["chat_id"] for b in bodies] == [11, 22]
    assert all(b["text"] == "⏸ p1: lỗi" for b in bodies)


@respx.mock
def test_alert_noop_without_token(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", None)
    route = respx.post(URL)
    notify.send_admin_alert("x")
    assert route.call_count == 0


@respx.mock
def test_alert_error_does_not_log_token(configured, caplog):
    respx.post(URL).mock(side_effect=[httpx.Response(500), httpx.ConnectError("fail to " + URL)])
    with caplog.at_level(logging.DEBUG):
        notify.send_admin_alert("x")
    assert "abc123" not in caplog.text
    assert caplog.text.count("Gửi cảnh báo Telegram thất bại") == 2


@respx.mock
def test_alert_noop_with_empty_token(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", SecretStr(""))
    monkeypatch.setattr(settings, "TELEGRAM_ADMIN_CHAT_IDS", [11])
    route = respx.post("https://api.telegram.org/bot/sendMessage")
    notify.send_admin_alert("x")
    assert route.call_count == 0
