from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app.services.trace_store import TraceStore


def test_sqlite_trace_store_roundtrip() -> None:
    store = TraceStore(db_path=":memory:", database_url="")
    assert store._is_postgres is False

    row_id = store.record_trace(
        query="SQLite test",
        complexity_score=10,
        classification="EASY",
        selected_route="LIGHTWEIGHT",
        model="gemini-3.5-flash-lite",
        latency_ms=42.0,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
        timestamp=datetime.now(timezone.utc).isoformat(),
        status="SUCCESS",
        estimated_cost_usd=0.000002,
        termination_reason="CONFIDENCE_REACHED",
        modality="text",
    )
    assert row_id == 1
    traces = store.list_traces()
    assert len(traces) == 1
    assert traces[0].query == "SQLite test"
    assert traces[0].termination_reason == "CONFIDENCE_REACHED"


def test_postgres_trace_store_uses_psycopg_and_returning_id() -> None:
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.__exit__.return_value = False
    mock_conn.execute.return_value.fetchone.return_value = {"id": 99}
    mock_conn.execute.return_value.fetchall.return_value = [
        {
            "id": 99,
            "query": "Postgres test",
            "complexity_score": 50,
            "classification": "MEDIUM",
            "selected_route": "RETRIEVAL",
            "initial_route": "RETRIEVAL",
            "final_route": "RETRIEVAL",
            "escalated": 0,
            "escalation_reason": None,
            "confidence_score": 85,
            "verification_status": "PASSED",
            "model": "gemini-3.5-flash-lite",
            "latency_ms": 120.5,
            "prompt_tokens": 20,
            "completion_tokens": 30,
            "total_tokens": 50,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "SUCCESS",
            "error_message": None,
            "estimated_cost_usd": 0.00001,
            "termination_reason": "CONFIDENCE_REACHED",
            "budget_summary_json": None,
            "execution_graph_json": None,
            "tool_executions_json": None,
            "modality": "text",
            "media_filename": None,
        }
    ]

    with patch("app.services.trace_store.psycopg.connect", return_value=mock_conn) as mock_connect:
        store = TraceStore(database_url="postgresql://user:pass@localhost:5432/neuroroute")
        assert store._is_postgres is True
        row_id = store.record_trace(
            query="Postgres test",
            complexity_score=50,
            classification="MEDIUM",
            selected_route="RETRIEVAL",
            model="gemini-3.5-flash-lite",
            latency_ms=120.5,
            prompt_tokens=20,
            completion_tokens=30,
            total_tokens=50,
            timestamp=datetime.now(timezone.utc).isoformat(),
            status="SUCCESS",
            estimated_cost_usd=0.00001,
            termination_reason="CONFIDENCE_REACHED",
        )
        assert row_id == 99
        traces = store.list_traces()
        assert len(traces) == 1
        assert traces[0].id == 99
        assert traces[0].query == "Postgres test"
        assert mock_connect.call_count >= 1
