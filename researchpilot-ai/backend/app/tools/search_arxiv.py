"""TOOL 3: search_arxiv(query) — discover new research papers via the official arXiv API."""

from __future__ import annotations

import logging
import re
import threading
import time
import xml.etree.ElementTree as ET

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas.papers import ArxivPaperResult

logger = logging.getLogger(__name__)

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

_rate_lock = threading.Lock()
_last_request_ts = 0.0


class SearchArxivInput(BaseModel):
    query: str = Field(..., description="Search query for discovering recent or new papers on arXiv.")


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _respect_rate_limit(min_delay_seconds: float) -> None:
    global _last_request_ts
    with _rate_lock:
        elapsed = time.monotonic() - _last_request_ts
        if elapsed < min_delay_seconds:
            time.sleep(min_delay_seconds - elapsed)
        _last_request_ts = time.monotonic()


def run_search_arxiv(query: str, max_results: int = 5) -> dict:
    """Query the official arXiv Atom API with polite rate-limiting and graceful error handling."""
    settings = get_settings()
    logger.info("[Tool:search_arxiv] query='%s' max_results=%d", query, max_results)

    # Clean query slightly for arXiv search syntax (avoid malformed operators)
    clean_query = re.sub(r"[^\w\s\-:+]", " ", query).strip()
    if not clean_query:
        return {
            "tool": "search_arxiv",
            "query": query,
            "count": 0,
            "results": [],
            "error": "Query was empty after sanitization.",
        }

    try:
        _respect_rate_limit(min(settings.arxiv_request_delay_seconds, 3.0))
        params = {
            "search_query": f"all:{clean_query}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        headers = {"User-Agent": settings.arxiv_user_agent}
        with httpx.Client(
            timeout=settings.arxiv_timeout_seconds,
            headers=headers,
            follow_redirects=True,
        ) as client:
            response = client.get("https://export.arxiv.org/api/query", params=params)
            response.raise_for_status()

        root = ET.fromstring(response.text)
        papers: list[ArxivPaperResult] = []
        for entry in root.findall("atom:entry", ATOM_NS):
            entry_id = _clean_text(entry.findtext("atom:id", namespaces=ATOM_NS))
            if not entry_id:
                continue
            arxiv_id = entry_id.split("/abs/")[-1] if "/abs/" in entry_id else entry_id
            arxiv_id = re.sub(r"v\d+$", "", arxiv_id)

            title = _clean_text(entry.findtext("atom:title", namespaces=ATOM_NS))
            abstract = _clean_text(entry.findtext("atom:summary", namespaces=ATOM_NS))
            published = _clean_text(entry.findtext("atom:published", namespaces=ATOM_NS))
            authors = [
                _clean_text(a.findtext("atom:name", namespaces=ATOM_NS))
                for a in entry.findall("atom:author", ATOM_NS)
            ]
            categories = [
                c.attrib.get("term", "")
                for c in entry.findall("atom:category", ATOM_NS)
                if c.attrib.get("term")
            ]

            papers.append(
                ArxivPaperResult(
                    arxiv_id=arxiv_id,
                    title=title,
                    authors=[a for a in authors if a],
                    abstract=abstract,
                    published=published,
                    arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
                    pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
                    categories=categories,
                )
            )

        return {
            "tool": "search_arxiv",
            "query": query,
            "count": len(papers),
            "results": [p.model_dump() for p in papers],
            "error": None,
        }
    except httpx.TimeoutException:
        logger.warning("arXiv API request timed out for query='%s'", query)
        return {
            "tool": "search_arxiv",
            "query": query,
            "count": 0,
            "results": [],
            "error": "arXiv API request timed out. Please retry shortly or rely on local indexed papers.",
        }
    except Exception as exc:
        logger.warning("arXiv API request failed: %s", exc)
        return {
            "tool": "search_arxiv",
            "query": query,
            "count": 0,
            "results": [],
            "error": f"arXiv API unavailable: {exc}",
        }


@tool("search_arxiv", args_schema=SearchArxivInput)
def search_arxiv(query: str) -> dict:
    """Discover new research papers using the official arXiv API.

    Returns real paper titles, authors, abstracts, publication dates, categories,
    and legitimate arXiv URLs. Handles external API failures gracefully.
    """
    return run_search_arxiv(query, max_results=5)
