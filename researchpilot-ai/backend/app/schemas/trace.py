"""Execution trace schemas for LangGraph runs and plain RAG baseline."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class TraceStep(BaseModel):
    step_index: int
    node: str
    event_type: Literal[
        "classify",
        "tool_decision",
        "tool_execution",
        "grading",
        "query_rewrite",
        "synthesis",
        "baseline_retrieval",
        "error",
    ]
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    reason: str | None = None
    summary: str
    result_count: int | None = None
    query_before: str | None = None
    query_after: str | None = None
    grading_sufficient: bool | None = None
    grading_score: float | None = None
    duration_ms: float = 0.0
    tokens: TokenUsage = Field(default_factory=TokenUsage)
    timestamp: str


class ExecutionTrace(BaseModel):
    trace_id: str
    mode: Literal["agentic", "plain_rag"]
    question: str
    intent: str | None = None
    tool_calls_used: int = 0
    max_tool_calls: int = 5
    rewrite_count: int = 0
    max_query_rewrites: int = 1
    duration_ms: float = 0.0
    tokens: TokenUsage = Field(default_factory=TokenUsage)
    estimated_cost_usd: float = 0.0
    steps: list[TraceStep] = Field(default_factory=list)
    created_at: str
