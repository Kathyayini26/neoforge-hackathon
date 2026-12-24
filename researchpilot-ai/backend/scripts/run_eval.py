"""Resumable 30-question benchmark runner comparing Plain RAG vs LangGraph Agentic RAG.

Calls the live FastAPI endpoints (`POST /api/query/baseline` and `POST /api/query`) so
the Qdrant collection and running server remain untouched and the exact production HTTP
path is evaluated. Checkpoints every single question to disk so interrupted runs resume
without rerunning completed questions.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
EVAL_DIR = PROJECT_ROOT / "data" / "evaluation"

sys.path.insert(0, str(BACKEND_ROOT))

from app.llm.gemini import get_llm
from app.logging_config import setup_logging

setup_logging()
logger = logging.getLogger("run_eval")

QUESTIONS_FILE = EVAL_DIR / "evaluation_questions.json"
PLAIN_FILE = EVAL_DIR / "plain_rag_results.json"
AGENTIC_FILE = EVAL_DIR / "agentic_rag_results.json"
SUMMARY_FILE = EVAL_DIR / "evaluation_summary.json"
REPORT_FILE = EVAL_DIR / "evaluation_report.md"

API_BASE = "http://127.0.0.1:8000"


class RubricScore(BaseModel):
    """Provisional LLM-assisted rubric evaluation (clearly labeled for human review)."""

    factual_correctness: int = Field(ge=0, le=2, description="0=wrong/missing/fails task, 1=partially correct, 2=accurate and complete.")
    evidence_grounding: int = Field(ge=0, le=2, description="0=unsupported/fabricated, 1=partially grounded, 2=strictly grounded in provided evidence.")
    citation_accuracy: int = Field(ge=0, le=2, description="0=missing/wrong citations, 1=some citations inaccurate or vague, 2=all key claims cite valid returned labels.")
    completeness: int = Field(ge=0, le=2, description="0=does not answer question, 1=misses parts, 2=covers all required elements.")
    rationale: str = Field(description="Concise 1-2 sentence rationale citing actual answer/evidence details for human reviewers.")


RUBRIC_SYSTEM = """You are a strict academic benchmark grader assisting human reviewers.
Score the system's answer from 0 to 2 on each rubric dimension using ONLY the question,
criteria, returned evidence/citations, and answer below.

