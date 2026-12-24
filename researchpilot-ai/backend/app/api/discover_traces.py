"""External arXiv discovery and execution trace inspection endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Query

from app.config import get_settings
from app.services.trace_store import get_trace, list_traces
from app.tools.search_arxiv import run_search_arxiv
from app.tools.search_index import run_search_index

router = APIRouter(prefix="/api", tags=["discovery_and_traces"])


@router.get("/discover")
def discover_papers(q: str = Query(..., min_length=2), max_results: int = Query(5, ge=1, le=15)) -> dict:
    return run_search_arxiv(q, max_results=max_results)


@router.get("/search")
def search_local(q: str = Query(..., min_length=2), k: int = Query(5, ge=1, le=15)) -> dict:
    try:
        hits = run_search_index(q, k=k)
        return {"query": q, "count": len(hits), "results": [h.model_dump() for h in hits]}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/traces")
def get_recent_traces(limit: int = Query(30, ge=1, le=100)) -> list[dict]:
    return [t.model_dump() for t in list_traces(limit=limit)]


@router.get("/traces/{trace_id}")
def get_single_trace(trace_id: str) -> dict:
    trace = get_trace(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
    return trace.model_dump()


@router.get("/evaluation")
def get_evaluation_summaries() -> dict:
    """Read-only endpoint exposing actual saved V1 and V2 evaluation summaries."""
    eval_dir = get_settings().data_path / "evaluation"

    def _read_json(name: str):
        path = eval_dir / name
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    return {
        "v1_summary": _read_json("evaluation_summary.json"),
        "v2_summary": _read_json("evaluation_v2_summary.json"),
    }
