"""Cảnh báo một chiều tới admin qua Telegram Bot API. Không bao giờ log token hay URL."""
import logging

import httpx

from src.core.config import settings

logger = logging.getLogger(__name__)
# URL của Bot API chứa token — chặn log request của httpx/httpcore.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

TIMEOUT = 10.0


def send_admin_alert(text: str, *, client: httpx.Client | None = None) -> None:
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value() or not settings.TELEGRAM_ADMIN_CHAT_IDS:
        return
    url = f"https://api.telegram.org/bot{token.get_secret_value()}/sendMessage"
    own = client is None
    http = client or httpx.Client(timeout=TIMEOUT)
    try:
        for chat_id in settings.TELEGRAM_ADMIN_CHAT_IDS:
            try:
                http.post(url, json={"chat_id": chat_id, "text": text}).raise_for_status()
            except Exception as e:  # noqa: BLE001 — cảnh báo không được làm sập vòng lặp
                logger.warning("Gửi cảnh báo Telegram thất bại: %s", type(e).__name__)
    finally:
        if own:
            http.close()
