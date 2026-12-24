"""LangGraph nodes implementing classification, tool routing, execution, grading, rewriting, and synthesis."""

from __future__ import annotations

import logging
import re
import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.prompts import (
    CLASSIFY_SYSTEM,
    DECIDE_TOOL_SYSTEM,
    GRADE_SYSTEM,
    REWRITE_SYSTEM,
    SYNTHESIS_SYSTEM,
)
from app.agent.state import (
    AgentState,
    QuestionClassification,
    RetrievalGrade,
    RewrittenQuery,
    SynthesizedAnswer,
    ToolDecision,
)
from app.ingestion.download_papers import load_manifest
from app.llm.gemini import extract_text_content, get_llm
from app.schemas.trace import TokenUsage, TraceStep
from app.services.trace_store import utc_now_iso
from app.tools.read_section import run_read_section
from app.tools.search_arxiv import run_search_arxiv
from app.tools.search_index import run_search_index

logger = logging.getLogger(__name__)


def build_catalog_summary(
    target_paper_ids: list[str] | None = None,
    include_sections: bool = False,
) -> str:
    """Build a token-efficient catalog index for planner prompts.

    Uses a compact one-line-per-paper format by default (~6x smaller than listing
    every section of all 30 papers). Section names are included only on demand for
    explicitly targeted paper_ids.
    """
    manifest = load_manifest()
    if not manifest:
        return "(No papers are currently indexed locally.)"
    targets = set(target_paper_ids or [])
    lines = []
    for rec in sorted(manifest.values(), key=lambda r: r.paper_id):
        if include_sections and rec.paper_id in targets and rec.sections:
            sec_preview = ", ".join(rec.sections[:12])
            if len(rec.sections) > 12:
                sec_preview += f", +{len(rec.sections) - 12} more"
            lines.append(f"- {rec.paper_id} ({rec.year}): {rec.title} [sections: {sec_preview}]")
        else:
            lines.append(f"- {rec.paper_id} ({rec.year}): {rec.title}")
    return "\n".join(lines)


def validate_and_sanitize_citations(
    answer_text: str, valid_labels: set[str]
) -> tuple[str, list[str]]:
    """Verify every bracketed [S#] / [A#] citation maps to a real retrieved source.

    Strips any invalid/fabricated citation label deterministically while keeping valid
    citations intact (e.g. `[A1, S1]` -> `[S1]`, `([A1] / [S1])` -> `[S1]`).
    Returns `(sanitized_text, removed_labels)`.
    """
    removed: list[str] = []

    def _replace_bracket(match: re.Match[str]) -> str:
        inner = match.group(1)
        tokens = [t.strip() for t in inner.split(",") if t.strip()]
        kept: list[str] = []
        for tok in tokens:
            if tok in valid_labels:
                kept.append(tok)
            else:
                removed.append(tok)
        return f"[{', '.join(kept)}]" if kept else ""

    sanitized = re.sub(r"\[([SA]\d+(?:\s*,\s*[SA]\d+)*)\]", _replace_bracket, answer_text)
    if removed:
        # Clean leftover empty separators like `( / [S1])` or double spaces before punctuation
        sanitized = re.sub(r"\(\s*/\s*(\[S\d+[^\]]*\])\)", r"\1", sanitized)
        sanitized = re.sub(r"\(\s*\)", "", sanitized)
        sanitized = re.sub(r"[ \t]{2,}", " ", sanitized)
        sanitized = re.sub(r" +([.,;:])", r"\1", sanitized)
    return sanitized.strip(), sorted(set(removed))


