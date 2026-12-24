"""Tests verifying section-aware LangChain chunking preserves mandatory metadata."""

from app.ingestion.chunker import chunk_parsed_paper
from app.schemas.papers import ParsedPaper, ParsedSection


def test_chunker_preserves_required_metadata():
    paper = ParsedPaper(
        paper_id="arxiv_test_0001",
        arxiv_id="2401.00001",
        title="Sample Agent Memory Paper",
        authors=["Alice Researcher", "Bob Engineer"],
        abstract="Sample abstract text.",
        published="2024-01-01T00:00:00Z",
        year=2024,
        arxiv_url="https://arxiv.org/abs/2401.00001",
        source="data/papers/arxiv_test_0001.pdf",
        parser_used="docling",
        page_count=10,
        sections=[
            ParsedSection(
                section_name="4. Evaluation Methodology",
                section_order=4,
                page_number=7,
                content="We evaluate long-term agent memory across 500 multi-session dialogues. " * 30,
                char_count=2000,
            )
        ],
    )
    docs = chunk_parsed_paper(paper, chunk_size=500, chunk_overlap=100)
    assert len(docs) >= 2
    required_keys = {"paper_id", "paper_title", "section_name", "page_number", "source", "chunk_id"}
    for doc in docs:
        assert required_keys.issubset(doc.metadata.keys())
        assert doc.metadata["paper_id"] == "arxiv_test_0001"
        assert doc.metadata["section_name"] == "4. Evaluation Methodology"
        assert doc.metadata["page_number"] == 7
        assert "Sample Agent Memory Paper" in doc.page_content
