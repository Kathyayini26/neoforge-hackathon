"""Explicit LangGraph state schema and structured decision models."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


class QuestionClassification(BaseModel):
    intent: Literal["single_fact", "comparison", "discovery", "out_of_scope"] = Field(
        description=(
            "single_fact: specific factual question answerable from indexed papers; "
            "comparison: compares two or more papers, methods, datasets, or metrics; "
            "discovery: asks for new/recent papers, latest work, or topics outside the local index; "
            "out_of_scope: unrelated to AI research papers or clearly unanswerable."
        )
    )
    reasoning: str = Field(description="Brief explanation of why this intent was chosen.")
    target_paper_ids: list[str] = Field(
        default_factory=list,
        description="Exact paper_ids from the catalog if the question explicitly references indexed papers.",
    )
    recommended_first_tool: Literal["search_index", "read_section", "search_arxiv"] = Field(
        description="Best initial tool to call given the question."
    )


class ToolDecision(BaseModel):
    action: Literal["search_index", "read_section", "search_arxiv", "finish"] = Field(
        description="Next tool to execute, or 'finish' when evidence is sufficient to answer."
    )
    query: str | None = Field(
        default=None,
        description="Search query when action is 'search_index' or 'search_arxiv'.",
    )
    paper_id: str | None = Field(
        default=None,
        description="Exact paper_id from the local catalog when action is 'read_section'.",
    )
    section: str | None = Field(
        default=None,
        description="Section heading or keyword when action is 'read_section'.",
    )
    reason: str = Field(
        description="Clear explanation for choosing this tool (or finishing) right now."
    )


class RetrievalGrade(BaseModel):
    sufficient: bool = Field(
        description="True ONLY if the evidence collected so far can answer the user's question accurately with citations."
    )
    score: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score (0.0 to 1.0) in the quality and completeness of retrieved evidence.",
    )
    rationale: str = Field(
        description="Why the retrieved evidence is sufficient or weak."
    )
    needs_rewrite: bool = Field(
        description="True if the last search returned weak/irrelevant results and rewriting the query could help."
    )


class RewrittenQuery(BaseModel):
    rewritten_query: str = Field(
        description="Improved, more specific academic search query targeting missing concepts/terminology."
    )
    reason: str = Field(description="What changed and why it should improve retrieval.")


class SynthesizedAnswer(BaseModel):
    """Structured final synthesis output enforcing explicit evidence-sufficiency status."""

    answer: str = Field(
        description=(
            "Clear, well-structured academic answer grounded ONLY in the provided evidence. "
            "Cite claims strictly using ONLY labels from the Allowed Citation Labels list."
        )
    )
    evidence_status: Literal["supported", "partial", "insufficient"] = Field(
        description=(
            "'supported': provided evidence directly and fully answers the question. "
            "'partial': provided evidence substantively answers key parts of the question, "
            "though some secondary detail or section is missing. "
            "'insufficient': provided evidence cannot answer the core question (e.g., wrong topic, "
            "no matching arXiv papers, or key compared paper missing)."
        )
    )
    limitation_reason: str | None = Field(
        default=None,
        description=(
            "Concise note explaining missing details/gaps when evidence_status is 'partial' or "
            "'insufficient'; otherwise null."
        ),
    )


class AgentState(TypedDict):
    trace_id: str
    question: str
    active_query: str
    intent: str
    catalog_summary: str
    target_paper_ids: list[str]
    recommended_first_tool: str

    # Hard guardrails enforced in code
    tool_calls_used: int
    max_tool_calls: int
    rewrite_count: int
    max_query_rewrites: int

    # Execution state
    pending_action: dict[str, Any] | None
    last_tool_name: str | None
    last_tool_error: str | None
    tool_history: list[str]
    evidence: list[dict[str, Any]]
    discovered_papers: list[dict[str, Any]]

    # Quality assessment
    grading_sufficient: bool
    grading_score: float
    grading_rationale: str
    needs_rewrite: bool
    should_finish: bool

    # Final output & telemetry
    answer: str
    insufficient_evidence: bool
    limitations: str | None
    trace_steps: list[dict[str, Any]]
    input_tokens: int
    output_tokens: int
    total_tokens: int
    started_at: float