def resolve_agent_sufficiency(
    has_evidence: bool,
    parsed: SynthesizedAnswer,
    last_tool_error: str | None = None,
) -> tuple[bool, str | None]:
    """Resolve final `(insufficient_evidence, limitations)` cleanly across supported/partial/insufficient."""
    if not has_evidence:
        return (
            True,
            (parsed.limitation_reason or "").strip()
            or "No relevant evidence was retrieved within the 5-tool-call budget.",
        )
    if parsed.evidence_status == "insufficient":
        return (
            True,
            (parsed.limitation_reason or "").strip()
            or "Retrieved evidence was insufficient to answer the core question.",
        )
    if parsed.evidence_status == "partial":
        note = (parsed.limitation_reason or "").strip() or "Answer covers key aspects; some secondary details were not retrieved."
        if last_tool_error:
            note = f"{note} (Tool note: {last_tool_error})"
        return False, note
    if last_tool_error:
        return False, f"Note: one tool call encountered an issue ({last_tool_error})."
    return False, None


def _add_tokens(state: AgentState, usage: TokenUsage) -> dict[str, int]:
    return {
        "input_tokens": state["input_tokens"] + usage.input_tokens,
        "output_tokens": state["output_tokens"] + usage.output_tokens,
        "total_tokens": state["total_tokens"] + usage.total_tokens,
    }


def _invoke_structured(schema, system_text: str, human_text: str) -> tuple[Any, TokenUsage]:
    llm = get_llm(temperature=0.0)
    structured_llm = llm.with_structured_output(schema, include_raw=True)
    result = structured_llm.invoke(
        [SystemMessage(content=system_text), HumanMessage(content=human_text)]
    )
    raw_msg = result.get("raw")
    meta = getattr(raw_msg, "usage_metadata", None) or {}
    in_tok = int(meta.get("input_tokens", 0) or 0)
    out_tok = int(meta.get("output_tokens", 0) or 0)
    total = int(meta.get("total_tokens", in_tok + out_tok) or (in_tok + out_tok))
    parsed = result.get("parsed")
    if parsed is None:
        raise RuntimeError(f"Structured output parsing failed for {schema.__name__}: {result.get('parsing_error')}")
    return parsed, TokenUsage(input_tokens=in_tok, output_tokens=out_tok, total_tokens=total)


def _append_step(state: AgentState, step: TraceStep) -> list[dict[str, Any]]:
    return [*state["trace_steps"], step.model_dump()]


def _evidence_digest(evidence: list[dict[str, Any]], discovered: list[dict[str, Any]]) -> str:
    parts = []
    if evidence:
        parts.append("LOCAL EVIDENCE COLLECTED:")
        for idx, e in enumerate(evidence[:8], start=1):
            snippet = str(e.get("content", ""))[:450].replace("\n", " ")
            parts.append(
                f"[S{idx}] {e.get('paper_id')} | {e.get('paper_title')} | "
                f"Sec: {e.get('section_name')} | p.{e.get('page_number')}\n  {snippet}"
            )
    if discovered:
        parts.append("\nARXIV DISCOVERED PAPERS:")
        for idx, p in enumerate(discovered[:8], start=1):
            authors = ", ".join(p.get("authors", [])[:3])
            abstract = str(p.get("abstract", ""))[:320]
            parts.append(
                f"[A{idx}] {p.get('title')} ({p.get('published', '')[:10]}) — {authors}\n"
                f"  URL: {p.get('arxiv_url')}\n  Abstract: {abstract}"
            )
    return "\n".join(parts) if parts else "(No evidence collected yet.)"


def classify_node(state: AgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    catalog = build_catalog_summary(include_sections=False)
    classification, tokens = _invoke_structured(
        QuestionClassification,
        CLASSIFY_SYSTEM.format(catalog=catalog),
        f"Research question: {state['question']}",
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)

    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="classify_and_plan",
        event_type="classify",
        reason=classification.reasoning,
        summary=f"Intent='{classification.intent}', first_tool='{classification.recommended_first_tool}'.",
        duration_ms=ms,
        tokens=tokens,
        timestamp=utc_now_iso(),
    )
    # Build targeted catalog for decide_tool (with section hints ONLY for explicitly targeted papers)
    decide_catalog = (
        "(Discovery query — use `search_arxiv` for external/recent papers; local catalog omitted to save tokens.)"
        if classification.intent == "discovery"
        else build_catalog_summary(
            target_paper_ids=classification.target_paper_ids[:3],
            include_sections=True,
        )
    )
    return {
        "intent": classification.intent,
        "catalog_summary": decide_catalog,
        "target_paper_ids": classification.target_paper_ids,
        "recommended_first_tool": classification.recommended_first_tool,
        "trace_steps": _append_step(state, step),
        **_add_tokens(state, tokens),
    }


