"""Environment-driven configuration for ResearchPilot AI."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Gemini API
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    gemini_embedding_model: str = Field(
        default="models/gemini-embedding-001", alias="GEMINI_EMBEDDING_MODEL"
    )

    # Qdrant Vector Database
    qdrant_mode: Literal["local", "server", "cloud"] = Field(
        default="local", alias="QDRANT_MODE"
    )
    qdrant_path: str = Field(default="./qdrant_storage", alias="QDRANT_PATH")
    qdrant_url: str = Field(default="", alias="QDRANT_URL")
    qdrant_api_key: str = Field(default="", alias="QDRANT_API_KEY")
    qdrant_collection: str = Field(
        default="research_papers", alias="QDRANT_COLLECTION"
    )

    # Agent guardrails (enforced deterministically in LangGraph code)
    max_tool_calls: int = Field(default=5, ge=1, le=5, alias="MAX_TOOL_CALLS")
    max_query_rewrites: int = Field(
        default=1, ge=0, le=1, alias="MAX_QUERY_REWRITES"
    )
    retrieval_top_k: int = Field(default=5, ge=1, le=20, alias="RETRIEVAL_TOP_K")
    section_max_chars: int = Field(
        default=12000, ge=1000, le=50000, alias="SECTION_MAX_CHARS"
    )

    # arXiv API
    arxiv_user_agent: str = Field(
        default="ResearchPilotAI/1.0 (https://github.com/Kathyayini26/neoforge-hackathon)",
        alias="ARXIV_USER_AGENT",
    )
    arxiv_request_delay_seconds: float = Field(
        default=3.0, ge=0.5, alias="ARXIV_REQUEST_DELAY_SECONDS"
    )
    arxiv_timeout_seconds: float = Field(
        default=15.0, ge=3.0, alias="ARXIV_TIMEOUT_SECONDS"
    )

    # Paths
    data_dir: str = Field(default="./data", alias="DATA_DIR")
    trace_db_path: str = Field(default="./data/traces.db", alias="TRACE_DB_PATH")

    # API Server
    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )

    def resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def data_path(self) -> Path:
        return self.resolve_path(self.data_dir)

    @property
    def papers_dir(self) -> Path:
        return self.data_path / "papers"

    @property
    def parsed_sections_dir(self) -> Path:
        return self.data_path / "parsed_sections"

    @property
    def manifest_path(self) -> Path:
        return self.data_path / "paper_manifest.json"

    @property
    def qdrant_local_path(self) -> Path:
        return self.resolve_path(self.qdrant_path)

    @property
    def trace_db_resolved_path(self) -> Path:
        return self.resolve_path(self.trace_db_path)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def has_gemini_key(self) -> bool:
        key = self.google_api_key.strip()
        return bool(key) and key != "your_google_gemini_api_key_here"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
