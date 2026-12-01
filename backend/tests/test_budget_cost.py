import json
from unittest.mock import MagicMock

from app.schemas.complexity import ComplexityAnalysisResponse
from app.schemas.routing import BudgetConfigSchema
from app.services.answer_verifier import AnswerVerifierService
from app.services.budget_manager import (
    BudgetLimits,
    BudgetTracker,
    ModelPricing,
    estimate_cost_usd,
)
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.gemini_client import GeminiService, GeminiTextResult
from app.services.knowledge_base import LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def test_estimate_cost_usd_with_fixture_and_unknown_model() -> None:
    fixture = {"test-model": ModelPricing(input_per_1m_usd=1.0, output_per_1m_usd=2.0)}
    cost = estimate_cost_usd("test-model", 1000, 500, pricing_table=fixture)
    assert cost == 0.002

    # Unknown model returns None (never invented)
    assert estimate_cost_usd("unknown-model", 1000, 500, pricing_table=fixture) is None

    # Missing token usage returns None
    assert estimate_cost_usd("test-model", None, None, pricing_table=fixture) is None


def test_budget_tracker_enforces_all_limits_independently() -> None:
    tracker_in = BudgetTracker(BudgetLimits(max_input_tokens=10))
    assert tracker_in.check_can_execute(estimated_input_tokens=15) == "BUDGET_EXHAUSTED"

    tracker_out = BudgetTracker(BudgetLimits(max_output_tokens=10))
    tracker_out.record_usage("gemini-3.5-flash-lite", 5, 10, 15)
    assert tracker_out.check_can_execute(estimated_output_tokens=1) == "BUDGET_EXHAUSTED"

    tracker_tot = BudgetTracker(BudgetLimits(max_total_tokens=20))
    tracker_tot.record_usage("gemini-3.5-flash-lite", 10, 10, 20)
    assert tracker_tot.check_can_execute(estimated_input_tokens=1) == "BUDGET_EXHAUSTED"

    tracker_cost = BudgetTracker(BudgetLimits(max_estimated_cost_usd=0.000001))
    assert (
        tracker_cost.check_can_execute(
            estimated_input_tokens=100, model="gemini-3.5-flash-lite"
        )
        == "COST_LIMIT"
    )

    tracker_time = BudgetTracker(BudgetLimits(max_execution_time_ms=0.0))
    assert tracker_time.check_can_execute() == "TIME_LIMIT"


def test_routing_engine_stops_before_inference_when_budget_exceeded() -> None:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10,
        classification="EASY",
        reasoning="Simple",
        detected_factors=["factual"],
        recommended_tier="LOW_COST_FAST",
        model="gemini-3.5-flash-lite",
    )

    store = TraceStore(db_path=":memory:")
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=LocalKnowledgeBase(documents=[]),
        trace_store=store,
        confidence_assessor=ConfidenceAssessorService(AnswerVerifierService(mock_gemini)),
    )

    res = engine.route_and_execute(
        "What is the capital of France?",
        budget=BudgetConfigSchema(max_input_tokens=1),
    )

    assert res.termination_reason == "BUDGET_EXHAUSTED"
    assert res.execution_graph is not None
    assert "model_inference" in res.execution_graph.skipped_nodes
    mock_gemini.generate_text.assert_not_called()

    persisted = store.list_traces()[0]
    assert persisted.termination_reason == "BUDGET_EXHAUSTED"
    assert persisted.budget_summary is not None


def test_routing_engine_records_cost_and_confidence_reached() -> None:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text="Paris is the capital of France.",
        model="gemini-3.5-flash-lite",
        prompt_tokens=20,
        completion_tokens=10,
        total_tokens=30,
    )
    mock_gemini.generate_structured.return_value = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Accurate",
        }
    )

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10,
        classification="EASY",
        reasoning="Simple",
        detected_factors=["factual"],
        recommended_tier="LOW_COST_FAST",
        model="gemini-3.5-flash-lite",
    )

    store = TraceStore(db_path=":memory:")
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=LocalKnowledgeBase(documents=[]),
        trace_store=store,
        confidence_assessor=ConfidenceAssessorService(AnswerVerifierService(mock_gemini)),
    )

    res = engine.route_and_execute("What is the capital of France?")
    assert res.termination_reason == "CONFIDENCE_REACHED"
    assert res.estimated_cost_usd is not None
    assert res.estimated_cost_usd > 0
    assert res.budget_summary is not None
    assert res.budget_summary.used_total_tokens == 30


def test_unknown_model_does_not_assume_zero_cost() -> None:
    tracker = BudgetTracker(BudgetLimits(max_estimated_cost_usd=0.05))
    assert (
        tracker.check_can_execute(estimated_input_tokens=10, model="unknown-model")
        == "COST_LIMIT"
    )
    tracker.record_usage("unknown-model", 10, 10, 20)
    assert tracker._has_unknown_cost is True
    assert tracker.check_can_execute() == "COST_LIMIT"


def test_all_gemini_calls_counted_in_budget_tracker() -> None:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_gemini._last_structured_usage = ("gemini-3.5-flash-lite", 15, 5, 20)
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text="Paris is the capital of France.",
        model="gemini-3.5-flash-lite",
        prompt_tokens=20,
        completion_tokens=10,
        total_tokens=30,
    )
    mock_gemini.generate_structured.return_value = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Accurate",
        }
    )

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10,
        classification="EASY",
        reasoning="Simple",
        detected_factors=["factual"],
        recommended_tier="LOW_COST_FAST",
        model="gemini-3.5-flash-lite",
    )

    store = TraceStore(db_path=":memory:")
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=LocalKnowledgeBase(documents=[]),
        trace_store=store,
        confidence_assessor=ConfidenceAssessorService(AnswerVerifierService(mock_gemini)),
    )

    res = engine.route_and_execute("What is the capital of France?")
    assert res.budget_summary is not None
    # 20 (complexity) + 30 (inference) + 20 (verification) = 70
    assert res.budget_summary.used_total_tokens == 70
