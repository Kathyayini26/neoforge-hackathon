"""Unit tests for Plain RAG structured abstention detection."""

from unittest.mock import MagicMock, patch

from langchain_core.runnables import RunnableLambda

from app.rag.plain_rag import PlainRAGAnswer, resolve_abstention, run_plain_rag
from app.schemas.papers import EvidenceChunk


def _sample_chunk() -> EvidenceChunk:
    return EvidenceChunk(
        chunk_id="arxiv_2310_08560__s04__c000",
        paper_id="arxiv_2310_08560",
        paper_title="MemGPT: Towards LLMs as Operating Systems",
        section_name="2. MemGPT (MemoryGPT)",
        page_number=2,
        source="data/papers/arxiv_2310_08560.pdf",
        arxiv_url="https://arxiv.org/abs/2310.08560",
        score=0.79,
        content="MemGPT delineates main context and external context.",
    )


def test_resolve_abstention_empty_retrieval():
    ans = PlainRAGAnswer(answer="No context found.", insufficient_evidence=False)
    insufficient, reason = resolve_abstention(0, ans)
    assert insufficient is True
    assert reason is not None


def test_resolve_abstention_insufficient_with_paraphrased_refusal():
    # Does NOT contain exact legacy substring "do not provide sufficient evidence"
    ans = PlainRAGAnswer(
        answer="The local papers only cover publications from 2023 and earlier, so post-2024 work is unavailable [S1].",
        insufficient_evidence=True,
        limitation_reason="Indexed papers predate 2025.",
    )
    insufficient, reason = resolve_abstention(5, ans)
    assert insufficient is True
    assert reason is not None and "predate 2025" in reason


def test_resolve_abstention_supported_answer_not_flagged():
    ans = PlainRAGAnswer(
        answer="MemGPT defines main context and external context [S1].",
        insufficient_evidence=False,
        limitation_reason=None,
    )
    insufficient, reason = resolve_abstention(3, ans)
    assert insufficient is False
    assert reason is None


def _run_with_mocked_llm(parsed: PlainRAGAnswer):
    fake_raw = MagicMock()
    fake_raw.usage_metadata = {"input_tokens": 100, "output_tokens": 40, "total_tokens": 140}
    fake_structured = RunnableLambda(
        lambda _messages: {"raw": fake_raw, "parsed": parsed, "parsing_error": None}
    )
    fake_llm = MagicMock()
    fake_llm.with_structured_output.return_value = fake_structured

    with (
        patch("app.rag.plain_rag.similarity_search_evidence", return_value=[_sample_chunk()]),
        patch("app.rag.plain_rag.get_llm", return_value=fake_llm),
        patch("app.rag.plain_rag.save_trace"),
    ):
        return run_plain_rag("Test question?")


def test_run_plain_rag_preserves_citations_and_trace_on_abstention():
    parsed = PlainRAGAnswer(
        answer="The available sources do not include post-2024 papers [S1].",
        insufficient_evidence=True,
        limitation_reason="No post-2024 papers in local index.",
    )
    res = _run_with_mocked_llm(parsed)
    assert res.insufficient_evidence is True
    assert res.limitations is not None and "post-2024" in res.limitations
    assert len(res.citations) == 1
    assert res.citations[0].paper_id == "arxiv_2310_08560"
    assert res.trace.mode == "plain_rag"
    assert res.trace.tokens.total_tokens == 140


def test_run_plain_rag_preserves_supported_flag_false():
    parsed = PlainRAGAnswer(
        answer="MemGPT separates main context and external context [S1].",
        insufficient_evidence=False,
        limitation_reason=None,
    )
    res = _run_with_mocked_llm(parsed)
    assert res.insufficient_evidence is False
    assert res.limitations is None
    assert len(res.citations) == 1
    assert res.trace.tool_calls_used == 1
