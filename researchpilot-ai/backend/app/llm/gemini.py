"""LangChain Google Gemini LLM and embedding integrations."""

from __future__ import annotations

from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from app.config import get_settings


def _require_gemini_key() -> str:
    settings = get_settings()
    if not settings.has_gemini_key():
        raise RuntimeError(
            "GOOGLE_API_KEY is not configured. Copy .env.example to .env and set a valid Google Gemini API key."
        )
    return settings.google_api_key.strip()


@lru_cache(maxsize=2)
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    settings = get_settings()
    api_key = _require_gemini_key()
    return GoogleGenerativeAIEmbeddings(
        model=settings.gemini_embedding_model,
        google_api_key=api_key,
    )


def get_llm(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    settings = get_settings()
    api_key = _require_gemini_key()
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=api_key,
        temperature=temperature,
        max_retries=3,
    )


def extract_text_content(content) -> str:
    """Extract clean plain text from LangChain AIMessage.content (str or content-block list)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "\n".join(p for p in parts if p).strip()
    return str(content)
