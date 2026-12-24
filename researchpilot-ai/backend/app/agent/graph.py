"""Compiled LangGraph StateGraph orchestrating the Agentic RAG workflow."""

from __future__ import annotations

import logging
import time
import uuid

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    classify_node,
    decide_tool_node,
    execute_tool_node,
    grade_node,
    rewrite_node,
    synthesize_node,
)
from app.agent.state import AgentState
from app.config import get_settings
from app.rag.plain_rag import estimate_cost_usd
from app.schemas.chat import Citation, QueryResponse
from app.schemas.papers import ArxivPaperResult, EvidenceChunk
from app.schemas.trace import ExecutionTrace, TokenUsage, TraceStep
from app.services.trace_store import save_trace, utc_now_iso

logger = logging.getLogger(__name__)


def _route_after_decide(state: AgentState) -> str:
    if state["should_finish"] or not state["pending_action"]:
        return "synthesize"
    if state["tool_calls_used"] >= state["max_tool_calls"]:
        return "synthesize"
    return "execute_tool"


def _route_after_grade(state: AgentState) -> str:
    if state["tool_calls_used"] >= state["max_tool_calls"]:
        return "synthesize"
    if state["grading_sufficient"]:
        return "synthesize"
    # Rewrite query AT MOST ONCE if retrieval was weak
    if state["needs_rewrite"] and state["rewrite_count"] < state["max_query_rewrites"]:
        return "rewrite_query"
    # Still under 5 tool calls? Let the agent decide whether another tool/paper is needed
    return "decide_tool"


def build_agent_graph():
    builder = StateGraph(AgentState)

    builder.add_node("classify", classify_node)
    builder.add_node("decide_tool", decide_tool_node)
    builder.add_node("execute_tool", execute_tool_node)
    builder.add_node("grade", grade_node)
    builder.add_node("rewrite_query", rewrite_node)
    builder.add_node("synthesize", synthesize_node)

    builder.add_edge(START, "classify")
    builder.add_edge("classify", "decide_tool")
    builder.add_conditional_edges(
        "decide_tool",
        _route_after_decide,
        {"execute_tool": "execute_tool", "synthesize": "synthesize"},
    )
    builder.add_edge("execute_tool", "grade")
    builder.add_conditional_edges(
        "grade",
        _route_after_grade,
        {
            "synthesize": "synthesize",
            "rewrite_query": "rewrite_query",
            "decide_tool": "decide_tool",
        },
    )
    builder.add_edge("rewrite_query", "decide_tool")
    builder.add_edge("synthesize", END)

    return builder.compile()


_compiled_graph = None


def get_agent_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_agent_graph()
    return _compiled_graph


def run_agentic_rag(question: str) -> QueryResponse:
    """Execute the full LangGraph Agentic RAG workflow with strict guardrails and trace storage."""
    settings = get_settings()
    trace_id = f"tr_{uuid.uuid4().hex[:12]}"
    started = time.perf_counter()

    initial_state: AgentState = {
        "trace_id": trace_id,
        "question": question,
        "active_query": question,
        "intent": "",
        "catalog_summary": "",
        "target_paper_ids": [],
        "recommended_first_tool": "search_index",
        "tool_calls_used": 0,
        "max_tool_calls": settings.max_tool_calls,
        "rewrite_count": 0,
        "max_query_rewrites": settings.max_query_rewrites,
        "pending_action": None,
        "last_tool_name": None,
        "last_tool_error": None,
        "tool_history": [],
        "evidence": [],
        "discovered_papers": [],
        "grading_sufficient": False,
        "grading_score": 0.0,
        "grading_rationale": "",
        "needs_rewrite": False,
        "should_finish": False,
        "answer": "",
        "insufficient_evidence": False,
        "limitations": None,
        "trace_steps": [],
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "started_at": started,
    }

    graph = get_agent_graph()
    # Hard LangGraph recursion safety net aligned with max 5 tool calls + 1 rewrite
    final_state = graph.invoke(initial_state, config={"recursion_limit": 24})
    total_ms = round((time.perf_counter() - started) * 1000, 1)

    evidence_models = [EvidenceChunk.model_validate(e) for e in final_state["evidence"]]
    discovered_models = [ArxivPaperResult.model_validate(p) for p in final_state["discovered_papers"]]

    citations: list[Citation] = []
    for idx, ch in enumerate(evidence_models, start=1):
        source_type = "section_read" if "__full_sec" in ch.chunk_id else "local_index"
        citations.append(
            Citation(
                label=f"S{idx}",
                paper_id=ch.paper_id,
                paper_title=ch.paper_title,
                section_name=ch.section_name,
                page_number=ch.page_number,
                chunk_id=ch.chunk_id,
                source_type=source_type,
                url=ch.arxiv_url,
            )
        )
    for idx, p in enumerate(discovered_models, start=1):
        citations.append(
            Citation(
                label=f"A{idx}",
                paper_title=p.title,
                source_type="arxiv",
                url=p.arxiv_url,
            )
        )

    tokens = TokenUsage(
        input_tokens=final_state["input_tokens"],
        output_tokens=final_state["output_tokens"],
        total_tokens=final_state["total_tokens"],
    )
    steps = [TraceStep.model_validate(s) for s in final_state["trace_steps"]]

    trace = ExecutionTrace(
        trace_id=trace_id,
        mode="agentic",
        question=question,
        intent=final_state["intent"],
        tool_calls_used=final_state["tool_calls_used"],
        max_tool_calls=final_state["max_tool_calls"],
        rewrite_count=final_state["rewrite_count"],
        max_query_rewrites=final_state["max_query_rewrites"],
        duration_ms=total_ms,
        tokens=tokens,
        estimated_cost_usd=estimate_cost_usd(tokens.input_tokens, tokens.output_tokens),
        steps=steps,
        created_at=utc_now_iso(),
    )
    save_trace(trace)

    return QueryResponse(
        trace_id=trace_id,
        mode="agentic",
        question=question,
        answer=final_state["answer"],
        insufficient_evidence=final_state["insufficient_evidence"],
        limitations=final_state["limitations"],
        citations=citations,
        evidence=evidence_models,
        discovered_papers=discovered_models,
        trace=trace,
    )
