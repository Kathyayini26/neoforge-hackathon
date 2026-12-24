"""TOOL 1: search_index(query) — semantic search over locally indexed papers via LangChain + Qdrant."""

from __future__ import annotations

import logging

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas.papers import EvidenceChunk
from app.vectorstore.retriever import similarity_search_evidence

logger = logging.getLogger(__name__)


class SearchIndexInput(BaseModel):
    query: str = Field(..., description="Academic search query for the local Qdrant research paper index.")


def run_search_index(query: str, k: int | None = None) -> list[EvidenceChunk]:
    settings = get_settings()
    top_k = k or settings.retrieval_top_k
    logger.info("[Tool:search_index] query='%s' k=%d", query, top_k)
    return similarity_search_evidence(query=query, k=top_k)


@tool("search_index", args_schema=SearchIndexInput)
def search_index(query: str) -> dict:
    """Search the locally indexed collection of research papers using LangChain and Qdrant.

    Returns relevant passages with paper_id, paper_title, section_name, page_number,
    chunk_id, arxiv_url, and similarity relevance scores.
    """
    try:
        hits = run_search_index(query)
        return {
            "tool": "search_index",
            "query": query,
            "count": len(hits),
            "results": [h.model_dump() for h in hits],
            "error": None,
        }
    except Exception as exc:
        logger.exception("search_index failed")
        return {
            "tool": "search_index",
            "query": query,
            "count": 0,
            "results": [],
            "error": str(exc),
        }
