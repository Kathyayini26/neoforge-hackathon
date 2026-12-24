"""Section-aware LangChain document chunking with rich academic metadata."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.schemas.papers import ParsedPaper

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150


def chunk_parsed_paper(
    paper: ParsedPaper,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Document]:
    """Split each Docling section independently using LangChain RecursiveCharacterTextSplitter.

    Splitting within section boundaries ensures every chunk preserves exact
    `paper_id`, `paper_title`, `section_name`, `page_number`, `source`, and `chunk_id`.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    documents: list[Document] = []

    for section in paper.sections:
        if not section.content.strip():
            continue

        # Skip tiny noisy headers with virtually no content unless they're the abstract
        if section.char_count < 40 and "abstract" not in section.section_name.lower():
            continue

        pieces = splitter.split_text(section.content)
        for chunk_idx, text in enumerate(pieces):
            chunk_id = f"{paper.paper_id}__s{section.section_order:02d}__c{chunk_idx:03d}"
            # Prepend compact contextual header to improve retrieval accuracy on section-specific queries
            contextual_text = (
                f"Paper: {paper.title}\n"
                f"Section: {section.section_name}\n\n"
                f"{text.strip()}"
            )
            documents.append(
                Document(
                    page_content=contextual_text,
                    metadata={
                        "chunk_id": chunk_id,
                        "paper_id": paper.paper_id,
                        "arxiv_id": paper.arxiv_id,
                        "paper_title": paper.title,
                        "section_name": section.section_name,
                        "section_order": section.section_order,
                        "chunk_index": chunk_idx,
                        "page_number": section.page_number,
                        "source": paper.source,
                        "arxiv_url": paper.arxiv_url,
                        "authors": paper.authors,
                        "year": paper.year,
                    },
                )
            )

    return documents
