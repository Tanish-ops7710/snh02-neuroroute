from datetime import datetime, timezone
import time
from typing import List, Optional

from app.schemas.complexity import ComplexityAnalysisResult
from app.schemas.routing import (
    ConfidenceAssessment,
    RetrievedDocument,
    RouteQueryResponse,
    RouteType,
    TokenUsage,
)
from app.services.answer_verifier import AnswerVerifierService
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.gemini_client import GeminiService, GeminiTextResult
from app.services.knowledge_base import LocalKnowledgeBase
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
    """Orchestrates complexity estimation, route selection, confidence, and escalation."""

    def __init__(
        self,
        gemini_service: GeminiService,
        estimator: ComplexityEstimatorService,
        knowledge_base: LocalKnowledgeBase,
        trace_store: TraceStore,
        confidence_assessor: Optional[ConfidenceAssessorService] = None,
        escalation_threshold: int = 65,
    ) -> None:
        self._gemini = gemini_service
        self._estimator = estimator
        self._kb = knowledge_base
        self._traces = trace_store
        self._assessor = confidence_assessor or ConfidenceAssessorService(
            AnswerVerifierService(gemini_service)
        )
        self._escalation_threshold = escalation_threshold

    @staticmethod
    def select_route(classification: str) -> RouteType:
        if classification == "EASY":
            return "LIGHTWEIGHT"
        if classification == "MEDIUM":
            return "RETRIEVAL"
        return "ADVANCED_REASONING"

    def _execute_route(
        self, route: RouteType, query: str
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
            docs = self._kb.search(query, top_k=3)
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
    def _build_token_usage(text_result: GeminiTextResult) -> Optional[TokenUsage]:
        if any(
            v is not None
            for v in (
                text_result.prompt_tokens,
                text_result.completion_tokens,
                text_result.total_tokens,
            )
        ):
            return TokenUsage(
                prompt_tokens=text_result.prompt_tokens,
                completion_tokens=text_result.completion_tokens,
                total_tokens=text_result.total_tokens,
            )
        return None

    def route_and_execute(self, query: str) -> RouteQueryResponse:
        """Classify query, execute route, assess confidence, and escalate at most once."""
        start_time = time.perf_counter()
        timestamp = datetime.now(timezone.utc).isoformat()

        complexity_resp = self._estimator.estimate(query)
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

        try:
            text_result, retrieved_docs = self._execute_route(current_route, query)
            confidence: ConfidenceAssessment = self._assessor.assess(
                query=query,
                answer=text_result.text,
                route=current_route,
                retrieved_docs=retrieved_docs,
                run_verification=True,
            )

            # Automatic escalation (max 1 escalation per query)
            next_route = ESCALATION_ORDER.get(current_route)
            if (
                confidence.confidence_score < self._escalation_threshold
                and next_route is not None
            ):
                escalation_reason = (
                    f"Confidence {confidence.confidence_score}/100 below threshold "
                    f"{self._escalation_threshold} on {current_route} "
                    f"(verification={confidence.verification_status})"
                )
                current_route = next_route
                escalated = True
                text_result, retrieved_docs = self._execute_route(current_route, query)
                confidence = self._assessor.assess(
                    query=query,
                    answer=text_result.text,
                    route=current_route,
                    retrieved_docs=retrieved_docs,
                    run_verification=True,
                )

            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            token_usage = self._build_token_usage(text_result)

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
                prompt_tokens=text_result.prompt_tokens,
                completion_tokens=text_result.completion_tokens,
                total_tokens=text_result.total_tokens,
                timestamp=timestamp,
                status="SUCCESS",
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
                retrieved_documents=retrieved_docs,
                latency_ms=latency_ms,
                token_usage=token_usage,
                status="SUCCESS",
                timestamp=timestamp,
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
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
            )
            raise
