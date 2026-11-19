"""HTTP client thô cho Threads API chính thức (graph.threads.net)."""

import logging
import re
from typing import Any

import httpx

from src.core.config import settings
from src.publisher.base import AuthExpired, RateLimited, ThreadsApiError

logger = logging.getLogger(__name__)
# httpx log URL ở mức INFO — URL có access_token nên tắt bớt.
logging.getLogger("httpx").setLevel(logging.WARNING)

GRAPH_ROOT = "https://graph.threads.net"
_RATE_LIMIT_CODES = {4, 17, 32, 613}
_TOKEN_RE = re.compile(r"(access_token=)[^&\s]+")


def redact(url: str) -> str:
    """Che giá trị access_token trong URL để ghi log an toàn."""
    return _TOKEN_RE.sub(r"\1***", url)


def raise_for_meta_error(response: httpx.Response) -> None:
    """Chuyển response lỗi của Meta thành exception của publisher."""
    if response.is_success:
        return
    code: int | None = None
    message = response.text[:500]
    try:
        err = response.json().get("error") or {}
        code = err.get("code")
        message = err.get("message") or message
    except ValueError:
        pass

    if code == 190 or response.status_code == 401:
        raise AuthExpired(message)
    if code in _RATE_LIMIT_CODES or response.status_code == 429:
        raise RateLimited(message)
    raise ThreadsApiError(code, message)


class OfficialThreadsClient:
    def __init__(
        self,
        access_token: str,
        *,
        base_url: str | None = None,
        proxy: str | None = None,
        timeout: float = 30.0,
    ):
        self._token = access_token
        self._http = httpx.Client(
            base_url=base_url or f"{GRAPH_ROOT}/{settings.THREADS_API_VERSION}",
            proxy=proxy,
            timeout=timeout,
        )

    def _request(self, method: str, path: str, *, params: dict | None = None, data: dict | None = None) -> dict:
        query = {**(params or {}), "access_token": self._token}
        try:
            response = self._http.request(method, path, params=query, data=data)
        except httpx.TransportError as e:
            raise ThreadsApiError(None, f"Lỗi kết nối Threads API: {e}") from e

        logger.debug("%s %s -> %s", method, redact(str(response.request.url)), response.status_code)
        raise_for_meta_error(response)
        try:
            body: Any = response.json()
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {"data": body}

    def get(self, path: str, params: dict | None = None) -> dict:
        return self._request("GET", path, params=params)

    def post(self, path: str, data: dict | None = None) -> dict:
        return self._request("POST", path, data=data)

    def delete(self, path: str) -> dict:
        return self._request("DELETE", path)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "OfficialThreadsClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
