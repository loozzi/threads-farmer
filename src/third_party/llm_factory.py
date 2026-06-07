from enum import StrEnum
from functools import lru_cache

from langchain_core.language_models import BaseChatModel

from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)


class LLMProvider(StrEnum):
    OPENAI = "openai"
    GEMINI = "gemini"


@lru_cache(maxsize=16)
def get_llm(
    provider: LLMProvider | str | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> BaseChatModel:
    _provider = LLMProvider(provider or settings.LLM_PROVIDER)

    logger.debug("LLMFactory: provider=%s model=%s temperature=%s", _provider, model, temperature)

    if _provider == LLMProvider.OPENAI:
        from src.third_party.openai_client import get_llm as _openai
        return _openai(model=model, temperature=temperature)

    if _provider == LLMProvider.GEMINI:
        from src.third_party.gemini_client import get_llm as _gemini
        return _gemini(model=model, temperature=temperature)

    raise ValueError(f"Unsupported LLM provider: {_provider!r}")