IMPORTANT RULES:
- For `discovery` questions: if a system honestly abstains because local papers cannot answer (e.g., Plain RAG baseline), factual_correctness MUST be 0 (did not fulfill discovery), completeness 0, while evidence_grounding can be 2 if it made zero fabricated claims and citation_accuracy 2 if citations genuinely support its limitation note.
- For `discovery` questions where external arXiv papers WERE returned: check whether the answer accurately cites real returned `[A#]` papers and does not fabricate titles/dates/URLs.
- Be conservative and fair; your scores are provisional estimates for human review.
"""


def _load_json_dict(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {item["question_id"]: item for item in raw if "question_id" in item}
    return raw


def _save_json_list(path: Path, data: dict[str, Any], order: list[str]) -> None:
    ordered = [data[qid] for qid in order if qid in data]
    path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")


def _extract_cited_labels(answer: str) -> set[str]:
    found: set[str] = set()
    for match in re.findall(r"\[([SA]\d+(?:\s*,\s*[SA]\d+)*)\]", answer or ""):
        for tok in match.split(","):
            found.add(tok.strip())
    return found


def _compute_deterministic_metrics(q: dict[str, Any], resp: dict[str, Any], mode: str) -> dict[str, Any]:
    trace = resp.get("trace", {}) or {}
    citations = resp.get("citations", []) or []
    evidence = resp.get("evidence", []) or []
    discovered = resp.get("discovered_papers", []) or []
    steps = trace.get("steps", []) or []
    answer = resp.get("answer", "") or ""
    insufficient = bool(resp.get("insufficient_evidence", False))

    retrieved_paper_ids = sorted(
        {
            str(c.get("paper_id"))
            for c in citations
            if c.get("paper_id")
        }
        | {str(e.get("paper_id")) for e in evidence if e.get("paper_id")}
    )
    expected_ids = q.get("expected_paper_ids", []) or []
    if expected_ids:
        hits = [pid for pid in expected_ids if pid in retrieved_paper_ids]
        paper_recall = round(len(hits) / len(expected_ids), 3)
    else:
        paper_recall = None

    tools_executed = [
        s.get("tool_name")
        for s in steps
        if s.get("event_type") in {"tool_execution", "baseline_retrieval"} and s.get("tool_name")
    ]
    cited_labels = _extract_cited_labels(answer)
    valid_labels = {str(c.get("label")) for c in citations if c.get("label")}
    fabricated_labels = sorted(cited_labels - valid_labels)

    category = q["category"]
    has_arxiv_results = len(discovered) > 0 and all(
        str(p.get("arxiv_url", "")).startswith("https://arxiv.org/abs/") for p in discovered
    )

    if mode == "agentic":
        if category == "single_fact":
            tool_ok = any(t in {"search_index", "read_section"} for t in tools_executed)
        elif category == "comparison":
            # Either hit all expected papers OR retrieved >=2 distinct indexed papers
            tool_ok = (paper_recall is not None and paper_recall >= 1.0) or len(retrieved_paper_ids) >= 2
        else:
            tool_ok = ("search_arxiv" in tools_executed) and has_arxiv_results
    else:
        tool_ok = None  # Plain RAG does not select tools

    if category == "discovery":
        abstention_ok = insufficient if mode == "plain_rag" else (not insufficient and has_arxiv_results)
    else:
        abstention_ok = not insufficient

    guardrails_ok = (
        trace.get("tool_calls_used", 0) <= trace.get("max_tool_calls", 5)
        and trace.get("rewrite_count", 0) <= trace.get("max_query_rewrites", 1)
    )

    return {
        "retrieved_paper_ids": retrieved_paper_ids,
        "expected_paper_recall": paper_recall,
        "tools_executed": tools_executed,
        "tool_selection_appropriate": tool_ok,
        "has_valid_arxiv_discovery": has_arxiv_results,
        "cited_labels_in_answer": sorted(cited_labels),
        "fabricated_labels": fabricated_labels,
        "citation_format_valid": len(fabricated_labels) == 0,
        "abstention_appropriate": abstention_ok,
        "guardrails_respected": guardrails_ok,
        "insufficient_evidence": insufficient,
    }


def _call_api_with_retry(endpoint: str, payload: dict[str, Any], max_attempts: int = 5) -> dict[str, Any]:
    with httpx.Client(timeout=180.0) as client:
        for attempt in range(1, max_attempts + 1):
            try:
                r = client.post(f"{API_BASE}{endpoint}", json=payload)
                if r.status_code == 200:
                    return r.json()
                text = r.text
                retryable = r.status_code in {429, 500, 502, 503, 504} or "RESOURCE_EXHAUSTED" in text
                if "PerDay" in text or "per day" in text.lower():
                    raise RuntimeError(f"Daily quota exhausted on {endpoint}: {text[:300]}")
                if not retryable or attempt == max_attempts:
                    raise RuntimeError(f"HTTP {r.status_code} on {endpoint}: {text[:300]}")
                wait_s = min(15 * attempt, 60)
                logger.warning("Retryable HTTP %d on %s (attempt %d/%d); sleeping %ds...", r.status_code, endpoint, attempt, max_attempts, wait_s)
                time.sleep(wait_s)
            except httpx.TimeoutException:
                if attempt == max_attempts:
                    raise
                logger.warning("Timeout on %s (attempt %d/%d); retrying in 10s...", endpoint, attempt, max_attempts)
                time.sleep(10)
    raise RuntimeError("Exhausted retries.")


def _score_with_rubric(q: dict[str, Any], record: dict[str, Any], max_attempts: int = 4) -> dict[str, Any]:
    llm = get_llm(temperature=0.0).with_structured_output(RubricScore)
    cites_preview = [
        {
            "label": c.get("label"),
            "source_type": c.get("source_type"),
            "paper_id": c.get("paper_id"),
            "paper_title": c.get("paper_title"),
            "section_name": c.get("section_name"),
            "page_number": c.get("page_number"),
            "url": c.get("url"),
        }
        for c in (record.get("citations") or [])[:12]
    ]
    human = (
        f"Question ID: {q['question_id']} | Category: {q['category']}\n"
        f"Question: {q['question']}\n"
        f"Expected paper IDs: {q.get('expected_paper_ids', [])}\n"
        f"Expected evidence hint: {q.get('expected_evidence_hint') or q.get('discovery_criteria')}\n"
        f"Scoring criteria: {q.get('scoring_criteria')}\n\n"
        f"System mode: {record['mode']}\n"
        f"Insufficient evidence flag: {record['metrics']['insufficient_evidence']}\n"
        f"Citations returned:\n{json.dumps(cites_preview, indent=2)}\n\n"
        f"System Answer:\n{record['answer']}"
    )
    for attempt in range(1, max_attempts + 1):
        try:
            score: RubricScore = llm.invoke(
                [SystemMessage(content=RUBRIC_SYSTEM), HumanMessage(content=human)]
            )
            total = (
                score.factual_correctness
                + score.evidence_grounding
                + score.citation_accuracy
                + score.completeness
            )
            return {
                "scoring_method": "llm_assisted_provisional_pending_human_review",
                "factual_correctness": score.factual_correctness,
                "evidence_grounding": score.evidence_grounding,
                "citation_accuracy": score.citation_accuracy,
                "completeness": score.completeness,
                "total_out_of_8": total,
                "pct": round(total / 8.0 * 100.0, 1),
                "rationale": score.rationale,
            }
        except Exception as exc:
            msg = str(exc)
            if "PerDay" in msg or "per day" in msg.lower():
                raise
            if attempt == max_attempts:
                logger.error("Rubric scoring failed for %s/%s: %s", record["mode"], q["question_id"], exc)
                return {"scoring_method": "failed", "error": msg[:250]}
            wait_s = min(15 * attempt, 45)
            logger.warning("Rubric retry %d/%d after %ds: %s", attempt, max_attempts, wait_s, msg[:120])
            time.sleep(wait_s)
    return {"scoring_method": "failed"}


def _run_mode(
    mode: str,
    questions: list[dict[str, Any]],
    out_file: Path,
    order: list[str],
    skip_rubric: bool,
    delay_s: float,
) -> dict[str, Any]:
    endpoint = "/api/query/baseline" if mode == "plain_rag" else "/api/query"
    results = _load_json_dict(out_file)
    logger.info("=== MODE: %s (%d/%d already completed) ===", mode, len(results), len(questions))

    for idx, q in enumerate(questions, start=1):
        qid = q["question_id"]
        if qid in results and results[qid].get("status") == "ok":
            # Ensure rubric scored if requested
            if not skip_rubric and results[qid].get("rubric", {}).get("scoring_method") in {None, "failed"}:
                results[qid]["rubric"] = _score_with_rubric(q, results[qid])
                _save_json_list(out_file, results, order)
            continue

        logger.info("[%s %d/%d] Running %s (%s)...", mode, idx, len(questions), qid, q["category"])
        try:
            payload = {"question": q["question"], "mode": mode}
            resp = _call_api_with_retry(endpoint, payload)
            trace = resp.get("trace", {}) or {}
            metrics = _compute_deterministic_metrics(q, resp, mode)
            record = {
                "question_id": qid,
                "category": q["category"],
                "question": q["question"],
                "mode": mode,
                "status": "ok",
                "trace_id": resp.get("trace_id"),
                "intent": trace.get("intent"),
                "answer": resp.get("answer", ""),
                "limitations": resp.get("limitations"),
                "citations": resp.get("citations", []),
                "discovered_papers": [
                    {
                        "arxiv_id": p.get("arxiv_id"),
                        "title": p.get("title"),
                        "published": (p.get("published") or "")[:10],
                        "arxiv_url": p.get("arxiv_url"),
                    }
                    for p in (resp.get("discovered_papers") or [])
                ],
                "tool_calls_used": trace.get("tool_calls_used", 0),
                "max_tool_calls": trace.get("max_tool_calls", 5 if mode == "agentic" else 1),
                "rewrite_count": trace.get("rewrite_count", 0),
                "max_query_rewrites": trace.get("max_query_rewrites", 1 if mode == "agentic" else 0),
                "duration_ms": trace.get("duration_ms", 0.0),
                "tokens": trace.get("tokens", {}),
                "estimated_cost_usd": trace.get("estimated_cost_usd", 0.0),
                "trace_steps": [
                    {
                        "step_index": s.get("step_index"),
                        "event_type": s.get("event_type"),
                        "tool_name": s.get("tool_name"),
                        "tool_args": s.get("tool_args"),
                        "reason": s.get("reason"),
                        "summary": s.get("summary"),
                        "query_before": s.get("query_before"),
                        "query_after": s.get("query_after"),
                        "grading_sufficient": s.get("grading_sufficient"),
                        "grading_score": s.get("grading_score"),
                        "duration_ms": s.get("duration_ms"),
                    }
                    for s in (trace.get("steps") or [])
                ],
                "metrics": metrics,
                "rubric": {},
            }
            if not skip_rubric:
                record["rubric"] = _score_with_rubric(q, record)
            results[qid] = record
            _save_json_list(out_file, results, order)
            logger.info(
                "  OK %s | %.1fms | tok=%s | calls=%s | rewrites=%s | recall=%s | rubric=%s/8",
                qid,
                record["duration_ms"],
                record["tokens"].get("total_tokens", 0),
                record["tool_calls_used"],
                record["rewrite_count"],
                metrics["expected_paper_recall"],
                record["rubric"].get("total_out_of_8"),
            )
            time.sleep(delay_s)
        except Exception as exc:
            msg = str(exc)
            logger.error("  FAILED %s/%s: %s", mode, qid, msg)
            results[qid] = {
                "question_id": qid,
                "category": q["category"],
                "question": q["question"],
                "mode": mode,
                "status": "error",
                "error": msg[:400],
            }
            _save_json_list(out_file, results, order)
            if "PerDay" in msg or "Daily quota" in msg:
                logger.error("Stopping %s early due to daily quota exhaustion.", mode)
                break
            time.sleep(3.0)

    return results


def _safe_mean(vals: list[float]) -> float:
    return round(statistics.mean(vals), 2) if vals else 0.0


def _safe_median(vals: list[float]) -> float:
    return round(statistics.median(vals), 2) if vals else 0.0


def _aggregate_subset(records: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in records if r.get("status") == "ok"]
    latencies = [float(r.get("duration_ms", 0.0)) for r in ok]
    in_tok = [int(r.get("tokens", {}).get("input_tokens", 0)) for r in ok]
    out_tok = [int(r.get("tokens", {}).get("output_tokens", 0)) for r in ok]
    tot_tok = [int(r.get("tokens", {}).get("total_tokens", 0)) for r in ok]
    costs = [float(r.get("estimated_cost_usd", 0.0)) for r in ok]
    calls = [int(r.get("tool_calls_used", 0)) for r in ok]
    rewrites = [int(r.get("rewrite_count", 0)) for r in ok]

    recalls = [
        float(r["metrics"]["expected_paper_recall"])
        for r in ok
        if r.get("metrics", {}).get("expected_paper_recall") is not None
    ]
    tool_oks = [
        bool(r["metrics"]["tool_selection_appropriate"])
        for r in ok
        if r.get("metrics", {}).get("tool_selection_appropriate") is not None
    ]
    abst_oks = [bool(r["metrics"]["abstention_appropriate"]) for r in ok]
    cite_valid = [bool(r["metrics"]["citation_format_valid"]) for r in ok]
    guard_ok = [bool(r["metrics"]["guardrails_respected"]) for r in ok]

    rubric_ok = [
        r["rubric"]
        for r in ok
        if r.get("rubric", {}).get("scoring_method") == "llm_assisted_provisional_pending_human_review"
    ]

    return {
        "completed": len(ok),
        "total": len(records),
        "errors": sum(1 for r in records if r.get("status") != "ok"),
        "avg_latency_ms": _safe_mean(latencies),
        "median_latency_ms": _safe_median(latencies),
        "avg_input_tokens": _safe_mean(in_tok),
        "avg_output_tokens": _safe_mean(out_tok),
        "avg_total_tokens": _safe_mean(tot_tok),
        "total_tokens": sum(tot_tok),
        "avg_estimated_cost_usd": round(statistics.mean(costs), 6) if costs else 0.0,
        "total_estimated_cost_usd": round(sum(costs), 5),
        "avg_tool_calls": _safe_mean(calls),
        "total_rewrites": sum(rewrites),
        "expected_paper_recall_pct": round(statistics.mean(recalls) * 100, 1) if recalls else None,
        "tool_selection_accuracy_pct": round(sum(tool_oks) / len(tool_oks) * 100, 1) if tool_oks else None,
        "abstention_accuracy_pct": round(sum(abst_oks) / len(abst_oks) * 100, 1) if abst_oks else None,
        "citation_format_valid_pct": round(sum(cite_valid) / len(cite_valid) * 100, 1) if cite_valid else None,
        "guardrails_respected_pct": round(sum(guard_ok) / len(guard_ok) * 100, 1) if guard_ok else None,
        "llm_rubric_avg_factual": _safe_mean([r["factual_correctness"] for r in rubric_ok]) if rubric_ok else None,
        "llm_rubric_avg_grounding": _safe_mean([r["evidence_grounding"] for r in rubric_ok]) if rubric_ok else None,
        "llm_rubric_avg_citation": _safe_mean([r["citation_accuracy"] for r in rubric_ok]) if rubric_ok else None,
        "llm_rubric_avg_completeness": _safe_mean([r["completeness"] for r in rubric_ok]) if rubric_ok else None,
        "llm_rubric_avg_total_8": _safe_mean([r["total_out_of_8"] for r in rubric_ok]) if rubric_ok else None,
        "llm_rubric_avg_pct": _safe_mean([r["pct"] for r in rubric_ok]) if rubric_ok else None,
    }


def _resolve_output_paths(tag: str) -> tuple[Path, Path, Path, Path]:
    if not tag:
        return PLAIN_FILE, AGENTIC_FILE, SUMMARY_FILE, REPORT_FILE
    prefix = f"evaluation_{tag}_"
    return (
        EVAL_DIR / f"{prefix}plain_rag_results.json",
        EVAL_DIR / f"{prefix}agentic_rag_results.json",
        EVAL_DIR / f"{prefix}summary.json",
        EVAL_DIR / f"{prefix}report.md",
    )


def build_summary_and_report(
    questions: list[dict[str, Any]],
    plain_map: dict[str, Any],
    agentic_map: dict[str, Any],
    summary_file: Path = SUMMARY_FILE,
    report_file: Path = REPORT_FILE,
    title_suffix: str = "",
) -> dict[str, Any]:
    order = [q["question_id"] for q in questions]
    plain_list = [plain_map[qid] for qid in order if qid in plain_map]
    agentic_list = [agentic_map[qid] for qid in order if qid in agentic_map]

    categories = ["single_fact", "comparison", "discovery"]
    summary = {
        "dataset_size": len(questions),
        "scoring_note": (
            "Rubric scores (0-8) are LLM-assisted provisional estimates (gemini-3.5-flash-lite) "
            "stored with rationales for human review — NOT objective ground truth. "
            "Latency, token counts, paper recall, citation-label validity, tool selection, "
            "guardrail compliance, and abstention flags are deterministically measured."
        ),
        "cost_note": "Estimated USD costs use approximate reference pricing ($0.30/1M input, $2.50/1M output).",
        "overall": {
            "plain_rag": _aggregate_subset(plain_list),
            "agentic_rag": _aggregate_subset(agentic_list),
        },
        "by_category": {
            cat: {
                "plain_rag": _aggregate_subset([r for r in plain_list if r["category"] == cat]),
                "agentic_rag": _aggregate_subset([r for r in agentic_list if r["category"] == cat]),
            }
            for cat in categories
        },
    }
    summary_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build clean markdown report
    p_all = summary["overall"]["plain_rag"]
    a_all = summary["overall"]["agentic_rag"]

    lines = [
        f"# ResearchPilot AI — 30-Question Evaluation Benchmark Report{title_suffix}",
        "",
        f"> **Scoring Transparency Note:** {summary['scoring_note']}",
        f"> **Cost Note:** {summary['cost_note']}",
        "",
        "## 1. Overall Comparison (30 Questions)",
        "",
        "| Metric | Plain RAG Baseline | Agentic RAG (LangGraph) |",
        "| :--- | :---: | :---: |",
        f"| Completed / Total | {p_all['completed']} / {len(questions)} | {a_all['completed']} / {len(questions)} |",
        f"| Avg / Median Latency (s) | {p_all['avg_latency_ms']/1000:.2f}s / {p_all['median_latency_ms']/1000:.2f}s | {a_all['avg_latency_ms']/1000:.2f}s / {a_all['median_latency_ms']/1000:.2f}s |",
        f"| Avg Total Tokens (In / Out) | {p_all['avg_total_tokens']:.0f} ({p_all['avg_input_tokens']:.0f} / {p_all['avg_output_tokens']:.0f}) | {a_all['avg_total_tokens']:.0f} ({a_all['avg_input_tokens']:.0f} / {a_all['avg_output_tokens']:.0f}) |",
        f"| Total Est. Cost (USD) | ${p_all['total_estimated_cost_usd']:.5f} | ${a_all['total_estimated_cost_usd']:.5f} |",
        f"| Avg Tool Calls | {p_all['avg_tool_calls']:.2f} | {a_all['avg_tool_calls']:.2f} |",
        f"| Total Query Rewrites | {p_all['total_rewrites']} | {a_all['total_rewrites']} |",
        f"| Expected Paper Recall (SF+CP) | {p_all['expected_paper_recall_pct']}% | {a_all['expected_paper_recall_pct']}% |",
        f"| Tool Selection Suitability | n/a | {a_all['tool_selection_accuracy_pct']}% |",
        f"| Abstention Behaviour Accuracy | {p_all['abstention_accuracy_pct']}% | {a_all['abstention_accuracy_pct']}% |",
        f"| Valid Citation Labels (0 fabricated) | {p_all['citation_format_valid_pct']}% | {a_all['citation_format_valid_pct']}% |",
        f"| Guardrails Respected (<=5 calls, <=1 rewrite) | {p_all['guardrails_respected_pct']}% | {a_all['guardrails_respected_pct']}% |",
        f"| Provisional LLM Rubric (0–8) | {p_all['llm_rubric_avg_total_8']} ({p_all['llm_rubric_avg_pct']}%) | {a_all['llm_rubric_avg_total_8']} ({a_all['llm_rubric_avg_pct']}%) |",
        "",
        "## 2. Category-Wise Breakdown",
        "",
        "| Category | System | Completed | Rubric (/8) | Factual (/2) | Grounding (/2) | Citation (/2) | Complete (/2) | Paper Recall | Tool Ok | Abst. Ok | Avg Latency | Avg Tokens | Avg Calls | Rewrites |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for cat in categories:
        for sys_name, label in [("plain_rag", "Plain RAG"), ("agentic_rag", "Agentic RAG")]:
            m = summary["by_category"][cat][sys_name]
            pr = f"{m['expected_paper_recall_pct']}%" if m["expected_paper_recall_pct"] is not None else "n/a"
            to = f"{m['tool_selection_accuracy_pct']}%" if m["tool_selection_accuracy_pct"] is not None else "n/a"
            lines.append(
                f"| `{cat}` | {label} | {m['completed']}/10 | {m['llm_rubric_avg_total_8']} | "
                f"{m['llm_rubric_avg_factual']} | {m['llm_rubric_avg_grounding']} | "
                f"{m['llm_rubric_avg_citation']} | {m['llm_rubric_avg_completeness']} | "
                f"{pr} | {to} | {m['abstention_accuracy_pct']}% | "
                f"{m['avg_latency_ms']/1000:.2f}s | {m['avg_total_tokens']:.0f} | "
                f"{m['avg_tool_calls']:.2f} | {m['total_rewrites']} |"
            )

    lines.extend(["", "## 3. Per-Question Summary Table", ""])
    lines.append("| ID | Category | Plain (/8) | Plain Lat | Plain Abst | Agentic (/8) | Agentic Lat | Tools | Rewrites | Recall (P/A) |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |")
    for q in questions:
        qid = q["question_id"]
        pr = plain_map.get(qid, {})
        ag = agentic_map.get(qid, {})
        p_rub = pr.get("rubric", {}).get("total_out_of_8", "-")
        a_rub = ag.get("rubric", {}).get("total_out_of_8", "-")
        p_lat = f"{pr.get('duration_ms', 0)/1000:.1f}s" if pr.get("status") == "ok" else "ERR"
        a_lat = f"{ag.get('duration_ms', 0)/1000:.1f}s" if ag.get("status") == "ok" else "ERR"
        p_abst = str(pr.get("metrics", {}).get("insufficient_evidence", "-"))
        a_tools = ", ".join(ag.get("metrics", {}).get("tools_executed", [])) or "-"
        a_rw = ag.get("rewrite_count", "-")
        p_rec = pr.get("metrics", {}).get("expected_paper_recall")
        a_rec = ag.get("metrics", {}).get("expected_paper_recall")
        rec_s = f"{p_rec if p_rec is not None else '-'} / {a_rec if a_rec is not None else '-'}"
        lines.append(f"| {qid} | `{q['category']}` | {p_rub} | {p_lat} | {p_abst} | {a_rub} | {a_lat} | `{a_tools}` | {a_rw} | {rec_s} |")

    report_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 30-question ResearchPilot AI benchmark.")
    parser.add_argument("--mode", choices=["both", "plain_rag", "agentic"], default="both")
    parser.add_argument("--skip-rubric", action="store_true")
    parser.add_argument("--delay", type=float, default=1.5)
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--tag", default="", help="Optional output tag (e.g. 'v2') to preserve original results.")
    args = parser.parse_args()

    plain_file, agentic_file, summary_file, report_file = _resolve_output_paths(args.tag)
    title_suffix = f" ({args.tag.upper()})" if args.tag else ""

    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    order = [q["question_id"] for q in questions]

    if not args.summary_only:
        if args.mode in {"both", "plain_rag"}:
            _run_mode("plain_rag", questions, plain_file, order, args.skip_rubric, args.delay)
        if args.mode in {"both", "agentic"}:
            _run_mode("agentic", questions, agentic_file, order, args.skip_rubric, args.delay)

    plain_map = _load_json_dict(plain_file)
    agentic_map = _load_json_dict(agentic_file)
    summary = build_summary_and_report(
        questions,
        plain_map,
        agentic_map,
        summary_file=summary_file,
        report_file=report_file,
        title_suffix=title_suffix,
    )
    print("\n=== BENCHMARK SUMMARY ===")
    print(json.dumps(summary["overall"], indent=2))
    print(f"Saved summary to {summary_file}")
    print(f"Saved report  to {report_file}")


if __name__ == "__main__":
    main()
