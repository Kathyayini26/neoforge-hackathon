"""FastAPI application entry point for ResearchPilot AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.discover_traces import router as discover_traces_router
from app.api.papers import router as papers_router
from app.api.query import router as query_router
from app.config import get_settings
from app.ingestion.download_papers import load_manifest
from app.logging_config import setup_logging
from app.vectorstore.qdrant_client import close_qdrant_client, collection_stats


@asynccontextmanager
async def lifespan(_app: FastAPI):
    setup_logging()
    yield
    close_qdrant_client()


settings = get_settings()

app = FastAPI(
    title="ResearchPilot AI API",
    description="Agentic RAG research assistant powered by LangChain, Qdrant, LangGraph, Docling, and Google Gemini.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(query_router)
app.include_router(papers_router)
app.include_router(discover_traces_router)


@app.get("/api/health", tags=["health"])
def health_check() -> dict:
    manifest = load_manifest()
    try:
        qdrant = collection_stats()
    except Exception as exc:
        qdrant = {"exists": False, "error": str(exc)}
    return {
        "status": "ok",
        "service": "ResearchPilot AI",
        "gemini_configured": settings.has_gemini_key(),
        "gemini_model": settings.gemini_model,
        "gemini_embedding_model": settings.gemini_embedding_model,
        "qdrant": qdrant,
        "papers_total": len(manifest),
        "papers_indexed": sum(1 for p in manifest.values() if p.indexed),
        "guardrails": {
            "max_tool_calls": settings.max_tool_calls,
            "max_query_rewrites": settings.max_query_rewrites,
        },
    }
