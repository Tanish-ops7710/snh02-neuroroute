from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status

from app.api.v1.routing import get_routing_engine, get_trace_store
from app.schemas.analytics import (
    AnalyticsPoint,
    AnalyticsSummaryResponse,
    BenchmarkRequest,
    BenchmarkRunResponse,
)
from app.services.benchmark_service import BenchmarkService
from app.services.gemini_client import GeminiService
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore

router = APIRouter(tags=["analytics", "benchmark"])


@router.get(
    "/analytics",
    response_model=AnalyticsSummaryResponse,
    status_code=status.HTTP_200_OK,
)
async def get_analytics(
    days: Optional[int] = Query(default=None, ge=1, le=365),
    trace_store: TraceStore = Depends(get_trace_store),
) -> AnalyticsSummaryResponse:
    """Return real aggregated analytics from persisted SQLite execution traces."""
    traces = trace_store.list_traces_filtered(days=days, limit=200)
    total = len(traces)
    success_count = sum(1 for t in traces if t.status == "SUCCESS")
    error_count = sum(1 for t in traces if t.status == "ERROR")
    escalation_count = sum(1 for t in traces if t.escalated)

    latencies = [t.latency_ms for t in traces if t.latency_ms is not None]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

    confidences = [t.confidence_score for t in traces if t.confidence_score is not None]
    avg_confidence = (
        round(sum(confidences) / len(confidences), 2) if confidences else None
    )

    total_tokens = sum(t.total_tokens for t in traces if t.total_tokens is not None)
    total_estimated_cost = round(
        sum(t.estimated_cost_usd for t in traces if t.estimated_cost_usd is not None),
        8,
    )

    route_dist: Dict[str, int] = {}
    for t in traces:
        route = t.final_route or t.selected_route
        route_dist[route] = route_dist.get(route, 0) + 1

    # Chronological order for time-series charts
    series: List[AnalyticsPoint] = [
        AnalyticsPoint(
            trace_id=t.id,
            timestamp=t.timestamp,
            selected_route=t.final_route or t.selected_route,
            latency_ms=t.latency_ms,
            total_tokens=t.total_tokens,
            confidence_score=t.confidence_score,
            escalated=t.escalated,
            status=t.status,
        )
        for t in reversed(traces)
    ]

    return AnalyticsSummaryResponse(
        total_executions=total,
        success_count=success_count,
        error_count=error_count,
        avg_latency_ms=avg_latency,
        avg_confidence_score=avg_confidence,
        escalation_count=escalation_count,
        total_tokens=total_tokens,
        total_estimated_cost_usd=total_estimated_cost,
        route_distribution=route_dist,
        recent_traces=traces[:10],
        series=series,
    )


@router.post(
    "/benchmark/run",
    response_model=BenchmarkRunResponse,
    status_code=status.HTTP_200_OK,
)
async def run_benchmark(
    payload: BenchmarkRequest,
    engine: RoutingEngine = Depends(get_routing_engine),
) -> BenchmarkRunResponse:
    """Run NeuroRoute vs. fixed-model baseline on the same queries."""
    service = BenchmarkService(
        routing_engine=engine,
        gemini_service=GeminiService(),
    )
    return service.run_benchmark(
        queries=payload.queries,
        baseline_model=payload.baseline_model,
        runs_per_query=payload.runs_per_query,
        delay_seconds=payload.delay_seconds,
    )
