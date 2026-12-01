from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.routing import ExecutionStatus, ExecutionTraceRecord, VerificationStatus


class AnalyticsPoint(BaseModel):
    """Single time-series point from an execution trace."""

    trace_id: int
    timestamp: str
    selected_route: str
    latency_ms: float
    total_tokens: Optional[int] = None
    confidence_score: Optional[int] = None
    escalated: bool
    status: ExecutionStatus


class AnalyticsSummaryResponse(BaseModel):
    """Aggregated real telemetry from SQLite execution traces."""

    total_executions: int
    success_count: int
    error_count: int
    avg_latency_ms: Optional[float] = None
    avg_confidence_score: Optional[float] = None
    escalation_count: int
    total_tokens: int
    total_estimated_cost_usd: float = 0.0
    route_distribution: Dict[str, int]
    recent_traces: List[ExecutionTraceRecord]
    series: List[AnalyticsPoint]


class BenchmarkRequest(BaseModel):
    """Request payload for POST /api/v1/benchmark/run."""

    queries: Optional[List[str]] = Field(
        default=None,
        description="Optional custom list of queries. Defaults to the curated 3-query suite.",
    )
    baseline_model: Optional[str] = Field(
        default=None,
        description="Optional fixed baseline model override.",
    )


class NeuroRouteRunOutcome(BaseModel):
    selected_route: str
    model: str
    latency_ms: float
    total_tokens: Optional[int] = None
    status: ExecutionStatus
    confidence_score: Optional[int] = None
    verification_status: Optional[VerificationStatus] = None
    escalated: bool = False
    answer_preview: str = ""
    error_message: Optional[str] = None


class BaselineRunOutcome(BaseModel):
    model: str
    latency_ms: float
    total_tokens: Optional[int] = None
    status: ExecutionStatus
    verification_status: Optional[VerificationStatus] = None
    answer_preview: str = ""
    error_message: Optional[str] = None


class BenchmarkQueryResult(BaseModel):
    query: str
    neuroroute: NeuroRouteRunOutcome
    baseline: BaselineRunOutcome


class BenchmarkSummary(BaseModel):
    total_queries: int
    neuroroute_success_count: int
    baseline_success_count: int
    neuroroute_avg_latency_ms: Optional[float] = None
    baseline_avg_latency_ms: Optional[float] = None
    neuroroute_total_tokens: int
    baseline_total_tokens: int
    neuroroute_verifications_passed: int
    baseline_verifications_passed: int
    neuroroute_estimated_cost_usd: float = 0.0
    baseline_estimated_cost_usd: float = 0.0


class BenchmarkRunResponse(BaseModel):
    run_id: str
    timestamp: str
    baseline_model: str
    methodology: str
    quality_evaluation: str
    summary: BenchmarkSummary
    results: List[BenchmarkQueryResult]
