"""Plain RAG baseline: one LangChain Qdrant retrieval, one Gemini answer, with citations and trace."""

from __future__ import annotations

import logging
import time
import uuid

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.config import get_settings
from app.llm.gemini import extract_text_content, get_llm
from app.schemas.chat import Citation, QueryResponse
from app.schemas.papers import EvidenceChunk
from app.schemas.trace import ExecutionTrace, TokenUsage, TraceStep
from app.services.trace_store import save_trace, utc_now_iso
from app.vectorstore.retriever import similarity_search_evidence

logger = logging.getLogger(__name__)

# Approximate Gemini 2.5 Flash pricing per 1M tokens (used for comparative cost estimation)
INPUT_COST_PER_1M = 0.30
OUTPUT_COST_PER_1M = 2.50

class PlainRAGAnswer(BaseModel):
    """Structured output for the single-shot Plain RAG baseline."""

    answer: str = Field(
        description=(
            "Concise academic answer grounded ONLY in the retrieved passages, citing every factual "
            "claim using exact bracketed labels like [S1], [S2]. If the passages cannot answer the "
            "question, clearly explain what is missing."
        )
    )
    insufficient_evidence: bool = Field(
        description=(
            "True if the retrieved passages do NOT contain enough evidence to answer the user's "
            "question (including requests for newer/external papers not in the indexed passages). "
            "False if the retrieved passages directly support the answer."
        )
    )
    limitation_reason: str | None = Field(
        default=None,
        description=(
            "Brief explanation of why evidence is insufficient when insufficient_evidence is True; "
            "otherwise null."
        ),
    )


PLAIN_RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are ResearchPilot AI (Plain RAG baseline). Answer the user's academic question "
            "using ONLY the retrieved passages below. Cite every factual claim using the exact "
            "bracketed labels like [S1], [S2].\n"
            "You MUST set `insufficient_evidence=True` (and explain why in `limitation_reason`) "
            "whenever the retrieved passages lack enough evidence to directly answer the question "
            "— for example when asked for newer/external papers outside the indexed collection, "
            "unmentioned metrics, or unsupported claims. Set `insufficient_evidence=False` ONLY "
            "when the retrieved passages directly answer the question.",
        ),
        (
            "human",
            "Question: {question}\n\n"
            "Retrieved Passages:\n{context}\n\n"
            "Return the structured answer with citations and explicit evidence-sufficiency flag.",
        ),
    ]
)


def resolve_abstention(
    chunk_count: int, structured: PlainRAGAnswer
) -> tuple[bool, str | None]:
    """Deterministically combine empty-retrieval check with structured abstention flag."""
    if chunk_count == 0:
        return (
            True,
            structured.limitation_reason
            or "No passages were retrieved from Qdrant for this question.",
        )
    if structured.insufficient_evidence:
        default_note = (
            "Plain RAG retrieves once without section-level reading, query rewriting, or arXiv discovery."
        )
        reason = (structured.limitation_reason or "").strip()
        limitations = f"{reason} ({default_note})" if reason else default_note
        return True, limitations
    return False, None


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return round(
        (input_tokens / 1_000_000) * INPUT_COST_PER_1M
        + (output_tokens / 1_000_000) * OUTPUT_COST_PER_1M,
        6,
    )


def extract_token_usage(ai_message) -> TokenUsage:
    meta = getattr(ai_message, "usage_metadata", None) or {}
    in_tok = int(meta.get("input_tokens", 0) or 0)
    out_tok = int(meta.get("output_tokens", 0) or 0)
    total = int(meta.get("total_tokens", in_tok + out_tok) or (in_tok + out_tok))
    return TokenUsage(input_tokens=in_tok, output_tokens=out_tok, total_tokens=total)


def _format_context(chunks: list[EvidenceChunk]) -> str:
    if not chunks:
        return "(No passages retrieved.)"
    blocks = []
    for idx, ch in enumerate(chunks, start=1):
        blocks.append(
            f"[S{idx}] Paper: {ch.paper_title} (paper_id={ch.paper_id})\n"
            f"Section: {ch.section_name} | Page: {ch.page_number} | Score: {ch.score}\n"
            f"{ch.content}"
        )
    return "\n\n---\n\n".join(blocks)


