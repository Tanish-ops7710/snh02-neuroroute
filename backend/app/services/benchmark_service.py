from datetime import datetime, timezone
import time
import uuid
from typing import List, Optional

from app.schemas.analytics import (
    BaselineRunOutcome,
    BenchmarkQueryResult,
    BenchmarkRunResponse,
    BenchmarkSummary,
    NeuroRouteRunOutcome,
)
from app.services.answer_verifier import AnswerVerifierService
from app.services.gemini_client import GeminiService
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

    def run_benchmark(
        self,
        queries: Optional[List[str]] = None,
        baseline_model: Optional[str] = None,
    ) -> BenchmarkRunResponse:
        target_queries = [
            q.strip() for q in (queries or DEFAULT_BENCHMARK_QUERIES) if q.strip()
        ]
        if not target_queries:
            target_queries = DEFAULT_BENCHMARK_QUERIES

        fixed_model = baseline_model or self._gemini.model_name
        results: List[BenchmarkQueryResult] = []

        nr_latencies: List[float] = []
        bl_latencies: List[float] = []
        nr_tokens = 0
        bl_tokens = 0
        nr_success = 0
        bl_success = 0
        nr_ver_passed = 0
        bl_ver_passed = 0

        for query in target_queries:
            # 1. NeuroRoute dynamic routing
            try:
                nr_res = self._engine.route_and_execute(query)
                nr_latencies.append(nr_res.latency_ms)
                nr_success += 1
                if nr_res.token_usage and nr_res.token_usage.total_tokens is not None:
                    nr_tokens += nr_res.token_usage.total_tokens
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

                ver = self._verifier.verify(query, bl_text.text)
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

        summary = BenchmarkSummary(
            total_queries=len(target_queries),
            neuroroute_success_count=nr_success,
            baseline_success_count=bl_success,
            neuroroute_avg_latency_ms=(
                round(sum(nr_latencies) / len(nr_latencies), 2)
                if nr_latencies
                else None
            ),
            baseline_avg_latency_ms=(
                round(sum(bl_latencies) / len(bl_latencies), 2)
                if bl_latencies
                else None
            ),
            neuroroute_total_tokens=nr_tokens,
            baseline_total_tokens=bl_tokens,
            neuroroute_verifications_passed=nr_ver_passed,
            baseline_verifications_passed=bl_ver_passed,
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
