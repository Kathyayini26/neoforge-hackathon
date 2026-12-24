"""Docling-based academic PDF parser preserving headings, tables, reading order, and page numbers."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from app.config import get_settings
from app.schemas.papers import PaperRecord, ParsedPaper, ParsedSection

logger = logging.getLogger(__name__)

_converter_instance = None


def _get_docling_converter():
    """Lazily initialize Docling DocumentConverter so API startup remains fast."""
    global _converter_instance
    if _converter_instance is not None:
        return _converter_instance

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False  # arXiv PDFs are born-digital; skipping OCR is much faster & cleaner
    pipeline_options.do_table_structure = True

    _converter_instance = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )
    return _converter_instance


def _extract_page_no(item) -> int | None:
    prov = getattr(item, "prov", None)
    if prov and len(prov) > 0:
        page_no = getattr(prov[0], "page_no", None)
        if isinstance(page_no, int):
            return page_no
    return None


def _normalize_heading(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip().strip("#").strip()
    return cleaned[:160] if cleaned else "Untitled Section"


def parse_pdf_with_docling(record: PaperRecord, force: bool = False) -> ParsedPaper:
    """Parse an academic PDF via Docling into structured sections cached as JSON."""
    settings = get_settings()
    settings.parsed_sections_dir.mkdir(parents=True, exist_ok=True)
    cache_path = settings.parsed_sections_dir / f"{record.paper_id}.json"

    if cache_path.exists() and not force:
        logger.info("Using cached Docling parse for %s", record.paper_id)
        return ParsedPaper.model_validate_json(cache_path.read_text(encoding="utf-8"))

    if not record.local_pdf_path:
        raise FileNotFoundError(f"No local PDF path recorded for {record.paper_id}.")

    pdf_path = settings.data_path.parent / record.local_pdf_path
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    logger.info("Parsing %s with Docling (%s)...", record.paper_id, pdf_path.name)
    converter = _get_docling_converter()
    result = converter.convert(str(pdf_path))
    doc = result.document

    # Walk Docling document items in reading order to preserve headings, tables, and page numbers
    from docling_core.types.doc import SectionHeaderItem, TableItem, TextItem, TitleItem

    sections: list[ParsedSection] = []
    current_heading = "Header / Abstract"
    current_page: int | None = 1
    current_lines: list[str] = []
    seen_pages: set[int] = set()

    def flush_section() -> None:
        nonlocal current_lines
        content = "\n\n".join(line.strip() for line in current_lines if line.strip()).strip()
        if content:
            sections.append(
                ParsedSection(
                    section_name=current_heading,
                    section_order=len(sections) + 1,
                    page_number=current_page,
                    content=content,
                    char_count=len(content),
                )
            )
        current_lines = []

    for item, _level in doc.iterate_items():
        page_no = _extract_page_no(item)
        if page_no is not None:
            seen_pages.add(page_no)

        if isinstance(item, TitleItem):
            flush_section()
            current_heading = "Abstract / Title"
            current_page = page_no or current_page
            text = (getattr(item, "text", "") or "").strip()
            if text:
                current_lines.append(text)
            continue

        if isinstance(item, SectionHeaderItem):
            heading = _normalize_heading(getattr(item, "text", "") or "")
            if heading:
                flush_section()
                current_heading = heading
                current_page = page_no or current_page
            continue

        if isinstance(item, TableItem):
            try:
                table_md = item.export_to_markdown(doc=doc).strip()
            except Exception:
                try:
                    table_md = item.export_to_markdown().strip()
                except Exception:
                    table_md = ""
            if table_md:
                if current_page is None and page_no is not None:
                    current_page = page_no
                current_lines.append(f"[TABLE]\n{table_md}")
            continue

        if isinstance(item, TextItem):
            text = (getattr(item, "text", "") or "").strip()
            if text:
                if not current_lines and page_no is not None:
                    current_page = page_no
                current_lines.append(text)
            continue

        # Fallback for list items or captions that expose text
        text = (getattr(item, "text", "") or "").strip()
        if text:
            if not current_lines and page_no is not None:
                current_page = page_no
            current_lines.append(text)

    flush_section()

    # Fallback: if Docling structure produced zero sections, export full markdown
    if not sections:
        md_text = doc.export_to_markdown().strip()
        if md_text:
            sections.append(
                ParsedSection(
                    section_name="Full Document",
                    section_order=1,
                    page_number=1,
                    content=md_text,
                    char_count=len(md_text),
                )
            )

    parsed = ParsedPaper(
        paper_id=record.paper_id,
        arxiv_id=record.arxiv_id,
        title=record.title,
        authors=record.authors,
        abstract=record.abstract,
        published=record.published,
        year=record.year,
        arxiv_url=record.arxiv_url,
        source=record.local_pdf_path,
        parser_used="docling",
        page_count=max(seen_pages) if seen_pages else None,
        sections=sections,
    )

    cache_path.write_text(parsed.model_dump_json(indent=2), encoding="utf-8")
    logger.info(
        "Parsed %s via Docling: %d sections, %s pages cached at %s",
        record.paper_id,
        len(sections),
        parsed.page_count,
        cache_path.name,
    )
    return parsed


def load_parsed_paper(paper_id: str) -> ParsedPaper | None:
    settings = get_settings()
    cache_path = settings.parsed_sections_dir / f"{paper_id}.json"
    if not cache_path.exists():
        return None
    return ParsedPaper.model_validate_json(cache_path.read_text(encoding="utf-8"))
