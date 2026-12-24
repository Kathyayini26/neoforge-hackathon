"""End-to-end ingestion CLI: download -> Docling parse -> LangChain split -> Qdrant index."""

from __future__ import annotations

import argparse
import logging
import re
import time
import uuid

from app.config import get_settings
from app.ingestion.chunker import chunk_parsed_paper
from app.ingestion.docling_parser import parse_pdf_with_docling
from app.ingestion.download_papers import download_corpus, load_manifest, save_manifest
from app.logging_config import setup_logging
from app.vectorstore.qdrant_client import close_qdrant_client, collection_stats, get_qdrant_client
from app.vectorstore.retriever import get_vector_store, similarity_search_evidence

logger = logging.getLogger(__name__)

# Namespace UUID for deterministic, idempotent Qdrant point IDs
CHUNK_UUID_NAMESPACE = uuid.UUID("6f9b7e21-8c34-4a51-9f22-1c8d7a4e5b10")


def _deterministic_point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(CHUNK_UUID_NAMESPACE, chunk_id))


def _existing_point_ids() -> set[str]:
    settings = get_settings()
    client = get_qdrant_client()
    existing_cols = {c.name for c in client.get_collections().collections}
    if settings.qdrant_collection not in existing_cols:
        return set()
    ids: set[str] = set()
    offset = None
    while True:
        records, offset = client.scroll(
            collection_name=settings.qdrant_collection,
            limit=256,
            offset=offset,
            with_payload=False,
            with_vectors=False,
        )
        for rec in records:
            ids.add(str(rec.id))
        if offset is None:
            break
    return ids


def _upsert_batch_with_retry(vector_store, batch_docs, batch_ids, max_attempts: int = 6) -> None:
    for attempt in range(1, max_attempts + 1):
        try:
            vector_store.add_documents(documents=batch_docs, ids=batch_ids)
            return
        except Exception as exc:
            msg = str(exc)
            # Fail fast on daily quota exhaustion — retrying after 60s won't help
            if "PerDay" in msg or "per day" in msg.lower():
                logger.error("Gemini DAILY quota exhausted; stopping cleanly so progress is preserved.")
                raise
            is_rate_limit = "429" in msg or "RESOURCE_EXHAUSTED" in msg
            if not is_rate_limit or attempt == max_attempts:
                raise
            match = re.search(r"retryDelay[\"']?\s*[:=]\s*[\"']?(\d+)", msg)
            wait_s = max(int(match.group(1)) + 5, 20) if match else min(20 * attempt, 70)
            logger.warning(
                "Gemini rate limit hit (attempt %d/%d); sleeping %ds before retry...",
                attempt,
                max_attempts,
                wait_s,
            )
            time.sleep(wait_s)


