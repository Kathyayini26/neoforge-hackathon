"""Singleton Qdrant client supporting local persistent disk, server (Docker), and Qdrant Cloud."""

from __future__ import annotations

import atexit
import logging

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from app.config import get_settings

logger = logging.getLogger(__name__)

_client_instance: QdrantClient | None = None


def get_qdrant_client() -> QdrantClient:
    """Return a shared QdrantClient based on QDRANT_MODE.

    Uses a singleton so local embedded storage never hits concurrent lock errors.
    """
    global _client_instance
    if _client_instance is not None:
        return _client_instance

    settings = get_settings()
    mode = settings.qdrant_mode

    if mode == "local":
        storage_path = settings.qdrant_local_path
        storage_path.mkdir(parents=True, exist_ok=True)
        logger.info("Initializing Qdrant in LOCAL persistent mode at %s", storage_path)
        _client_instance = QdrantClient(path=str(storage_path))
    elif mode == "server":
        if not settings.qdrant_url:
            raise ValueError("QDRANT_URL must be set when QDRANT_MODE=server.")
        logger.info("Connecting to Qdrant SERVER at %s", settings.qdrant_url)
        _client_instance = QdrantClient(url=settings.qdrant_url)
    elif mode == "cloud":
        if not settings.qdrant_url or not settings.qdrant_api_key:
            raise ValueError("QDRANT_URL and QDRANT_API_KEY must be set when QDRANT_MODE=cloud.")
        logger.info("Connecting to Qdrant CLOUD at %s", settings.qdrant_url)
        _client_instance = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    else:
        raise ValueError(f"Unsupported QDRANT_MODE: {mode}")

    return _client_instance


def ensure_collection(vector_size: int) -> str:
    """Ensure the target collection exists with matching vector dimensionality."""
    settings = get_settings()
    client = get_qdrant_client()
    name = settings.qdrant_collection

    existing = {c.name for c in client.get_collections().collections}
    if name in existing:
        info = client.get_collection(name)
        current_size = info.config.params.vectors.size  # type: ignore[union-attr]
        if current_size != vector_size:
            raise RuntimeError(
                f"Qdrant collection '{name}' has vector size {current_size}, "
                f"but configured embedding model produces size {vector_size}. "
                f"Change QDRANT_COLLECTION or remove the old storage before re-indexing."
            )
        return name

    logger.info("Creating Qdrant collection '%s' (size=%d, distance=COSINE)", name, vector_size)
    client.create_collection(
        collection_name=name,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
    )

    # Server/cloud modes benefit from explicit payload indexes for metadata filtering
    if settings.qdrant_mode in {"server", "cloud"}:
        for field_name, schema_type in [
            ("metadata.paper_id", PayloadSchemaType.KEYWORD),
            ("metadata.section_name", PayloadSchemaType.KEYWORD),
            ("metadata.year", PayloadSchemaType.INTEGER),
        ]:
            try:
                client.create_payload_index(
                    collection_name=name,
                    field_name=field_name,
                    field_schema=schema_type,
                )
            except Exception as exc:
                logger.warning("Could not create payload index for %s: %s", field_name, exc)

    return name


def collection_stats() -> dict:
    """Return live Qdrant collection status and point count."""
    settings = get_settings()
    client = get_qdrant_client()
    name = settings.qdrant_collection
    existing = {c.name for c in client.get_collections().collections}
    if name not in existing:
        return {
            "exists": False,
            "collection": name,
            "mode": settings.qdrant_mode,
            "points_count": 0,
        }
    info = client.get_collection(name)
    return {
        "exists": True,
        "collection": name,
        "mode": settings.qdrant_mode,
        "points_count": info.points_count or 0,
        "vector_size": info.config.params.vectors.size,  # type: ignore[union-attr]
    }


def close_qdrant_client() -> None:
    global _client_instance
    if _client_instance is not None:
        try:
            _client_instance.close()
        except Exception:
            pass
        _client_instance = None


atexit.register(close_qdrant_client)