def run_plain_rag(question: str, top_k: int | None = None) -> QueryResponse:
    """Execute single-retrieval plain RAG baseline and record a full execution trace."""
    settings = get_settings()
    trace_id = f"tr_{uuid.uuid4().hex[:12]}"
    overall_start = time.perf_counter()
    steps: list[TraceStep] = []

    # Step 1: Single vector retrieval through LangChain QdrantVectorStore
    t0 = time.perf_counter()
    chunks = similarity_search_evidence(question, k=top_k or settings.retrieval_top_k)
    ret_ms = round((time.perf_counter() - t0) * 1000, 1)
    steps.append(
        TraceStep(
            step_index=1,
            node="plain_rag_retrieve",
            event_type="baseline_retrieval",
            tool_name="search_index",
            tool_args={"query": question, "k": top_k or settings.retrieval_top_k},
            reason="Plain RAG baseline always performs exactly one local vector search.",
            summary=f"Retrieved {len(chunks)} passages from Qdrant via LangChain retriever.",
            result_count=len(chunks),
            duration_ms=ret_ms,
            timestamp=utc_now_iso(),
        )
    )

    # Step 2: Single structured LLM generation call (preserves 1-call baseline fairness)
    t1 = time.perf_counter()
    llm = get_llm(temperature=0.0)
    structured_llm = llm.with_structured_output(PlainRAGAnswer, include_raw=True)
    chain = PLAIN_RAG_PROMPT | structured_llm
    result = chain.invoke({"question": question, "context": _format_context(chunks)})
    gen_ms = round((time.perf_counter() - t1) * 1000, 1)

    raw_msg = result.get("raw") if isinstance(result, dict) else result
    tokens = extract_token_usage(raw_msg)
    parsed: PlainRAGAnswer | None = result.get("parsed") if isinstance(result, dict) else None
    if parsed is None:
        # Defensive fallback if structured parsing ever fails: keep raw text and avoid silent drop
        fallback_text = extract_text_content(getattr(raw_msg, "content", ""))
        logger.warning(
            "Plain RAG structured output parse failed (%s); falling back to raw text.",
            result.get("parsing_error") if isinstance(result, dict) else "unknown",
        )
        parsed = PlainRAGAnswer(
            answer=fallback_text,
            insufficient_evidence=len(chunks) == 0,
            limitation_reason=(
                "No passages retrieved." if len(chunks) == 0 else None
            ),
        )

    answer_text = parsed.answer.strip()
    insufficient, limitations = resolve_abstention(len(chunks), parsed)

    steps.append(
        TraceStep(
            step_index=2,
            node="plain_rag_synthesize",
            event_type="synthesis",
            reason="Generate single-shot structured answer with explicit abstention flag.",
            summary=(
                f"Generated baseline response (insufficient_evidence={insufficient})."
            ),
            duration_ms=gen_ms,
            tokens=tokens,
            timestamp=utc_now_iso(),
        )
    )

    citations = [
        Citation(
            label=f"S{idx}",
            paper_id=ch.paper_id,
            paper_title=ch.paper_title,
            section_name=ch.section_name,
            page_number=ch.page_number,
            chunk_id=ch.chunk_id,
            source_type="local_index",
            url=ch.arxiv_url,
        )
        for idx, ch in enumerate(chunks, start=1)
    ]

    total_ms = round((time.perf_counter() - overall_start) * 1000, 1)

    trace = ExecutionTrace(
        trace_id=trace_id,
        mode="plain_rag",
        question=question,
        intent="baseline",
        tool_calls_used=1,
        max_tool_calls=1,
        rewrite_count=0,
        max_query_rewrites=0,
        duration_ms=total_ms,
        tokens=tokens,
        estimated_cost_usd=estimate_cost_usd(tokens.input_tokens, tokens.output_tokens),
        steps=steps,
        created_at=utc_now_iso(),
    )
    save_trace(trace)

    return QueryResponse(
        trace_id=trace_id,
        mode="plain_rag",
        question=question,
        answer=answer_text,
        insufficient_evidence=insufficient,
        limitations=limitations,
        citations=citations,
        evidence=chunks,
        discovered_papers=[],
        trace=trace,
    )
