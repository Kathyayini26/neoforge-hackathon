"""Paper and section schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PaperRecord(BaseModel):
    paper_id: str
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    year: int | None = None
    arxiv_url: str
    pdf_url: str
    local_pdf_path: str | None = None
    sections: list[str] = Field(default_factory=list)
    chunk_count: int = 0
    indexed: bool = False
    parser_used: str | None = None


class ParsedSection(BaseModel):
    section_name: str
    section_order: int
    page_number: int | None = None
    content: str
    char_count: int


class ParsedPaper(BaseModel):
    paper_id: str
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    year: int | None = None
    arxiv_url: str
    source: str
    parser_used: str
    page_count: int | None = None
    sections: list[ParsedSection]


class EvidenceChunk(BaseModel):
    chunk_id: str
    paper_id: str
    paper_title: str
    section_name: str
    page_number: int | None = None
    source: str
    arxiv_url: str | None = None
    score: float | None = None
    content: str


class ArxivPaperResult(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    arxiv_url: str
    pdf_url: str
    categories: list[str] = Field(default_factory=list)
