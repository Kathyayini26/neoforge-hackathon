"""SQLite-backed execution trace persistence for auditing and UI replay."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from app.config import get_settings
from app.schemas.trace import ExecutionTrace


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    settings = get_settings()
    db_path = settings.trace_db_resolved_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS traces (
            trace_id TEXT PRIMARY KEY,
            mode TEXT NOT NULL,
            question TEXT NOT NULL,
            intent TEXT,
            tool_calls_used INTEGER NOT NULL,
            rewrite_count INTEGER NOT NULL,
            duration_ms REAL NOT NULL,
            total_tokens INTEGER NOT NULL,
            estimated_cost_usd REAL NOT NULL,
            created_at TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )
        """
    )
    return conn


def save_trace(trace: ExecutionTrace) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO traces (
                trace_id, mode, question, intent, tool_calls_used, rewrite_count,
                duration_ms, total_tokens, estimated_cost_usd, created_at, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trace.trace_id,
                trace.mode,
                trace.question,
                trace.intent,
                trace.tool_calls_used,
                trace.rewrite_count,
                trace.duration_ms,
                trace.tokens.total_tokens,
                trace.estimated_cost_usd,
                trace.created_at,
                trace.model_dump_json(),
            ),
        )


def list_traces(limit: int = 30) -> list[ExecutionTrace]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT payload_json FROM traces ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [ExecutionTrace.model_validate(json.loads(r["payload_json"])) for r in rows]


def get_trace(trace_id: str) -> ExecutionTrace | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT payload_json FROM traces WHERE trace_id = ?",
            (trace_id,),
        ).fetchone()
    if not row:
        return None
    return ExecutionTrace.model_validate(json.loads(row["payload_json"]))
