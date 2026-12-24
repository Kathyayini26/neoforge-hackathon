"""TOOL 2: read_section(paper_id, section) — read a specific section of a particular indexed paper."""

from __future__ import annotations

import logging
import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.docling_parser import load_parsed_paper
from app.ingestion.download_papers import load_manifest
from app.schemas.papers import EvidenceChunk
from app.vectorstore.retriever import scroll_section_chunks

logger = logging.getLogger(__name__)


class ReadSectionInput(BaseModel):
    paper_id: str = Field(..., description="Exact paper_id from the local index (e.g. 'arxiv_2310_08560').")
    section: str = Field(..., description="Section name or keyword (e.g. 'Evaluation', 'Method', 'Limitations').")


SECTION_SYNONYMS: dict[str, set[str]] = {
    "experiment": {"experiment", "experiments", "experimental", "evaluation", "eval", "results", "benchmark", "benchmarks"},
    "evaluation": {"evaluation", "eval", "experiment", "experiments", "experimental", "results", "tasks", "datasets"},
    "method": {"method", "methods", "methodology", "approach", "architecture", "framework", "system", "training", "inference"},
    "limitation": {"limitation", "limitations", "discussion", "conclusion", "future"},
    "related": {"related", "background", "literature"},
    "abstract": {"abstract", "overview", "summary"},
}


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1}


def _expand_token(tok: str) -> set[str]:
    expanded = {tok}
    # Light prefix matching for experiment/experimental, evaluate/evaluation, limit/limitations
    if len(tok) >= 5:
        expanded.add(tok[:5])
    for group in SECTION_SYNONYMS.values():
        if tok in group:
            expanded.update(group)
    return expanded


def _match_section_score(requested: str, candidate: str) -> float:
    req = requested.strip().lower()
    cand = candidate.strip().lower()
    if req == cand:
        return 1.0
    if req in cand:
        return 0.9
    if cand in req and len(cand) > 3:
        return 0.85
    req_tokens = _tokenize(req)
    cand_tokens = _tokenize(cand)
    if not req_tokens or not cand_tokens:
        return 0.0
    cand_expanded: set[str] = set()
    for t in cand_tokens:
        cand_expanded.add(t)
        if len(t) >= 5:
            cand_expanded.add(t[:5])
    matched = 0.0
    for rt in req_tokens:
        if rt in cand_tokens:
            matched += 1.0
        elif len(rt) >= 5 and rt[:5] in cand_expanded:
            matched += 0.85
        elif _expand_token(rt) & cand_tokens:
            matched += 0.65
    return (matched / max(len(req_tokens), 1)) * 0.8


def _resolve_paper_id(raw_paper_id: str) -> str | None:
    manifest = load_manifest()
    if raw_paper_id in manifest:
        return raw_paper_id
    low = raw_paper_id.strip().lower()
    # Accept bare arXiv IDs (e.g. 2310.08560) or partial title keywords
    for pid, rec in manifest.items():
        if rec.arxiv_id.lower() == low or pid.lower() == low:
            return pid
    for pid, rec in manifest.items():
        if low in rec.title.lower():
            return pid
    return None


def run_read_section(paper_id: str, section: str) -> dict:
    """Fetch actual extracted content for a specific paper section using Docling cache & Qdrant."""
    settings = get_settings()
    logger.info("[Tool:read_section] paper_id='%s' section='%s'", paper_id, section)

    resolved_id = _resolve_paper_id(paper_id)
    if not resolved_id:
        manifest = load_manifest()
        return {
            "tool": "read_section",
            "paper_id": paper_id,
            "section": section,
            "found": False,
            "available_papers": [
                {"paper_id": p.paper_id, "title": p.title} for p in manifest.values()
            ],
            "results": [],
            "error": f"Paper '{paper_id}' was not found in the local index.",
        }

    # 1. Try Docling structured section cache for complete, coherent section reading
    parsed = load_parsed_paper(resolved_id)
    if parsed and parsed.sections:
        scored = [
            (_match_section_score(section, sec.section_name), sec)
            for sec in parsed.sections
        ]
        scored.sort(key=lambda item: item[0], reverse=True)
        best_score, best_sec = scored[0]

        if best_score >= 0.45:
            # Include exact match and truncate only if above SAFETY char cap
            content = best_sec.content
            truncated = False
            if len(content) > settings.section_max_chars:
                content = content[: settings.section_max_chars] + "\n...[truncated]"
                truncated = True

            chunk = EvidenceChunk(
                chunk_id=f"{resolved_id}__full_sec{best_sec.section_order:02d}",
                paper_id=resolved_id,
                paper_title=parsed.title,
                section_name=best_sec.section_name,
                page_number=best_sec.page_number,
                source=parsed.source,
                arxiv_url=parsed.arxiv_url,
                score=round(best_score, 4),
                content=f"Paper: {parsed.title}\nSection: {best_sec.section_name}\n\n{content}",
            )
            return {
                "tool": "read_section",
                "paper_id": resolved_id,
                "paper_title": parsed.title,
                "section": best_sec.section_name,
                "found": True,
                "truncated": truncated,
                "source_backend": "docling_sections_and_qdrant_metadata",
                "results": [chunk.model_dump()],
                "available_sections": [s.section_name for s in parsed.sections],
                "error": None,
            }

    # 2. Fallback: Query Qdrant directly using paper_id + section_name metadata filter
    qdrant_chunks = scroll_section_chunks(resolved_id, section)
    if qdrant_chunks:
        return {
            "tool": "read_section",
            "paper_id": resolved_id,
            "paper_title": qdrant_chunks[0].paper_title,
            "section": qdrant_chunks[0].section_name,
            "found": True,
            "truncated": False,
            "source_backend": "qdrant_metadata_filter",
            "results": [c.model_dump() for c in qdrant_chunks[:6]],
            "available_sections": [s.section_name for s in parsed.sections] if parsed else [],
            "error": None,
        }

    return {
        "tool": "read_section",
        "paper_id": resolved_id,
        "section": section,
        "found": False,
        "results": [],
        "available_sections": [s.section_name for s in parsed.sections] if parsed else [],
        "error": f"Section matching '{section}' not found in '{resolved_id}'. Choose from available_sections.",
    }


@tool("read_section", args_schema=ReadSectionInput)
def read_section(paper_id: str, section: str) -> dict:
    """Read a specific section from a particular locally indexed research paper.

    Uses paper_id and section metadata to return the actual extracted section text.
    If the section name doesn't match, returns available_sections for that paper.
    """
    try:
        return run_read_section(paper_id, section)
    except Exception as exc:
        logger.exception("read_section failed")
        return {
            "tool": "read_section",
            "paper_id": paper_id,
            "section": section,
            "found": False,
            "results": [],
            "error": str(exc),
        }