def index_papers(
    paper_ids: list[str] | None = None,
    force_parse: bool = False,
    skip_embed: bool = False,
    force_reembed: bool = False,
) -> dict:
    """Parse PDFs via Docling, chunk via LangChain, and upsert embeddings into Qdrant."""
    manifest = load_manifest()
    if not manifest:
        raise RuntimeError("No papers found in manifest. Run download_papers first.")

    target_records = [
        rec for pid, rec in sorted(manifest.items()) if not paper_ids or pid in paper_ids
    ]
    if not target_records:
        raise ValueError(f"No matching paper_ids found in manifest: {paper_ids}")

    vector_store = None
    existing_ids: set[str] = set()
    if not skip_embed:
        vector_store = get_vector_store(create_if_missing=True)
        existing_ids = set() if force_reembed else _existing_point_ids()
        logger.info("Existing Qdrant points already indexed: %d", len(existing_ids))

    total_chunks = 0
    total_uploaded = 0
    processed_summary: list[dict] = []

    batch_size = 20
    inter_batch_delay_s = 14.0  # ~85 chunks/min, safely under Gemini Free Tier 100/min

    for rec in target_records:
        parsed = parse_pdf_with_docling(rec, force=force_parse)
        docs = chunk_parsed_paper(parsed)

        rec.sections = [s.section_name for s in parsed.sections]
        rec.chunk_count = len(docs)
        rec.parser_used = parsed.parser_used

        uploaded_for_paper = 0
        if not skip_embed and vector_store is not None and docs:
            pairs = [
                (d, _deterministic_point_id(d.metadata["chunk_id"]))
                for d in docs
            ]
            pending = [(d, pid) for d, pid in pairs if pid not in existing_ids]
            skipped = len(pairs) - len(pending)
            logger.info(
                "Paper %s: total=%d, already_indexed=%d, pending_upload=%d",
                rec.paper_id,
                len(pairs),
                skipped,
                len(pending),
            )
            for start in range(0, len(pending), batch_size):
                chunk_slice = pending[start : start + batch_size]
                batch_docs = [item[0] for item in chunk_slice]
                batch_ids = [item[1] for item in chunk_slice]
                _upsert_batch_with_retry(vector_store, batch_docs, batch_ids)
                existing_ids.update(batch_ids)
                uploaded_for_paper += len(batch_ids)
                total_uploaded += len(batch_ids)
                logger.info(
                    "  Upserted batch %d–%d of %d for %s (total points now ~%d)",
                    start + 1,
                    start + len(batch_ids),
                    len(pending),
                    rec.paper_id,
                    len(existing_ids),
                )
                # Pace requests to stay below Free Tier 100/min quota
                if start + batch_size < len(pending) or rec != target_records[-1]:
                    time.sleep(inter_batch_delay_s)
            rec.indexed = True

        manifest[rec.paper_id] = rec
        save_manifest(manifest)
        total_chunks += len(docs)
        processed_summary.append(
            {
                "paper_id": rec.paper_id,
                "title": rec.title,
                "sections": len(parsed.sections),
                "chunks": len(docs),
                "uploaded": uploaded_for_paper,
                "indexed": rec.indexed,
                "parser_used": rec.parser_used,
            }
        )

    result = {
        "papers_processed": len(processed_summary),
        "total_chunks": total_chunks,
        "total_uploaded": total_uploaded,
        "papers": processed_summary,
        "qdrant": collection_stats() if not skip_embed else {"skipped": True},
    }
    return result


def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser(description="Run ResearchPilot AI ingestion pipeline.")
    parser.add_argument("--download", action="store_true", help="Download starter arXiv PDFs first.")
    parser.add_argument("--ids", nargs="*", help="Optional arXiv IDs (when --download) or paper_ids.")
    parser.add_argument("--force-parse", action="store_true", help="Re-parse cached Docling JSON.")
    parser.add_argument(
        "--parse-only",
        action="store_true",
        help="Run Docling parse + LangChain chunking only (no Gemini API key needed).",
    )
    parser.add_argument(
        "--verify-query",
        default="",
        help="Run a real Qdrant retrieval query after indexing to verify end-to-end.",
    )
    args = parser.parse_args()

    try:
        if args.download:
            download_corpus(arxiv_ids=args.ids)

        summary = index_papers(
            paper_ids=None if args.download else args.ids,
            force_parse=args.force_parse,
            skip_embed=args.parse_only,
        )
        print(f"Processed {summary['papers_processed']} papers, {summary['total_chunks']} chunks.")
        for p in summary["papers"]:
            print(
                f"  - {p['paper_id']} | sections={p['sections']} | chunks={p['chunks']} "
                f"| indexed={p['indexed']} | parser={p['parser_used']}"
            )
        print("Qdrant status:", summary["qdrant"])

        if args.verify_query and not args.parse_only:
            hits = similarity_search_evidence(args.verify_query, k=3)
            print(f"\nVerification search for '{args.verify_query}' returned {len(hits)} hits:")
            for h in hits:
                print(
                    f"  [{h.score}] {h.paper_id} | {h.section_name} (p.{h.page_number}) | {h.chunk_id}"
                )
    finally:
        close_qdrant_client()


if __name__ == "__main__":
    main()
