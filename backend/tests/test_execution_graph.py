import json
from unittest.mock import MagicMock

import pytest

from app.schemas.complexity import ComplexityAnalysisResponse
from app.services.answer_verifier import AnswerVerifierService
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.execution_graph import DynamicExecutionPlanner
from app.services.gemini_client import (
    GeminiService,
    GeminiTextResult,
    GeminiTimeoutError,
)
from app.services.knowledge_base import KnowledgeDocument, LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def _make_graph_engine(
    classification: str,
    answers: list[str],
    verifier_json: list[str],
    threshold: int = 65,
    fail_inference: bool = False,
) -> tuple[RoutingEngine, TraceStore]:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"

    if fail_inference:
        mock_gemini.generate_text.side_effect = GeminiTimeoutError("Timed out")
    else:
        mock_gemini.generate_text.side_effect = [
            GeminiTextResult(
                text=ans,
                model="gemini-3.5-flash-lite" if classification == "EASY" and i == 0 else "gemini-3.8-flash",
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
            )
            for i, ans in enumerate(answers)
        ]

    mock_gemini.generate_structured.side_effect = verifier_json

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10 if classification == "EASY" else 50 if classification == "MEDIUM" else 90,
        classification=classification,  # type: ignore[arg-type]
        reasoning="Graph test",
        detected_factors=["test"],
        recommended_tier="LOW_COST_FAST",
        model="gemini-3.8-flash",
    )

    kb = LocalKnowledgeBase(
        documents=[
            KnowledgeDocument(
                id="kb-1",
                title="NeuroRoute RAG",
                content="NeuroRoute uses TF-IDF retrieval for medium queries.",
            )
        ]
    )
    store = TraceStore(db_path=":memory:")
    assessor = ConfidenceAssessorService(AnswerVerifierService(mock_gemini))
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=kb,
        trace_store=store,
        confidence_assessor=assessor,
        escalation_threshold=threshold,
    )
    return engine, store


def test_simple_query_generates_lightweight_graph_with_skipped_retrieval() -> None:
    passed = json.dumps({"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"})
    engine, store = _make_graph_engine("EASY", ["Paris is the capital of France."], [passed])

    res = engine.route_and_execute("What is the capital of France?")
    assert res.execution_graph is not None
    assert "retrieval" in res.execution_graph.skipped_nodes
    assert "conditional_escalation" in res.execution_graph.skipped_nodes
    assert "model_inference" in res.execution_graph.executed_nodes
    assert "termination" in res.execution_graph.executed_nodes

    persisted = store.list_traces()[0]
    assert persisted.execution_graph is not None
    assert persisted.execution_graph.graph_id == res.execution_graph.graph_id


def test_medium_query_executes_retrieval_node() -> None:
    passed = json.dumps({"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"})
    engine, _ = _make_graph_engine(
        "MEDIUM",
        ["NeuroRoute uses TF-IDF retrieval to ground medium complexity queries."],
        [passed],
    )

    res = engine.route_and_execute("How does NeuroRoute retrieval work?")
    assert res.execution_graph is not None
    assert "retrieval" in res.execution_graph.executed_nodes
    assert "retrieval" not in res.execution_graph.skipped_nodes


def test_different_inputs_produce_different_graphs() -> None:
    passed = json.dumps({"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"})
    easy_engine, _ = _make_graph_engine("EASY", ["Paris"], [passed])
    med_engine, _ = _make_graph_engine("MEDIUM", ["Detailed RAG answer."], [passed])

    easy_res = easy_engine.route_and_execute("Capital of France?")
    med_res = med_engine.route_and_execute("Explain NeuroRoute RAG.")

    assert easy_res.execution_graph is not None
    assert med_res.execution_graph is not None
    assert easy_res.execution_graph.executed_nodes != med_res.execution_graph.executed_nodes


def test_escalation_node_executes_on_low_confidence() -> None:
    failed = json.dumps({"is_accurate": False, "completeness_ok": False, "issues": ["Short"], "summary": "Short"})
    passed = json.dumps({"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"})
    engine, _ = _make_graph_engine("EASY", ["No", "Paris is the capital of France."], [failed, passed], threshold=65)

    res = engine.route_and_execute("What is the capital of France?")
    assert res.execution_graph is not None
    assert res.escalated is True
    assert "conditional_escalation" in res.execution_graph.executed_nodes


def test_node_failure_recorded_in_persisted_graph() -> None:
    engine, store = _make_graph_engine("EASY", [], [], fail_inference=True)
    with pytest.raises(GeminiTimeoutError):
        engine.route_and_execute("Timeout test")

    persisted = store.list_traces()[0]
    assert persisted.status == "ERROR"
    assert persisted.execution_graph is not None
    failed_nodes = [n for n in persisted.execution_graph.nodes if n.status == "FAILED"]
    assert len(failed_nodes) == 1
    assert failed_nodes[0].id == "model_inference"