def decide_tool_node(state: AgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    remaining = state["max_tool_calls"] - state["tool_calls_used"]

    # Hard code-level budget check before even asking the LLM
    if remaining <= 0:
        return {"should_finish": True, "pending_action": None}

    digest = _evidence_digest(state["evidence"], state["discovered_papers"])
    history = "\n".join(f"- {h}" for h in state["tool_history"]) or "(none yet)"

    human_prompt = (
        f"User question: {state['question']}\n"
        f"Classified intent: {state['intent']}\n"
        f"Active search query: {state['active_query']}\n"
        f"Target paper_ids (if identified): {state['target_paper_ids']}\n"
        f"Tool calls used so far ({state['tool_calls_used']}/{state['max_tool_calls']}):\n{history}\n\n"
        f"Previous grade: sufficient={state['grading_sufficient']}, score={state['grading_score']}, "
        f"rationale='{state['grading_rationale']}'\n"
        f"Last tool error: {state['last_tool_error']}\n\n"
        f"{digest}"
    )

    decision, tokens = _invoke_structured(
        ToolDecision,
        DECIDE_TOOL_SYSTEM.format(
            remaining=remaining,
            max_calls=state["max_tool_calls"],
            catalog=state["catalog_summary"],
        ),
        human_prompt,
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)

    if decision.action == "finish":
        step = TraceStep(
            step_index=len(state["trace_steps"]) + 1,
            node="agent_decide_tool",
            event_type="tool_decision",
            tool_name="finish",
            reason=decision.reason,
            summary="Agent decided enough evidence is available to answer.",
            duration_ms=ms,
            tokens=tokens,
            timestamp=utc_now_iso(),
        )
        return {
            "should_finish": True,
            "pending_action": None,
            "trace_steps": _append_step(state, step),
            **_add_tokens(state, tokens),
        }

    # Build normalized tool arguments
    tool_args: dict[str, Any]
    if decision.action == "read_section":
        tool_args = {
            "paper_id": (decision.paper_id or (state["target_paper_ids"][0] if state["target_paper_ids"] else "")),
            "section": decision.section or "Abstract",
        }
    else:
        tool_args = {"query": (decision.query or state["active_query"]).strip()}

    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="agent_decide_tool",
        event_type="tool_decision",
        tool_name=decision.action,
        tool_args=tool_args,
        reason=decision.reason,
        summary=f"Selected `{decision.action}` with args={tool_args}.",
        duration_ms=ms,
        tokens=tokens,
        timestamp=utc_now_iso(),
    )
    return {
        "should_finish": False,
        "pending_action": {"name": decision.action, "args": tool_args, "reason": decision.reason},
        "trace_steps": _append_step(state, step),
        **_add_tokens(state, tokens),
    }


