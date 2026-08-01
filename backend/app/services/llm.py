"""LangChain model construction and token accounting.

Models are built lazily so the app can start (and tests can run) without an
OpenAI key present.
"""

from functools import lru_cache

from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import get_settings

settings = get_settings()


@lru_cache
def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )


@lru_cache
def get_chat_model(temperature: float = 0.3) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.chat_model,
        temperature=temperature,
        api_key=settings.openai_api_key,
        timeout=60,
        max_retries=2,
    )


def tokens_from_response(message: BaseMessage) -> int:
    """Total tokens billed for a response, or 0 when the provider omits usage."""
    usage = getattr(message, "usage_metadata", None) or {}
    return int(usage.get("total_tokens", 0) or 0)
