from datetime import datetime, timezone
import time
from typing import List, Optional

from app.core.config import get_settings
from app.schemas.complexity import ComplexityAnalysisResult
from app.schemas.routing import (
    BudgetConfigSchema,
    BudgetSummarySchema,
    ConfidenceAssessment,
    RetrievedDocument,
    RouteQueryResponse,
    RouteType,
    TokenUsage,
)
from app.services.answer_verifier import AnswerVerifierService
from app.services.budget_manager import (
    BudgetLimits,
    BudgetTracker,
    TerminationReason,
)
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.execution_graph import DynamicExecutionPlanner, GraphExecutor
from app.services.gemini_client import GeminiService, GeminiTextResult
from app.services.knowledge_base import LocalKnowledgeBase
from app.services.tool_registry import ToolExecutionRecord, ToolRegistry
from app.services.trace_store import TraceStore

LIGHTWEIGHT_SYSTEM_INSTRUCTION = (
    "You are NeuroRoute's Lightweight Route. Provide a concise, accurate, "
    "direct answer without unnecessary elaboration."
)

RETRIEVAL_SYSTEM_INSTRUCTION = (
    "You are NeuroRoute's Retrieval Route. Answer the user's query using the "
    "provided local knowledge base context when relevant. If the context does not "
    "cover the query, state that clearly and answer from general knowledge."
)

ADVANCED_REASONING_SYSTEM_INSTRUCTION = (
    "You are NeuroRoute's Advanced Reasoning Route. Provide a thorough, "
    "well-structured response: (1) Problem Breakdown, (2) Key Trade-offs & "
    "Analysis, and (3) Final Recommendation."
)

ESCALATION_ORDER: dict[RouteType, Optional[RouteType]] = {
    "LIGHTWEIGHT": "RETRIEVAL",
    "RETRIEVAL": "ADVANCED_REASONING",
    "ADVANCED_REASONING": None,
}