def execute_tool_node(state: AgentState) -> dict[str, Any]:
    # Hard guardrail: never exceed max_tool_calls even if routed erroneously
    if state["tool_calls_used"] >= state["max_tool_calls"]:
        return {"should_finish": True, "pending_action": None}

    action = state["pending_action"]
    if not action:
        return {"should_finish": True}

    name = action["name"]
    args = action["args"]
    reason = action.get("reason", "")

    t0 = time.perf_counter()
    new_evidence = list(state["evidence"])
    new_discovered = list(state["discovered_papers"])
    seen_chunks = {e.get("chunk_id") for e in new_evidence if e.get("chunk_id")}
    seen_arxiv = {p.get("arxiv_id") for p in new_discovered if p.get("arxiv_id")}
    result_count = 0
    error_msg: str | None = None
    summary = ""

    if name == "search_index":
        try:
            hits = run_search_index(args["query"])
            result_count = len(hits)
            added = 0
            for h in hits:
                d = h.model_dump()
                if d["chunk_id"] not in seen_chunks:
                    new_evidence.append(d)
                    seen_chunks.add(d["chunk_id"])
                    added += 1
            summary = f"search_index returned {result_count} passages ({added} new)."
        except Exception as exc:
            error_msg = str(exc)
            summary = f"search_index failed: {error_msg}"

    elif name == "read_section":
        res = run_read_section(args["paper_id"], args["section"])
        error_msg = res.get("error")
        items = res.get("results", [])
        result_count = len(items)
        added = 0
        for d in items:
            cid = d.get("chunk_id")
            if cid and cid not in seen_chunks:
                new_evidence.append(d)
                seen_chunks.add(cid)
                added += 1
        if res.get("found"):
            summary = f"read_section loaded '{res.get('section')}' from {res.get('paper_id')} ({added} new)."
        else:
            avail = res.get("available_sections") or []
            hint = f" Available sections: {', '.join(avail[:8])}" if avail else ""
            summary = f"read_section miss for {args['paper_id']} / '{args['section']}'.{hint}"
            if hint and error_msg:
                error_msg = f"{error_msg}{hint}"

    elif name == "search_arxiv":
        res = run_search_arxiv(args["query"], max_results=5)
        error_msg = res.get("error")
        items = res.get("results", [])
        result_count = len(items)
        added = 0
        for p in items:
            aid = p.get("arxiv_id")
            if aid and aid not in seen_arxiv:
                new_discovered.append(p)
                seen_arxiv.add(aid)
                added += 1
        if error_msg:
            summary = f"search_arxiv error: {error_msg}"
        else:
            summary = f"search_arxiv discovered {result_count} papers ({added} new)."

    ms = round((time.perf_counter() - t0) * 1000, 1)
    updated_calls = state["tool_calls_used"] + 1
    history_entry = f"#{updated_calls} {name}({args}) -> {summary}"

    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="execute_tool",
        event_type="tool_execution",
        tool_name=name,
        tool_args=args,
        reason=reason,
        summary=summary,
        result_count=result_count,
        duration_ms=ms,
        timestamp=utc_now_iso(),
    )

    return {
        "tool_calls_used": updated_calls,
        "last_tool_name": name,
        "last_tool_error": error_msg,
        "tool_history": [*state["tool_history"], history_entry],
        "evidence": new_evidence,
        "discovered_papers": new_discovered,
        "pending_action": None,
        "trace_steps": _append_step(state, step),
    }


def grade_node(state: AgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    digest = _evidence_digest(state["evidence"], state["discovered_papers"])
    grade, tokens = _invoke_structured(
        RetrievalGrade,
        GRADE_SYSTEM,
        (
            f"Question: {state['question']}\n"
            f"Intent: {state['intent']}\n"
            f"Last tool called: {state['last_tool_name']}\n"
            f"Last tool error: {state['last_tool_error']}\n"
            f"Tool calls used: {state['tool_calls_used']}/{state['max_tool_calls']}\n\n"
            f"{digest}"
        ),
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)

    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="grade_retrieval",
        event_type="grading",
        reason=grade.rationale,
        summary=f"sufficient={grade.sufficient}, score={grade.score:.2f}, needs_rewrite={grade.needs_rewrite}",
        grading_sufficient=grade.sufficient,
        grading_score=grade.score,
        duration_ms=ms,
        tokens=tokens,
        timestamp=utc_now_iso(),
    )
    return {
        "grading_sufficient": grade.sufficient,
        "grading_score": grade.score,
        "grading_rationale": grade.rationale,
        "needs_rewrite": grade.needs_rewrite,
        "trace_steps": _append_step(state, step),
        **_add_tokens(state, tokens),
    }


