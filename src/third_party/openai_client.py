from functools import lru_cache

import httpx
from langchain_openai import ChatOpenAI

from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=8)
def get_llm(
    model: str | None = None,
    temperature: float | None = None,
    base_url: str | None = settings.OPENAI_BASE_URL,
) -> ChatOpenAI:
    _model = model or settings.OPENAI_MODEL
    _temp = temperature if temperature is not None else settings.OPENAI_TEMPERATURE

    logger.debug("Initializing ChatOpenAI model=%s temperature=%s", _model, _temp)

    return ChatOpenAI(
        api_key=settings.OPENAI_API_KEY,
        model=_model,
        temperature=_temp,
        base_url=base_url,
        http_client=httpx.Client(verify=False),
        http_async_client=httpx.AsyncClient(verify=False),
    )
