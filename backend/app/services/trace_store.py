from datetime import datetime, timedelta, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any, List, Optional

import psycopg
from psycopg.rows import dict_row

from app.schemas.graph import ExecutionGraph
from app.schemas.routing import (
    BudgetSummarySchema,
    ExecutionStatus,
    ExecutionTraceRecord,
    RouteType,
    VerificationStatus,
)
from app.services.budget_manager import TerminationReason
from app.services.tool_registry import ToolExecutionRecord


class TraceStore:
    """Lightweight SQLite/PostgreSQL store for NeuroRoute execution traces."""

    def __init__(
        self, db_path: str = "neuroroute.db", database_url: str = ""
    ) -> None:
        self._db_path = db_path
        self._database_url = database_url.strip()
        self._is_postgres = self._database_url.startswith(
            ("postgresql://", "postgres://")
        )
        self._memory_conn: Optional[sqlite3.Connection] = None

        if not self._is_postgres:
            if db_path == ":memory:":
                self._memory_conn = sqlite3.connect(
                    ":memory:", check_same_thread=False
                )
                self._memory_conn.row_factory = sqlite3.Row
            else:
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self._init_db()

    def _connect(self) -> Any:
        if self._is_postgres:
            return psycopg.connect(self._database_url, row_factory=dict_row)
        if self._memory_conn is not None:
            return self._memory_conn
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        if self._is_postgres:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS execution_traces (
                        id SERIAL PRIMARY KEY,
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
                        latency_ms DOUBLE PRECISION NOT NULL,
                        prompt_tokens INTEGER,
                        completion_tokens INTEGER,
                        total_tokens INTEGER,
                        timestamp TEXT NOT NULL,
                        status TEXT NOT NULL,
                        error_message TEXT,
                        estimated_cost_usd DOUBLE PRECISION,
                        termination_reason TEXT,
                        budget_summary_json TEXT,
                        execution_graph_json TEXT,
                        tool_executions_json TEXT,
                        modality TEXT DEFAULT 'text',
                        media_filename TEXT
                    )
                    """
                )
                conn.commit()
            return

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
                    error_message TEXT,
                    estimated_cost_usd REAL,
                    termination_reason TEXT,
                    budget_summary_json TEXT,
                    execution_graph_json TEXT,
                    tool_executions_json TEXT,
                    modality TEXT DEFAULT 'text',
                    media_filename TEXT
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
                ("estimated_cost_usd", "REAL"),
                ("termination_reason", "TEXT"),
                ("budget_summary_json", "TEXT"),
                ("execution_graph_json", "TEXT"),
                ("tool_executions_json", "TEXT"),
                ("modality", "TEXT DEFAULT 'text'"),
                ("media_filename", "TEXT"),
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
        estimated_cost_usd: Optional[float] = None,
        termination_reason: Optional[TerminationReason] = None,
        budget_summary: Optional[BudgetSummarySchema] = None,
        execution_graph: Optional[ExecutionGraph] = None,
        tool_executions: Optional[List[ToolExecutionRecord]] = None,
        modality: str = "text",
        media_filename: Optional[str] = None,
    ) -> int:
        """Persist a routing execution trace and return its row ID."""
        graph_json = execution_graph.model_dump_json() if execution_graph else None
        budget_json = budget_summary.model_dump_json() if budget_summary else None
        tools_json = (
            json.dumps([t.model_dump() for t in tool_executions])
            if tool_executions
            else None
        )
        params = (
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
            estimated_cost_usd,
            termination_reason,
            budget_json,
            graph_json,
            tools_json,
            modality,
            media_filename,
        )

        if self._is_postgres:
            with self._connect() as conn:
                row = conn.execute(
                    """
                    INSERT INTO execution_traces (
                        query, complexity_score, classification, selected_route,
                        initial_route, final_route, escalated, escalation_reason,
                        confidence_score, verification_status,
                        model, latency_ms, prompt_tokens, completion_tokens,
                        total_tokens, timestamp, status, error_message,
                        estimated_cost_usd, termination_reason, budget_summary_json,
                        execution_graph_json, tool_executions_json, modality, media_filename
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s
                    ) RETURNING id
                    """,
                    params,
                ).fetchone()
                conn.commit()
                return int(row["id"])

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO execution_traces (
                    query, complexity_score, classification, selected_route,
                    initial_route, final_route, escalated, escalation_reason,
                    confidence_score, verification_status,
                    model, latency_ms, prompt_tokens, completion_tokens,
                    total_tokens, timestamp, status, error_message,
                    estimated_cost_usd, termination_reason, budget_summary_json,
                    execution_graph_json, tool_executions_json, modality, media_filename
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                params,
            )
            conn.commit()
            return int(cursor.lastrowid)

    def list_traces(self, limit: int = 50) -> List[ExecutionTraceRecord]:
        """Return recent execution traces ordered newest-first."""
        safe_limit = max(1, min(limit, 200))
        placeholder = "%s" if self._is_postgres else "?"
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, query, complexity_score, classification, selected_route,
                       initial_route, final_route, escalated, escalation_reason,
                       confidence_score, verification_status,
                       model, latency_ms, prompt_tokens, completion_tokens,
                       total_tokens, timestamp, status, error_message,
                       estimated_cost_usd, termination_reason, budget_summary_json,
                       execution_graph_json, tool_executions_json, modality, media_filename
                FROM execution_traces
                ORDER BY id DESC
                LIMIT {placeholder}
                """,
                (safe_limit,),
            ).fetchall()

        records: List[ExecutionTraceRecord] = []
        for row in rows:
            data = dict(row)
            data["escalated"] = bool(data.get("escalated", 0))
            raw_budget = data.pop("budget_summary_json", None)
            if raw_budget:
                try:
                    data["budget_summary"] = BudgetSummarySchema.model_validate(
                        json.loads(raw_budget)
                    )
                except Exception:
                    data["budget_summary"] = None
            raw_graph = data.pop("execution_graph_json", None)
            if raw_graph:
                try:
                    data["execution_graph"] = ExecutionGraph.model_validate(
                        json.loads(raw_graph)
                    )
                except Exception:
                    data["execution_graph"] = None
            raw_tools = data.pop("tool_executions_json", None)
            if raw_tools:
                try:
                    data["tool_executions"] = [
                        ToolExecutionRecord.model_validate(item)
                        for item in json.loads(raw_tools)
                    ]
                except Exception:
                    data["tool_executions"] = []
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
