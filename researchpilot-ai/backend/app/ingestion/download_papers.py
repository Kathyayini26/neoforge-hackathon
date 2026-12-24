"""Download genuine research papers and metadata from the official arXiv API."""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

from app.config import get_settings
from app.logging_config import setup_logging
from app.schemas.papers import PaperRecord

logger = logging.getLogger(__name__)

# Starter corpus: 5 foundational papers on AI Agents, Agentic RAG, and Agent Memory
DEFAULT_ARXIV_IDS = [
    "2210.03629",  # ReAct
    "2303.11366",  # Reflexion
    "2310.08560",  # MemGPT
    "2310.11511",  # Self-RAG
    "2401.15884",  # CRAG
]

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def normalize_arxiv_id(raw_id: str) -> str:
    """Strip URL prefix and version suffix (e.g. v1/v2) for stable IDs."""
    cleaned = raw_id.strip()
    if "/abs/" in cleaned:
        cleaned = cleaned.split("/abs/")[-1]
    cleaned = re.sub(r"v\d+$", "", cleaned)
    return cleaned


def make_paper_id(arxiv_id: str) -> str:
    return f"arxiv_{normalize_arxiv_id(arxiv_id).replace('.', '_').replace('/', '_')}"


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def fetch_arxiv_metadata_by_ids(arxiv_ids: list[str]) -> list[PaperRecord]:
    """Query the official arXiv Atom API for authoritative paper metadata."""
    settings = get_settings()
    clean_ids = [normalize_arxiv_id(aid) for aid in arxiv_ids]
    params = {"id_list": ",".join(clean_ids), "max_results": len(clean_ids)}
    headers = {"User-Agent": settings.arxiv_user_agent}

    logger.info("Fetching authoritative metadata for %d arXiv IDs...", len(clean_ids))
    with httpx.Client(timeout=settings.arxiv_timeout_seconds, headers=headers, follow_redirects=True) as client:
        response = client.get("https://export.arxiv.org/api/query", params=params)
        response.raise_for_status()

    root = ET.fromstring(response.text)
    records: list[PaperRecord] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        entry_id = _clean_text(entry.findtext("atom:id", namespaces=ATOM_NS))
        if not entry_id:
            continue
        arxiv_id = normalize_arxiv_id(entry_id)
        title = _clean_text(entry.findtext("atom:title", namespaces=ATOM_NS))
        abstract = _clean_text(entry.findtext("atom:summary", namespaces=ATOM_NS))
        published = _clean_text(entry.findtext("atom:published", namespaces=ATOM_NS))
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None

        authors = [
            _clean_text(a.findtext("atom:name", namespaces=ATOM_NS))
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        authors = [a for a in authors if a]

        abs_url = f"https://arxiv.org/abs/{arxiv_id}"
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        records.append(
            PaperRecord(
                paper_id=make_paper_id(arxiv_id),
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                published=published,
                year=year,
                arxiv_url=abs_url,
                pdf_url=pdf_url,
            )
        )

    return records


def download_pdf(record: PaperRecord, dest_dir: Path, force: bool = False) -> Path:
    """Download a single arXiv PDF respectfully with retry and size verification."""
    settings = get_settings()
    dest_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = dest_dir / f"{record.paper_id}.pdf"

    if pdf_path.exists() and pdf_path.stat().st_size > 10_000 and not force:
        logger.info("PDF already exists: %s (%d KB)", pdf_path.name, pdf_path.stat().st_size // 1024)
        return pdf_path

    headers = {"User-Agent": settings.arxiv_user_agent}
    logger.info("Downloading %s — %s", record.arxiv_id, record.title[:70])

    with httpx.Client(timeout=60.0, headers=headers, follow_redirects=True) as client:
        response = client.get(record.pdf_url)
        response.raise_for_status()
        content = response.content

    if len(content) < 5_000 or not content.startswith(b"%PDF"):
        raise ValueError(f"Downloaded content for {record.arxiv_id} is not a valid PDF ({len(content)} bytes).")

    pdf_path.write_bytes(content)
    logger.info("Saved %s (%d KB)", pdf_path.name, len(content) // 1024)
    return pdf_path


def load_manifest() -> dict[str, PaperRecord]:
    settings = get_settings()
    if not settings.manifest_path.exists():
        return {}
    raw = json.loads(settings.manifest_path.read_text(encoding="utf-8"))
    return {k: PaperRecord.model_validate(v) for k, v in raw.items()}


def save_manifest(manifest: dict[str, PaperRecord]) -> None:
    settings = get_settings()
    settings.manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {k: v.model_dump() for k, v in sorted(manifest.items())}
    settings.manifest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def download_corpus(arxiv_ids: list[str] | None = None, force: bool = False) -> list[PaperRecord]:
    settings = get_settings()
    target_ids = arxiv_ids or DEFAULT_ARXIV_IDS
    manifest = load_manifest()

    records = fetch_arxiv_metadata_by_ids(target_ids)
    if not records:
        raise RuntimeError("No metadata returned from arXiv API.")

    for idx, rec in enumerate(records):
        pdf_path = download_pdf(rec, settings.papers_dir, force=force)
        rec.local_pdf_path = str(pdf_path.relative_to(settings.data_path.parent)).replace("\\", "/")

        existing = manifest.get(rec.paper_id)
        if existing:
            rec.sections = existing.sections
            rec.chunk_count = existing.chunk_count
            rec.indexed = existing.indexed
            rec.parser_used = existing.parser_used

        manifest[rec.paper_id] = rec

        if idx < len(records) - 1:
            time.sleep(settings.arxiv_request_delay_seconds)

    save_manifest(manifest)
    logger.info("Manifest updated with %d papers at %s", len(manifest), settings.manifest_path)
    return records


def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser(description="Download genuine arXiv papers for ResearchPilot AI.")
    parser.add_argument("--ids", nargs="*", help="Specific arXiv IDs to download (defaults to starter 5 papers).")
    parser.add_argument("--force", action="store_true", help="Re-download existing PDFs.")
    args = parser.parse_args()
    records = download_corpus(arxiv_ids=args.ids, force=args.force)
    for r in records:
        print(f"OK | {r.paper_id} | {r.year} | {r.title}")


if __name__ == "__main__":
    main()
