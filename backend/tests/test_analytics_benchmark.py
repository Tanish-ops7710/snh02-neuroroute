import asyncio
from datetime import datetime, timezone
import json
from unittest.mock import MagicMock

from app.api.v1.analytics import get_analytics
from app.schemas.complexity import ComplexityAnalysisResult
from app.schemas.routing import ConfidenceAssessment, RouteQueryResponse, TokenUsage
from app.services.benchmark_service import BenchmarkService
from app.services.gemini_client import GeminiAPIError, GeminiService, GeminiTextResult
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def test_analytics_aggregates_real_traces() -> None:
    store = TraceStore(db_path=":memory:")
    now = datetime.now(timezone.utc).isoformat()
    store.record_trace(
        query="q1",
        complexity_score=15,
        classification="EASY",
        selected_route="LIGHTWEIGHT",
        initial_route="LIGHTWEIGHT",
        final_route="LIGHTWEIGHT",
        escalated=False,
        confidence_score=80,
        verification_status="PASSED",
        model="gemini-3.5-flash-lite",
        latency_ms=100.0,
        prompt_tokens=10,
        completion_tokens=10,
        total_tokens=20,
        timestamp=now,
        status="SUCCESS",
    )
    store.record_trace(
        query="q2",
        complexity_score=85,
        classification="HARD",
        selected_route="ADVANCED_REASONING",
        initial_route="RETRIEVAL",
        final_route="ADVANCED_REASONING",
        escalated=True,
        confidence_score=90,
        verification_status="PASSED",
        model="gemini-3.8-flash",
        latency_ms=300.0,
        prompt_tokens=20,
        completion_tokens=30,
        total_tokens=50,
        timestamp=now,
        status="SUCCESS",
    )

    summary = asyncio.run(get_analytics(days=None, trace_store=store))
    assert summary.total_executions == 2
    assert summary.success_count == 2
    assert summary.escalation_count == 1
    assert summary.total_tokens == 70
    assert summary.avg_latency_ms == 200.0
    assert summary.avg_confidence_score == 85.0
    assert summary.route_distribution["LIGHTWEIGHT"] == 1
    assert summary.route_distribution["ADVANCED_REASONING"] == 1


def test_benchmark_service_compares_neuroroute_and_baseline() -> None:
    mock_engine = MagicMock(spec=RoutingEngine)
    mock_engine.route_and_execute.return_value = RouteQueryResponse(
        trace_id=1,
        query="What is 2+2?",
        answer="4",
        selected_route="LIGHTWEIGHT",
        initial_route="LIGHTWEIGHT",
        final_route="LIGHTWEIGHT",
        escalated=False,
        model="gemini-3.5-flash-lite",
        complexity=ComplexityAnalysisResult(
            complexity_score=5,
            classification="EASY",
            reasoning="Simple math",
            detected_factors=["arithmetic"],
            recommended_tier="LOW_COST_FAST",
        ),
        confidence=ConfidenceAssessment(
            confidence_score=90,
            confidence_level="HIGH",
            supporting_signals=["Direct answer"],
            verification_status="PASSED",
        ),
        latency_ms=120.0,
        token_usage=TokenUsage(prompt_tokens=5, completion_tokens=1, total_tokens=6),
        status="SUCCESS",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )

    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text="4",
        model="gemini-3.8-flash",
        prompt_tokens=5,
        completion_tokens=1,
        total_tokens=6,
    )
    mock_gemini.generate_structured.return_value = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Accurate",
        }
    )

    service = BenchmarkService(routing_engine=mock_engine, gemini_service=mock_gemini)
    report = service.run_benchmark(queries=["What is 2+2?"])

    assert report.summary.total_queries == 1
    assert report.summary.neuroroute_success_count == 1
    assert report.summary.baseline_success_count == 1
    assert report.summary.neuroroute_verifications_passed == 1
    assert report.summary.baseline_verifications_passed == 1


def test_benchmark_handles_baseline_failure_honestly() -> None:
    mock_engine = MagicMock(spec=RoutingEngine)
    mock_engine.route_and_execute.side_effect = GeminiAPIError("NR failed")

    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.generate_text.side_effect = GeminiAPIError("Baseline failed")

    service = BenchmarkService(routing_engine=mock_engine, gemini_service=mock_gemini)
    report = service.run_benchmark(queries=["Test failure"])

    assert report.summary.neuroroute_success_count == 0
    assert report.summary.baseline_success_count == 0
    assert report.results[0].neuroroute.status == "ERROR"
    assert report.results[0].baseline.status == "ERROR"


def test_benchmark_repeatable_runs_and_percentage_deltas() -> None:
    mock_engine = MagicMock(spec=RoutingEngine)
    mock_engine.route_and_execute.return_value = RouteQueryResponse(
        trace_id=1,
        query="What is 2+2?",
        answer="4",
        selected_route="LIGHTWEIGHT",
        initial_route="LIGHTWEIGHT",
        final_route="LIGHTWEIGHT",
        escalated=False,
        model="gemini-3.5-flash-lite",
        complexity=ComplexityAnalysisResult(
            complexity_score=5,
            classification="EASY",
            reasoning="Simple math",
            detected_factors=["arithmetic"],
            recommended_tier="LOW_COST_FAST",
        ),
        confidence=ConfidenceAssessment(
            confidence_score=90,
            confidence_level="HIGH",
            supporting_signals=["Direct answer"],
            verification_status="PASSED",
        ),
        latency_ms=100.0,
        token_usage=TokenUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        estimated_cost_usd=0.00001,
        status="SUCCESS",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )

    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text="4",
        model="gemini-3.8-flash",
        prompt_tokens=20,
        completion_tokens=20,
        total_tokens=40,
    )
    mock_gemini.generate_structured.return_value = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Accurate",
        }
    )

    service = BenchmarkService(routing_engine=mock_engine, gemini_service=mock_gemini)
    report = service.run_benchmark(
        queries=["What is 2+2?"], runs_per_query=2, delay_seconds=0.0
    )

    assert report.summary.total_queries == 2
    assert report.summary.neuroroute_total_tokens == 40
    assert report.summary.baseline_total_tokens == 80
    assert report.summary.token_diff_pct == -50.0
    assert report.summary.neuroroute_estimated_cost_usd > 0
    assert report.summary.baseline_estimated_cost_usd > 0
    assert report.summary.baseline_inference_cost_usd > 0


def test_benchmark_classifies_upstream_503_504_and_app_errors() -> None:
    mock_engine = MagicMock(spec=RoutingEngine)
    mock_engine.route_and_execute.side_effect = [
        GeminiAPIError("503 UNAVAILABLE"),
        RuntimeError("Unexpected local bug"),
    ]

    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.generate_text.side_effect = [
        GeminiAPIError("504 DEADLINE_EXCEEDED"),
        GeminiAPIError("400 Bad Request"),
    ]

    service = BenchmarkService(routing_engine=mock_engine, gemini_service=mock_gemini)
    report = service.run_benchmark(queries=["q1", "q2"], delay_seconds=0.01)

    assert report.summary.neuroroute_failures.upstream_503 == 1
    assert report.summary.neuroroute_failures.application_error == 1
    assert report.summary.baseline_failures.upstream_504 == 1
    assert report.summary.baseline_failures.other_upstream == 1
