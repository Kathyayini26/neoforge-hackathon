"""Research query endpoints for Agentic RAG (LangGraph) and Plain RAG baseline."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.agent.graph import run_agentic_rag
from app.rag.plain_rag import run_plain_rag
from app.schemas.chat import QueryRequest, QueryResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/query", tags=["query"])


@router.post("", response_model=QueryResponse)
def query_research(req: QueryRequest) -> QueryResponse:
    try:
        if req.mode == "plain_rag":
            return run_plain_rag(req.question, top_k=req.top_k)
        return run_agentic_rag(req.question)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Query failed")
        raise HTTPException(status_code=500, detail=f"Query execution failed: {exc}") from exc


@router.post("/baseline", response_model=QueryResponse)
def query_baseline(req: QueryRequest) -> QueryResponse:
    try:
        return run_plain_rag(req.question, top_k=req.top_k)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Baseline query failed")
        raise HTTPException(status_code=500, detail=f"Baseline query failed: {exc}") from exc
