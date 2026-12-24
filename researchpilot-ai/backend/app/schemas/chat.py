"""Query request/response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.papers import ArxivPaperResult, EvidenceChunk
from app.schemas.trace import ExecutionTrace


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    mode: Literal["agentic", "plain_rag"] = "agentic"
    top_k: int | None = Field(default=None, ge=1, le=15)


class Citation(BaseModel):
    label: str
    paper_id: str | None = None
    paper_title: str
    section_name: str | None = None
    page_number: int | None = None
    chunk_id: str | None = None
    source_type: Literal["local_index", "section_read", "arxiv"]
    url: str | None = None


class QueryResponse(BaseModel):
    trace_id: str
    mode: Literal["agentic", "plain_rag"]
    question: str
    answer: str
    insufficient_evidence: bool = False
    limitations: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    evidence: list[EvidenceChunk] = Field(default_factory=list)
    discovered_papers: list[ArxivPaperResult] = Field(default_factory=list)
    trace: ExecutionTrace
