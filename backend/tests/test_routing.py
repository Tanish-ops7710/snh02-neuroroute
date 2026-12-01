import json
from unittest.mock import MagicMock

import pytest

from app.schemas.complexity import ComplexityAnalysisResponse
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.gemini_client import (
    GeminiAPIError,
    GeminiService,
    GeminiTextResult,
)
from app.services.knowledge_base import KnowledgeDocument, LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def _make_engine(
    classification: str,
    score: int,
    answer_text: str = "Mocked answer",
    kb_docs: list[KnowledgeDocument] | None = None,
) -> tuple[RoutingEngine, MagicMock, TraceStore]:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_gemini.generate_structured.return_value = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Verified OK",
        }
    )
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text=answer_text,
        model=(
            "gemini-3.5-flash-lite"
            if classification == "EASY"
            else "gemini-3.8-flash"
        ),
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
    )

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=score,
        classification=classification,  # type: ignore[arg-type]
        reasoning=f"Classified as {classification}",
        detected_factors=["test-factor"],
        recommended_tier=(
            "LOW_COST_FAST"
            if classification == "EASY"
            else "BALANCED"
            if classification == "MEDIUM"
            else "HIGH_CAPABILITY"
        ),
        model="gemini-3.8-flash",
    )

    kb = LocalKnowledgeBase(documents=kb_docs)
    store = TraceStore(db_path=":memory:")
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=kb,
        trace_store=store,
        escalation_threshold=0,
    )
    return engine, mock_gemini, store


def test_easy_query_routes_to_lightweight() -> None:
    engine, mock_gemini, store = _make_engine("EASY", 12, "Paris")
    result = engine.route_and_execute("What is the capital of France?")

    assert result.selected_route == "LIGHTWEIGHT"
    assert result.model == "gemini-3.5-flash-lite"
    assert result.answer == "Paris"
    assert result.status == "SUCCESS"
    assert result.token_usage is not None
    assert result.token_usage.total_tokens == 30
    assert len(store.list_traces()) == 1
    mock_gemini.generate_text.assert_called_once()


def test_medium_query_routes_to_retrieval_with_local_docs() -> None:
    docs = [
        KnowledgeDocument(
            id="doc-1",
            title="NeuroRoute RAG",
            content="NeuroRoute uses TF-IDF retrieval to ground medium complexity queries.",
        )
    ]
    engine, mock_gemini, store = _make_engine(
        "MEDIUM", 52, "Grounded answer", kb_docs=docs
    )
    result = engine.route_and_execute("How does NeuroRoute retrieval work?")

    assert result.selected_route == "RETRIEVAL"
    assert len(result.retrieved_documents) == 1
    assert result.retrieved_documents[0].id == "doc-1"
    called_prompt = mock_gemini.generate_text.call_args.kwargs["prompt"]
    assert "Retrieved Knowledge Base Context:" in called_prompt
    assert len(store.list_traces()) == 1


def test_medium_query_handles_empty_retrieval_gracefully() -> None:
    engine, mock_gemini, _ = _make_engine("MEDIUM", 48, "Fallback answer", kb_docs=[])
    result = engine.route_and_execute("Unmatched topic query")

    assert result.selected_route == "RETRIEVAL"
    assert result.retrieved_documents == []
    called_prompt = mock_gemini.generate_text.call_args.kwargs["prompt"]
    assert "No matching documents were found" in called_prompt


def test_hard_query_routes_to_advanced_reasoning() -> None:
    engine, _, store = _make_engine("HARD", 88, "Deep architectural analysis")
    result = engine.route_and_execute("Design a multi-region active-active database.")

    assert result.selected_route == "ADVANCED_REASONING"
    assert result.model == "gemini-3.8-flash"
    traces = store.list_traces()
    assert len(traces) == 1
    assert traces[0].selected_route == "ADVANCED_REASONING"


def test_routing_records_error_trace_on_gemini_failure() -> None:
    engine, mock_gemini, store = _make_engine("HARD", 90)
    mock_gemini.generate_text.side_effect = GeminiAPIError("Upstream 503")

    with pytest.raises(GeminiAPIError):
        engine.route_and_execute("Complex query")

    traces = store.list_traces()
    assert len(traces) == 1
    assert traces[0].status == "ERROR"
    assert "Upstream 503" in (traces[0].error_message or "")