class RoutingEngine:
    """Orchestrates dynamic execution graph planning, budget enforcement, and escalation."""

    def __init__(
        self,
        gemini_service: GeminiService,
        estimator: ComplexityEstimatorService,
        knowledge_base: LocalKnowledgeBase,
        trace_store: TraceStore,
        confidence_assessor: Optional[ConfidenceAssessorService] = None,
        escalation_threshold: int = 65,
        default_limits: Optional[BudgetLimits] = None,
        pricing_version: Optional[str] = None,
        tool_registry: Optional[ToolRegistry] = None,
    ) -> None:
        self._gemini = gemini_service
        self._estimator = estimator
        self._kb = knowledge_base
        self._traces = trace_store
        self._assessor = confidence_assessor or ConfidenceAssessorService(
            AnswerVerifierService(gemini_service)
        )
        self._escalation_threshold = escalation_threshold
        self._tools = tool_registry or ToolRegistry()
        settings = get_settings()
        self._default_limits = default_limits or BudgetLimits(
            max_input_tokens=settings.DEFAULT_MAX_INPUT_TOKENS,
            max_output_tokens=settings.DEFAULT_MAX_OUTPUT_TOKENS,
            max_total_tokens=settings.DEFAULT_MAX_TOTAL_TOKENS,
            max_execution_time_ms=settings.DEFAULT_MAX_EXECUTION_TIME_MS,
            max_estimated_cost_usd=settings.DEFAULT_MAX_ESTIMATED_COST_USD,
        )
        self._pricing_version = pricing_version or settings.PRICING_VERSION

    @staticmethod
    def select_route(classification: str) -> RouteType:
        if classification == "EASY":
            return "LIGHTWEIGHT"
        if classification == "MEDIUM":
            return "RETRIEVAL"
        return "ADVANCED_REASONING"

    def _resolve_limits(self, override: Optional[BudgetConfigSchema]) -> BudgetLimits:
        if override is None:
            return self._default_limits
        return BudgetLimits(
            max_input_tokens=override.max_input_tokens
            if override.max_input_tokens is not None
            else self._default_limits.max_input_tokens,
            max_output_tokens=override.max_output_tokens
            if override.max_output_tokens is not None
            else self._default_limits.max_output_tokens,
            max_total_tokens=override.max_total_tokens
            if override.max_total_tokens is not None
            else self._default_limits.max_total_tokens,
            max_execution_time_ms=override.max_execution_time_ms
            if override.max_execution_time_ms is not None
            else self._default_limits.max_execution_time_ms,
            max_estimated_cost_usd=override.max_estimated_cost_usd
            if override.max_estimated_cost_usd is not None
            else self._default_limits.max_estimated_cost_usd,
        )

    def _execute_route(
        self,
        route: RouteType,
        query: str,
        pre_retrieved_docs: Optional[List[RetrievedDocument]] = None,
    ) -> tuple[GeminiTextResult, List[RetrievedDocument]]:
        if route == "LIGHTWEIGHT":
            result = self._gemini.generate_text(
                prompt=query,
                system_instruction=LIGHTWEIGHT_SYSTEM_INSTRUCTION,
                model_override=self._gemini.fast_model_name,
                temperature=0.1,
            )
            return result, []

        if route == "RETRIEVAL":
            docs = (
                pre_retrieved_docs
                if pre_retrieved_docs is not None
                else self._kb.search(query, top_k=3)
            )
            if docs:
                context_block = "\n\n".join(
                    f"[{doc.id}] {doc.title} (score={doc.score}):\n{doc.snippet}"
                    for doc in docs
                )
                prompt = (
                    f"Retrieved Knowledge Base Context:\n{context_block}\n\n"
                    f"User Query:\n{query}"
                )
            else:
                prompt = (
                    "No matching documents were found in the local knowledge base.\n\n"
                    f"User Query:\n{query}"
                )
            result = self._gemini.generate_text(
                prompt=prompt,
                system_instruction=RETRIEVAL_SYSTEM_INSTRUCTION,
                model_override=self._gemini.model_name,
                temperature=0.2,
            )
            return result, docs

        result = self._gemini.generate_text(
            prompt=query,
            system_instruction=ADVANCED_REASONING_SYSTEM_INSTRUCTION,
            model_override=self._gemini.model_name,
            temperature=0.3,
        )
        return result, []

    @staticmethod
    def _build_budget_summary(
        tracker: BudgetTracker, reason: TerminationReason
    ) -> BudgetSummarySchema:
        est_cost = None if tracker._has_unknown_cost else tracker.estimated_cost_usd
        return BudgetSummarySchema(
            max_input_tokens=tracker.limits.max_input_tokens,
            max_output_tokens=tracker.limits.max_output_tokens,
            max_total_tokens=tracker.limits.max_total_tokens,
            max_execution_time_ms=tracker.limits.max_execution_time_ms,
            max_estimated_cost_usd=tracker.limits.max_estimated_cost_usd,
            used_input_tokens=tracker.input_tokens,
            used_output_tokens=tracker.output_tokens,
            used_total_tokens=tracker.total_tokens,
            remaining_total_tokens=max(
                0, tracker.limits.max_total_tokens - tracker.total_tokens
            ),
            elapsed_ms=tracker.elapsed_ms(),
            estimated_cost_usd=est_cost,
            pricing_version=tracker.pricing_version,
            termination_reason=reason,
        )

    def route_and_execute(
        self,
        query: str,
        budget: Optional[BudgetConfigSchema] = None,
        media_bytes: Optional[bytes] = None,
        media_mime_type: Optional[str] = None,
        media_filename: Optional[str] = None,
    ) -> RouteQueryResponse:
        """Plan dynamic execution graph, enforce compute budgets, and persist trace."""
        start_time = time.perf_counter()
        timestamp = datetime.now(timezone.utc).isoformat()
        tracker = BudgetTracker(
            limits=self._resolve_limits(budget),
            pricing_version=self._pricing_version,
        )

        t_est = time.perf_counter()
        complexity_resp = self._estimator.estimate(query)
        est_ms = (time.perf_counter() - t_est) * 1000
        est_usage = getattr(self._gemini, "_last_structured_usage", None)
        if isinstance(est_usage, tuple) and len(est_usage) == 4:
            tracker.record_usage(*est_usage)

        complexity = ComplexityAnalysisResult(
            complexity_score=complexity_resp.complexity_score,
            classification=complexity_resp.classification,
            reasoning=complexity_resp.reasoning,
            detected_factors=complexity_resp.detected_factors,
            recommended_tier=complexity_resp.recommended_tier,
        )
        initial_route = self.select_route(complexity.classification)
        current_route = initial_route
        escalated = False
        escalation_reason: Optional[str] = None
        termination_reason: TerminationReason = "CONFIDENCE_REACHED"

        modality = "text"
        if media_bytes is not None and media_mime_type:
            if media_mime_type.startswith("image/"):
                modality = "image"
            elif media_mime_type.startswith("audio/"):
                modality = "audio"

        needs_retrieval = initial_route == "RETRIEVAL"
        selected_tools = self._tools.select_tools(query)
        graph = DynamicExecutionPlanner.build_graph(
            query=query,
            complexity=complexity,
            needs_retrieval=needs_retrieval,
            needs_verification=True,
            selected_tools=[name for name, _ in selected_tools],
            modality=modality,
        )
        executor = GraphExecutor(graph)
        executor.mark_executed("modality_detection", 0.1, f"Detected modality: {modality}")
        if modality == "image":
            executor.mark_executed(
                "vision_processing",
                0.1,
                f"Prepared image ({media_filename or 'upload'}, {media_mime_type})",
            )
        elif modality == "audio":
            executor.mark_executed(
                "audio_processing",
                0.1,
                f"Prepared audio ({media_filename or 'upload'}, {media_mime_type})",
            )
        executor.mark_executed(
            "complexity_analysis",
            est_ms,
            f"{complexity.classification} ({complexity.complexity_score}/100)",
        )

        try:
            retrieved_docs: List[RetrievedDocument] = []
            if needs_retrieval:
                t_ret = time.perf_counter()
                retrieved_docs = self._kb.search(query, top_k=3)
                ret_ms = (time.perf_counter() - t_ret) * 1000
                executor.mark_executed(
                    "retrieval",
                    ret_ms,
                    f"Retrieved {len(retrieved_docs)} document(s)",
                )

            tool_executions: List[ToolExecutionRecord] = []
            effective_query = query
            if selected_tools:
                tool_limit = tracker.check_can_execute()
                if tool_limit is not None:
                    termination_reason = tool_limit
                    executor.mark_skipped(
                        "tool_execution", f"Stopped before tools: {tool_limit}"
                    )
                else:
                    t_tools = time.perf_counter()
                    for tool_name, tool_input in selected_tools:
                        tool_executions.append(
                            self._tools.execute_tool(tool_name, tool_input)
                        )
                    tools_ms = (time.perf_counter() - t_tools) * 1000
                    ok_tools = [t for t in tool_executions if t.status == "SUCCESS"]
                    executor.mark_executed(
                        "tool_execution",
                        tools_ms,
                        f"Executed {len(tool_executions)} tool(s), {len(ok_tools)} succeeded",
                    )
                    if ok_tools:
                        tool_ctx = "\n".join(
                            f"[{t.tool_name}]: {t.output_summary}" for t in ok_tools
                        )
                        effective_query = (
                            f"External Tool Results:\n{tool_ctx}\n\nUser Query:\n{query}"
                        )

            # Budget check before primary model inference
            target_model = (
                self._gemini.fast_model_name
                if current_route == "LIGHTWEIGHT"
                else self._gemini.model_name
            )
            est_in = max(1, len(query.split()) * 2)
            limit_hit = tracker.check_can_execute(
                estimated_input_tokens=est_in,
                estimated_output_tokens=0,
                model=target_model,
            )
            if limit_hit is not None:
                termination_reason = limit_hit
                executor.mark_skipped(
                    "model_inference", f"Stopped before inference: {limit_hit}"
                )
                executor.mark_skipped("verification", f"Stopped: {limit_hit}")
                executor.mark_skipped("conditional_escalation", f"Stopped: {limit_hit}")
                final_graph = executor.finalize(
                    f"Stopped before inference ({limit_hit})"
                )
                budget_summary = self._build_budget_summary(tracker, termination_reason)
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                confidence = ConfidenceAssessment(
                    confidence_score=0,
                    confidence_level="LOW",
                    supporting_signals=[f"Execution stopped: {limit_hit}"],
                    verification_status="SKIPPED",
                )
                trace_id = self._traces.record_trace(
                    query=query,
                    complexity_score=complexity.complexity_score,
                    classification=complexity.classification,
                    selected_route=current_route,
                    initial_route=initial_route,
                    final_route=current_route,
                    escalated=False,
                    confidence_score=0,
                    verification_status="SKIPPED",
                    model=target_model,
                    latency_ms=latency_ms,
                    prompt_tokens=tracker.input_tokens,
                    completion_tokens=tracker.output_tokens,
                    total_tokens=tracker.total_tokens,
                    timestamp=timestamp,
                    status="SUCCESS",
                    estimated_cost_usd=budget_summary.estimated_cost_usd,
                    termination_reason=termination_reason,
                    budget_summary=budget_summary,
                    execution_graph=final_graph,
                )
                return RouteQueryResponse(
                    trace_id=trace_id,
                    query=query,
                    answer=f"Execution stopped before model inference due to {limit_hit}.",
                    selected_route=current_route,
                    initial_route=initial_route,
                    final_route=current_route,
                    escalated=False,
                    model=target_model,
                    complexity=complexity,
                    confidence=confidence,
                    execution_graph=final_graph,
                    retrieved_documents=retrieved_docs,
                    latency_ms=latency_ms,
                    token_usage=TokenUsage(
                        prompt_tokens=tracker.input_tokens,
                        completion_tokens=tracker.output_tokens,
                        total_tokens=tracker.total_tokens,
                    ),
                    estimated_cost_usd=budget_summary.estimated_cost_usd,
                    termination_reason=termination_reason,
                    budget_summary=budget_summary,
                    status="SUCCESS",
                    timestamp=timestamp,
                )

            t_inf = time.perf_counter()
            if media_bytes is not None and media_mime_type:
                text_result = self._gemini.generate_multimodal(
                    prompt=effective_query,
                    media_bytes=media_bytes,
                    mime_type=media_mime_type,
                    model_override=self._gemini.model_name,
                )
            else:
                text_result, retrieved_docs = self._execute_route(
                    current_route,
                    effective_query,
                    pre_retrieved_docs=retrieved_docs if needs_retrieval else None,
                )
            inf_ms = (time.perf_counter() - t_inf) * 1000
            tracker.record_usage(
                text_result.model,
                text_result.prompt_tokens,
                text_result.completion_tokens,
                text_result.total_tokens,
            )
            executor.mark_executed(
                "model_inference",
                inf_ms,
                f"{current_route} via {text_result.model}",
            )

            # Budget check before verification
            ver_limit = tracker.check_can_execute(
                estimated_input_tokens=est_in,
                estimated_output_tokens=0,
                model=self._gemini.model_name,
            )
            if ver_limit is not None:
                termination_reason = ver_limit
                executor.mark_skipped("verification", f"Stopped: {ver_limit}")
                executor.mark_skipped("conditional_escalation", f"Stopped: {ver_limit}")
                confidence = self._assessor.assess(
                    query=query,
                    answer=text_result.text,
                    route=current_route,
                    retrieved_docs=retrieved_docs,
                    run_verification=False,
                )
            else:
                t_ver = time.perf_counter()
                confidence = self._assessor.assess(
                    query=query,
                    answer=text_result.text,
                    route=current_route,
                    retrieved_docs=retrieved_docs,
                    run_verification=True,
                )
                ver_ms = (time.perf_counter() - t_ver) * 1000
                ver_usage = getattr(self._gemini, "_last_structured_usage", None)
                if isinstance(ver_usage, tuple) and len(ver_usage) == 4:
                    tracker.record_usage(*ver_usage)
                executor.mark_executed(
                    "verification",
                    ver_ms,
                    f"Confidence {confidence.confidence_score}/100 ({confidence.verification_status})",
                )

                next_route = ESCALATION_ORDER.get(current_route)
                if (
                    confidence.confidence_score < self._escalation_threshold
                    and next_route is not None
                ):
                    esc_limit = tracker.check_can_execute(
                        estimated_input_tokens=est_in,
                        estimated_output_tokens=0,
                        model=self._gemini.model_name,
                    )
                    if esc_limit is not None:
                        termination_reason = esc_limit
                        executor.mark_skipped(
                            "conditional_escalation", f"Stopped: {esc_limit}"
                        )
                    else:
                        escalation_reason = (
                            f"Confidence {confidence.confidence_score}/100 below threshold "
                            f"{self._escalation_threshold} on {current_route} "
                            f"(verification={confidence.verification_status})"
                        )
                        t_esc = time.perf_counter()
                        current_route = next_route
                        escalated = True
                        text_result, retrieved_docs = self._execute_route(
                            current_route, query
                        )
                        tracker.record_usage(
                            text_result.model,
                            text_result.prompt_tokens,
                            text_result.completion_tokens,
                            text_result.total_tokens,
                        )
                        confidence = self._assessor.assess(
                            query=query,
                            answer=text_result.text,
                            route=current_route,
                            retrieved_docs=retrieved_docs,
                            run_verification=True,
                        )
                        esc_ver_usage = getattr(self._gemini, "_last_structured_usage", None)
                        if isinstance(esc_ver_usage, tuple) and len(esc_ver_usage) == 4:
                            tracker.record_usage(*esc_ver_usage)
                        esc_ms = (time.perf_counter() - t_esc) * 1000
                        executor.mark_executed(
                            "conditional_escalation",
                            esc_ms,
                            f"Escalated {initial_route} -> {current_route}",
                        )
                        termination_reason = (
                            "CONFIDENCE_REACHED"
                            if confidence.confidence_score >= self._escalation_threshold
                            else "MAX_ESCALATIONS"
                        )
                else:
                    termination_reason = (
                        "CONFIDENCE_REACHED"
                        if confidence.confidence_score >= self._escalation_threshold
                        else "MAX_ESCALATIONS"
                    )
                    skip_why = (
                        f"Confidence {confidence.confidence_score}/100 >= threshold {self._escalation_threshold}"
                        if next_route is not None
                        else f"Already at maximum route ({current_route})"
                    )
                    executor.mark_skipped("conditional_escalation", skip_why)

            final_graph = executor.finalize(
                f"{termination_reason} on {current_route} (escalated={escalated})"
            )
            budget_summary = self._build_budget_summary(tracker, termination_reason)
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            token_usage = (
                TokenUsage(
                    prompt_tokens=tracker.input_tokens,
                    completion_tokens=tracker.output_tokens,
                    total_tokens=tracker.total_tokens,
                )
                if tracker.total_tokens > 0
                else None
            )

            trace_id = self._traces.record_trace(
                query=query,
                complexity_score=complexity.complexity_score,
                classification=complexity.classification,
                selected_route=current_route,
                initial_route=initial_route,
                final_route=current_route,
                escalated=escalated,
                escalation_reason=escalation_reason,
                confidence_score=confidence.confidence_score,
                verification_status=confidence.verification_status,
                model=text_result.model,
                latency_ms=latency_ms,
                prompt_tokens=tracker.input_tokens if tracker.total_tokens > 0 else None,
                completion_tokens=tracker.output_tokens if tracker.total_tokens > 0 else None,
                total_tokens=tracker.total_tokens if tracker.total_tokens > 0 else None,
                timestamp=timestamp,
                status="SUCCESS",
                estimated_cost_usd=budget_summary.estimated_cost_usd,
                termination_reason=termination_reason,
                budget_summary=budget_summary,
                execution_graph=final_graph,
                tool_executions=tool_executions,
                modality=modality,
                media_filename=media_filename,
            )

            return RouteQueryResponse(
                trace_id=trace_id,
                query=query,
                answer=text_result.text,
                selected_route=current_route,
                initial_route=initial_route,
                final_route=current_route,
                escalated=escalated,
                escalation_reason=escalation_reason,
                model=text_result.model,
                complexity=complexity,
                confidence=confidence,
                execution_graph=final_graph,
                tool_executions=tool_executions,
                retrieved_documents=retrieved_docs,
                latency_ms=latency_ms,
                token_usage=token_usage,
                estimated_cost_usd=budget_summary.estimated_cost_usd,
                termination_reason=termination_reason,
                budget_summary=budget_summary,
                modality=modality,
                media_filename=media_filename,
                status="SUCCESS",
                timestamp=timestamp,
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            executor.mark_failed("model_inference", latency_ms, str(exc))
            failed_graph = executor.finalize(f"ERROR: {exc}")
            budget_summary = self._build_budget_summary(tracker, "ERROR")
            fallback_model = (
                self._gemini.fast_model_name
                if current_route == "LIGHTWEIGHT"
                else self._gemini.model_name
            )
            self._traces.record_trace(
                query=query,
                complexity_score=complexity.complexity_score,
                classification=complexity.classification,
                selected_route=current_route,
                initial_route=initial_route,
                final_route=current_route,
                escalated=escalated,
                escalation_reason=escalation_reason,
                model=fallback_model,
                latency_ms=latency_ms,
                prompt_tokens=None,
                completion_tokens=None,
                total_tokens=None,
                timestamp=timestamp,
                status="ERROR",
                error_message=str(exc),
                estimated_cost_usd=budget_summary.estimated_cost_usd,
                termination_reason="ERROR",
                budget_summary=budget_summary,
                execution_graph=failed_graph,
            )
            raise
