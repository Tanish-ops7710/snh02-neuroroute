from datetime import datetime, timezone
import time
import uuid
from typing import List, Optional

from app.schemas.analytics import (
    BaselineRunOutcome,
    BenchmarkQueryResult,
    BenchmarkRunResponse,
    BenchmarkSummary,
    FailureBreakdown,
    NeuroRouteRunOutcome,
)
from app.services.answer_verifier import AnswerVerifierService
from app.services.budget_manager import estimate_cost_usd
from app.services.gemini_client import GeminiAPIError, GeminiService, GeminiTimeoutError
from app.services.routing_engine import RoutingEngine

DEFAULT_BENCHMARK_QUERIES: List[str] = [
    "What is the capital of France?",
    "How does NeuroRoute use retrieval-augmented generation (RAG) and lexical scoring?",
    "Design a multi-region active-active distributed database with conflict resolution and bounded staleness.",
]


class BenchmarkService:
    """Compares NeuroRoute dynamic routing against a fixed-model baseline."""

    def __init__(
        self,
        routing_engine: RoutingEngine,
        gemini_service: GeminiService,
        verifier: Optional[AnswerVerifierService] = None,
    ) -> None:
        self._engine = routing_engine
        self._gemini = gemini_service
        self._verifier = verifier or AnswerVerifierService(gemini_service)

    @staticmethod
    def _preview(text: str, max_len: int = 180) -> str:
        clean = " ".join(text.split())
        if len(clean) <= max_len:
            return clean
        return clean[: max_len - 3] + "..."

    @staticmethod
    def _record_failure(breakdown: FailureBreakdown, exc: Exception) -> None:
        msg = str(exc).lower()
        if isinstance(exc, GeminiTimeoutError) or "504" in msg or "deadline" in msg:
            breakdown.upstream_504 += 1
        elif "503" in msg or "unavailable" in msg:
            breakdown.upstream_503 += 1
        elif isinstance(exc, GeminiAPIError):
            breakdown.other_upstream += 1
        else:
            breakdown.application_error += 1

    def run_benchmark(
        self,
        queries: Optional[List[str]] = None,
        baseline_model: Optional[str] = None,
        runs_per_query: int = 1,
        delay_seconds: float = 1.0,
    ) -> BenchmarkRunResponse:
        base_queries = [
            q.strip() for q in (queries or DEFAULT_BENCHMARK_QUERIES) if q.strip()
        ]
        if not base_queries:
            base_queries = DEFAULT_BENCHMARK_QUERIES
        target_queries = [
            q for q in base_queries for _ in range(max(1, min(runs_per_query, 3)))
        ]

        fixed_model = baseline_model or self._gemini.model_name
        results: List[BenchmarkQueryResult] = []

        nr_latencies: List[float] = []
        bl_latencies: List[float] = []
        nr_tokens = 0
        bl_tokens = 0
        nr_cost = 0.0
        bl_cost = 0.0
        bl_inf_cost = 0.0
        nr_success = 0
        bl_success = 0
        nr_ver_passed = 0
        bl_ver_passed = 0
        nr_failures = FailureBreakdown()
        bl_failures = FailureBreakdown()

        for idx, query in enumerate(target_queries):
            if idx > 0 and delay_seconds > 0:
                time.sleep(delay_seconds)
            # 1. NeuroRoute dynamic routing
            try:
                nr_res = self._engine.route_and_execute(query)
                nr_latencies.append(nr_res.latency_ms)
                nr_success += 1
                if nr_res.token_usage and nr_res.token_usage.total_tokens is not None:
                    nr_tokens += nr_res.token_usage.total_tokens
                if nr_res.estimated_cost_usd is not None:
                    nr_cost += nr_res.estimated_cost_usd
                if nr_res.confidence.verification_status == "PASSED":
                    nr_ver_passed += 1
                nr_outcome = NeuroRouteRunOutcome(
                    selected_route=nr_res.final_route,
                    model=nr_res.model,
                    latency_ms=nr_res.latency_ms,
                    total_tokens=(
                        nr_res.token_usage.total_tokens if nr_res.token_usage else None
                    ),
                    status="SUCCESS",
                    confidence_score=nr_res.confidence.confidence_score,
                    verification_status=nr_res.confidence.verification_status,
                    escalated=nr_res.escalated,
                    answer_preview=self._preview(nr_res.answer),
                )
            except Exception as exc:
                self._record_failure(nr_failures, exc)
                nr_outcome = NeuroRouteRunOutcome(
                    selected_route="ERROR",
                    model=self._gemini.model_name,
                    latency_ms=0.0,
                    status="ERROR",
                    error_message=str(exc),
                )

            # 2. Fixed-model baseline
            bl_start = time.perf_counter()
            try:
                bl_text = self._gemini.generate_text(
                    prompt=query,
                    model_override=fixed_model,
                    temperature=0.2,
                )
                bl_latency = round((time.perf_counter() - bl_start) * 1000, 2)
                bl_latencies.append(bl_latency)
                bl_success += 1
                if bl_text.total_tokens is not None:
                    bl_tokens += bl_text.total_tokens
                step_bl_cost = estimate_cost_usd(
                    bl_text.model, bl_text.prompt_tokens, bl_text.completion_tokens
                )
                if step_bl_cost is not None:
                    bl_inf_cost += step_bl_cost
                    bl_cost += step_bl_cost

                ver = self._verifier.verify(query, bl_text.text)
                ver_usage = getattr(self._gemini, "_last_structured_usage", None)
                if isinstance(ver_usage, tuple) and len(ver_usage) == 4:
                    v_model, v_in, v_out, v_tot = ver_usage
                    if v_tot is not None:
                        bl_tokens += v_tot
                    v_cost = estimate_cost_usd(v_model, v_in, v_out)
                    if v_cost is not None:
                        bl_cost += v_cost
                if ver.status == "PASSED":
                    bl_ver_passed += 1

                bl_outcome = BaselineRunOutcome(
                    model=bl_text.model,
                    latency_ms=bl_latency,
                    total_tokens=bl_text.total_tokens,
                    status="SUCCESS",
                    verification_status=ver.status,
                    answer_preview=self._preview(bl_text.text),
                )
            except Exception as exc:
                self._record_failure(bl_failures, exc)
                bl_latency = round((time.perf_counter() - bl_start) * 1000, 2)
                bl_outcome = BaselineRunOutcome(
                    model=fixed_model,
                    latency_ms=bl_latency,
                    status="ERROR",
                    error_message=str(exc),
                )

            results.append(
                BenchmarkQueryResult(
                    query=query,
                    neuroroute=nr_outcome,
                    baseline=bl_outcome,
                )
            )

        nr_avg_lat = (
            round(sum(nr_latencies) / len(nr_latencies), 2) if nr_latencies else None
        )
        bl_avg_lat = (
            round(sum(bl_latencies) / len(bl_latencies), 2) if bl_latencies else None
        )
        latency_diff_pct = (
            round(((nr_avg_lat - bl_avg_lat) / bl_avg_lat) * 100, 1)
            if nr_avg_lat is not None and bl_avg_lat
            else None
        )
        token_diff_pct = (
            round(((nr_tokens - bl_tokens) / bl_tokens) * 100, 1)
            if bl_tokens > 0
            else None
        )
        cost_diff_pct = (
            round(((nr_cost - bl_cost) / bl_cost) * 100, 1) if bl_cost > 0 else None
        )

        summary = BenchmarkSummary(
            total_queries=len(target_queries),
            neuroroute_success_count=nr_success,
            baseline_success_count=bl_success,
            neuroroute_failures=nr_failures,
            baseline_failures=bl_failures,
            neuroroute_avg_latency_ms=nr_avg_lat,
            baseline_avg_latency_ms=bl_avg_lat,
            neuroroute_total_tokens=nr_tokens,
            baseline_total_tokens=bl_tokens,
            neuroroute_verifications_passed=nr_ver_passed,
            baseline_verifications_passed=bl_ver_passed,
            neuroroute_estimated_cost_usd=round(nr_cost, 8),
            baseline_estimated_cost_usd=round(bl_cost, 8),
            baseline_inference_cost_usd=round(bl_inf_cost, 8),
            latency_diff_pct=latency_diff_pct,
            token_diff_pct=token_diff_pct,
            cost_diff_pct=cost_diff_pct,
        )

        return BenchmarkRunResponse(
            run_id=str(uuid.uuid4())[:8],
            timestamp=datetime.now(timezone.utc).isoformat(),
            baseline_model=fixed_model,
            methodology=(
                f"Runs each query through NeuroRoute's dynamic routing pipeline "
                f"(complexity classification, route execution, confidence assessment, "
                f"and optional escalation) and compares it against a direct single-model "
                f"baseline using {fixed_model}."
            ),
            quality_evaluation=(
                "Answer quality is evaluated using NeuroRoute's independent "
                "AnswerVerifierService (accuracy & completeness check) on both "
                "NeuroRoute and baseline outputs."
            ),
            summary=summary,
            results=results,
        )
