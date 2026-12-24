"""Indexed paper catalog, section inspection, and ingestion endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.ingestion.docling_parser import load_parsed_paper
from app.ingestion.download_papers import download_corpus, load_manifest
from app.ingestion.indexer import index_papers
from app.schemas.papers import PaperRecord
from app.tools.read_section import run_read_section

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers", tags=["papers"])


class IngestRequest(BaseModel):
    arxiv_ids: list[str] | None = Field(
        default=None, description="Optional arXiv IDs to download and ingest."
    )
    force_parse: bool = False


@router.get("", response_model=list[PaperRecord])
def list_papers() -> list[PaperRecord]:
    manifest = load_manifest()
    return sorted(manifest.values(), key=lambda p: (-(p.year or 0), p.paper_id))


@router.get("/{paper_id}")
def get_paper(paper_id: str) -> dict:
    manifest = load_manifest()
    rec = manifest.get(paper_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Paper '{paper_id}' not found.")
    parsed = load_parsed_paper(paper_id)
    return {
        "paper": rec.model_dump(),
        "parsed_sections": [
            {
                "section_name": s.section_name,
                "section_order": s.section_order,
                "page_number": s.page_number,
                "char_count": s.char_count,
            }
            for s in (parsed.sections if parsed else [])
        ],
    }


@router.get("/{paper_id}/section")
def get_paper_section(paper_id: str, name: str) -> dict:
    res = run_read_section(paper_id, name)
    if not res.get("found"):
        raise HTTPException(status_code=404, detail=res.get("error") or "Section not found.")
    return res


@router.post("/ingest")
def trigger_ingest(req: IngestRequest) -> dict:
    try:
        if req.arxiv_ids:
            download_corpus(arxiv_ids=req.arxiv_ids)
        return index_papers(force_parse=req.force_parse)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
