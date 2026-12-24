"""LangChain QdrantVectorStore wrapper and metadata-filtered retrievers."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client.models import FieldCondition, Filter, MatchText, MatchValue

from app.config import get_settings
from app.llm.gemini import get_embeddings
from app.schemas.papers import EvidenceChunk
from app.vectorstore.qdrant_client import ensure_collection, get_qdrant_client

logger = logging.getLogger(__name__)


def get_vector_store(create_if_missing: bool = False) -> QdrantVectorStore:
    """Return a LangChain QdrantVectorStore backed by the shared QdrantClient."""
    settings = get_settings()
    client = get_qdrant_client()
    embeddings = get_embeddings()

    existing = {c.name for c in client.get_collections().collections}
    if settings.qdrant_collection not in existing:
        if not create_if_missing:
            raise RuntimeError(
                f"Qdrant collection '{settings.qdrant_collection}' does not exist yet. "
                "Run the ingestion pipeline first."
            )
        # Probe exact embedding dimension once when creating the collection
        probe_vec = embeddings.embed_query("dimension probe")
        ensure_collection(len(probe_vec))

    return QdrantVectorStore(
        client=client,
        collection_name=settings.qdrant_collection,
        embedding=embeddings,
    )


def document_to_evidence(doc: Document, score: float | None = None) -> EvidenceChunk:
    meta = doc.metadata or {}
    return EvidenceChunk(
        chunk_id=str(meta.get("chunk_id", "")),
        paper_id=str(meta.get("paper_id", "")),
        paper_title=str(meta.get("paper_title", "Unknown Paper")),
        section_name=str(meta.get("section_name", "Unknown Section")),
        page_number=meta.get("page_number"),
        source=str(meta.get("source", "")),
        arxiv_url=meta.get("arxiv_url"),
        score=round(float(score), 4) if score is not None else None,
        content=doc.page_content,
    )


def similarity_search_evidence(
    query: str,
    k: int | None = None,
    paper_id: str | None = None,
) -> list[EvidenceChunk]:
    """Run semantic similarity search via LangChain QdrantVectorStore."""
    settings = get_settings()
    top_k = k or settings.retrieval_top_k
    store = get_vector_store(create_if_missing=False)

    qdrant_filter: Filter | None = None
    if paper_id:
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="metadata.paper_id",
                    match=MatchValue(value=paper_id),
                )
            ]
        )

    results = store.similarity_search_with_score(
        query=query,
        k=top_k,
        filter=qdrant_filter,
    )
    return [document_to_evidence(doc, score=score) for doc, score in results]


def get_langchain_retriever(k: int | None = None, paper_id: str | None = None):
    """Return a standard LangChain VectorStoreRetriever for LCEL pipelines."""
    settings = get_settings()
    store = get_vector_store(create_if_missing=False)
    search_kwargs: dict[str, Any] = {"k": k or settings.retrieval_top_k}
    if paper_id:
        search_kwargs["filter"] = Filter(
            must=[
                FieldCondition(
                    key="metadata.paper_id",
                    match=MatchValue(value=paper_id),
                )
            ]
        )
    return store.as_retriever(search_type="similarity", search_kwargs=search_kwargs)


def scroll_section_chunks(paper_id: str, section_query: str) -> list[EvidenceChunk]:
    """Retrieve chunks belonging to a specific paper_id and matching section_name from Qdrant."""
    settings = get_settings()
    client = get_qdrant_client()
    existing = {c.name for c in client.get_collections().collections}
    if settings.qdrant_collection not in existing:
        return []

    records, _ = client.scroll(
        collection_name=settings.qdrant_collection,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="metadata.paper_id",
                    match=MatchValue(value=paper_id),
                ),
                FieldCondition(
                    key="metadata.section_name",
                    match=MatchText(text=section_query),
                ),
            ]
        ),
        limit=50,
        with_payload=True,
        with_vectors=False,
    )

    items: list[tuple[int, int, EvidenceChunk]] = []
    for rec in records:
        payload = rec.payload or {}
        content = str(payload.get("page_content", ""))
        meta = payload.get("metadata", {}) or {}
        items.append(
            (
                int(meta.get("section_order", 0)),
                int(meta.get("chunk_index", 0)),
                EvidenceChunk(
                    chunk_id=str(meta.get("chunk_id", "")),
                    paper_id=str(meta.get("paper_id", "")),
                    paper_title=str(meta.get("paper_title", "Unknown Paper")),
                    section_name=str(meta.get("section_name", "Unknown Section")),
                    page_number=meta.get("page_number"),
                    source=str(meta.get("source", "")),
                    arxiv_url=meta.get("arxiv_url"),
                    score=1.0,
                    content=content,
                ),
            )
        )
    items.sort(key=lambda x: (x[0], x[1]))
    return [item[2] for item in items]