def rewrite_node(state: AgentState) -> dict[str, Any]:
    # Hard guardrail: enforce max_query_rewrites (1) in code
    if state["rewrite_count"] >= state["max_query_rewrites"]:
        return {}

    t0 = time.perf_counter()
    old_query = state["active_query"]
    rewritten, tokens = _invoke_structured(
        RewrittenQuery,
        REWRITE_SYSTEM,
        (
            f"Original user question: {state['question']}\n"
            f"Previous weak query: {old_query}\n"
            f"Why retrieval was weak: {state['grading_rationale']}\n"
            f"Last tool used: {state['last_tool_name']}"
        ),
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)
    new_query = rewritten.rewritten_query.strip()

    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="rewrite_query",
        event_type="query_rewrite",
        reason=rewritten.reason,
        summary=f"Rewrote query (1/1): '{old_query}' -> '{new_query}'",
        query_before=old_query,
        query_after=new_query,
        duration_ms=ms,
        tokens=tokens,
        timestamp=utc_now_iso(),
    )
    return {
        "active_query": new_query,
        "rewrite_count": state["rewrite_count"] + 1,
        "needs_rewrite": False,
        "trace_steps": _append_step(state, step),
        **_add_tokens(state, tokens),
    }


def synthesize_node(state: AgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    evidence = state["evidence"]
    discovered = state["discovered_papers"]

    context_blocks: list[str] = []
    valid_labels: set[str] = set()
    for idx, e in enumerate(evidence, start=1):
        lbl = f"S{idx}"
        valid_labels.add(lbl)
        context_blocks.append(
            f"[{lbl}] Paper: {e.get('paper_title')} (paper_id={e.get('paper_id')})\n"
            f"Section: {e.get('section_name')} | Page: {e.get('page_number')} | Score: {e.get('score')}\n"
            f"{e.get('content')}"
        )
    for idx, p in enumerate(discovered, start=1):
        lbl = f"A{idx}"
        valid_labels.add(lbl)
        authors = ", ".join(p.get("authors", [])[:6])
        context_blocks.append(
            f"[{lbl}] arXiv Paper: {p.get('title')} (arxiv_id={p.get('arxiv_id')})\n"
            f"Authors: {authors} | Published: {p.get('published', '')[:10]}\n"
            f"URL: {p.get('arxiv_url')}\n"
            f"Abstract: {p.get('abstract')}"
        )

    allowed_labels_str = (
        ", ".join(f"[{lbl}]" for lbl in sorted(valid_labels, key=lambda x: (x[0] != "S", int(x[1:]))))
        if valid_labels
        else "(NONE — no evidence was retrieved)"
    )
    context_str = "\n\n---\n\n".join(context_blocks) if context_blocks else "(No evidence was retrieved.)"

    parsed, tokens = _invoke_structured(
        SynthesizedAnswer,
        SYNTHESIS_SYSTEM.format(allowed_labels=allowed_labels_str),
        (
            f"Question: {state['question']}\n"
            f"Intermediate evidence check: sufficient={state['grading_sufficient']} "
            f"(score={state['grading_score']:.2f}) — {state['grading_rationale']}\n"
            f"Last tool error (if any): {state['last_tool_error']}\n\n"
            f"Evidence:\n{context_str}"
        ),
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)

    answer_text, removed_labels = validate_and_sanitize_citations(parsed.answer, valid_labels)
    if removed_labels:
        logger.warning("Sanitized invalid citation labels from synthesis output: %s", removed_labels)

    insufficient, limitations = resolve_agent_sufficiency(
        has_evidence=bool(evidence or discovered),
        parsed=parsed,
        last_tool_error=state["last_tool_error"],
    )

    sanitized_note = f"; sanitized invalid labels {removed_labels}" if removed_labels else ""
    step = TraceStep(
        step_index=len(state["trace_steps"]) + 1,
        node="synthesize_answer",
        event_type="synthesis",
        reason="Synthesize grounded answer with citation-label validation and explicit evidence status.",
        summary=(
            f"Generated final answer (status={parsed.evidence_status}, "
            f"insufficient_evidence={insufficient}{sanitized_note})."
        ),
        duration_ms=ms,
        tokens=tokens,
        timestamp=utc_now_iso(),
    )
    return {
        "answer": answer_text,
        "insufficient_evidence": insufficient,
        "limitations": limitations,
        "trace_steps": _append_step(state, step),
        **_add_tokens(state, tokens),
    }
