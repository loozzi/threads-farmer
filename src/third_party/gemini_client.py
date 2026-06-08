from functools import lru_cache

import httpx
from langchain_google_genai import ChatGoogleGenerativeAI

from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=8)
def get_llm(
    model: str | None = None,
    temperature: float | None = None,
    base_url: str | None = None,
) -> ChatGoogleGenerativeAI:
    _model = model or settings.GEMINI_MODEL
    _temp = temperature if temperature is not None else settings.GEMINI_TEMPERATURE

    logger.debug(
        "Initializing ChatGoogleGenerativeAI model=%s temperature=%s", _model, _temp
    )

    return ChatGoogleGenerativeAI(
        google_api_key=settings.GOOGLE_API_KEY,
        model=_model,
        temperature=_temp,
        base_url=settings.GEMINI_BASE_URL,
        http_client=httpx.Client(verify=False),
        http_async_client=httpx.AsyncClient(verify=False),
    )
