from datetime import datetime, timedelta, timezone
import sqlite3
from pathlib import Path
from typing import List, Optional

from app.schemas.routing import (
    ExecutionStatus,
    ExecutionTraceRecord,
    RouteType,
    VerificationStatus,
)


class TraceStore:
    """Lightweight SQLite store for NeuroRoute execution traces."""

    def __init__(self, db_path: str = "neuroroute.db") -> None:
        self._db_path = db_path
        self._memory_conn: Optional[sqlite3.Connection] = None
        if db_path == ":memory:":
            self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._memory_conn.row_factory = sqlite3.Row
        else:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS execution_traces (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    complexity_score INTEGER NOT NULL,
                    classification TEXT NOT NULL,
                    selected_route TEXT NOT NULL,
                    initial_route TEXT,
                    final_route TEXT,
                    escalated INTEGER NOT NULL DEFAULT 0,
                    escalation_reason TEXT,
                    confidence_score INTEGER,
                    verification_status TEXT,
                    model TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    total_tokens INTEGER,
                    timestamp TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_message TEXT
                )
                """
            )
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(execution_traces)").fetchall()
            }
            migrations = [
                ("initial_route", "TEXT"),
                ("final_route", "TEXT"),
                ("escalated", "INTEGER NOT NULL DEFAULT 0"),
                ("escalation_reason", "TEXT"),
                ("confidence_score", "INTEGER"),
                ("verification_status", "TEXT"),
            ]
            for col_name, col_type in migrations:
                if col_name not in existing_cols:
                    conn.execute(
                        f"ALTER TABLE execution_traces ADD COLUMN {col_name} {col_type}"
                    )
            conn.commit()

    def record_trace(
        self,
        *,
        query: str,
        complexity_score: int,
        classification: str,
        selected_route: RouteType,
        model: str,
        latency_ms: float,
        prompt_tokens: Optional[int],
        completion_tokens: Optional[int],
        total_tokens: Optional[int],
        timestamp: str,
        status: ExecutionStatus,
        error_message: Optional[str] = None,
        initial_route: Optional[RouteType] = None,
        final_route: Optional[RouteType] = None,
        escalated: bool = False,
        escalation_reason: Optional[str] = None,
        confidence_score: Optional[int] = None,
        verification_status: Optional[VerificationStatus] = None,
    ) -> int:
        """Persist a routing execution trace and return its row ID."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO execution_traces (
                    query, complexity_score, classification, selected_route,
                    initial_route, final_route, escalated, escalation_reason,
                    confidence_score, verification_status,
                    model, latency_ms, prompt_tokens, completion_tokens,
                    total_tokens, timestamp, status, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    query,
                    complexity_score,
                    classification,
                    selected_route,
                    initial_route or selected_route,
                    final_route or selected_route,
                    1 if escalated else 0,
                    escalation_reason,
                    confidence_score,
                    verification_status,
                    model,
                    latency_ms,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    timestamp,
                    status,
                    error_message,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def list_traces(self, limit: int = 50) -> List[ExecutionTraceRecord]:
        """Return recent execution traces ordered newest-first."""
        safe_limit = max(1, min(limit, 200))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, query, complexity_score, classification, selected_route,
                       initial_route, final_route, escalated, escalation_reason,
                       confidence_score, verification_status,
                       model, latency_ms, prompt_tokens, completion_tokens,
                       total_tokens, timestamp, status, error_message
                FROM execution_traces
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        records: List[ExecutionTraceRecord] = []
        for row in rows:
            data = dict(row)
            data["escalated"] = bool(data.get("escalated", 0))
            records.append(ExecutionTraceRecord(**data))
        return records

    def list_traces_filtered(
        self, days: Optional[int] = None, limit: int = 200
    ) -> List[ExecutionTraceRecord]:
        """Return execution traces optionally filtered by lookback days."""
        traces = self.list_traces(limit=limit)
        if days is None or days <= 0:
            return traces
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        filtered: List[ExecutionTraceRecord] = []
        for trace in traces:
            try:
                ts = datetime.fromisoformat(trace.timestamp)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                if ts >= cutoff:
                    filtered.append(trace)
            except ValueError:
                continue
        return filtered
