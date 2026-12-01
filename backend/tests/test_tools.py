import json
from unittest.mock import MagicMock, patch

from app.schemas.complexity import ComplexityAnalysisResponse
from app.schemas.routing import BudgetConfigSchema
from app.services.answer_verifier import AnswerVerifierService
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.gemini_client import GeminiService, GeminiTextResult
from app.services.knowledge_base import LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.tool_registry import ToolRegistry
from app.services.trace_store import TraceStore


def test_tool_selection_and_safe_calculator() -> None:
    registry = ToolRegistry()
    selected = registry.select_tools("What is 25 * 4 + 10?")
    assert any(name == "calculator" for name, _ in selected)

    res = registry.execute_tool("calculator", "25 * 4 + 10")
    assert res.status == "SUCCESS"
    assert res.output_summary == "110"


def test_calculator_rejects_unsafe_expressions() -> None:
    registry = ToolRegistry()
    res = registry.execute_tool("calculator", "__import__('os').system('echo hi')")
    assert res.status == "FAILED"
    assert res.error_message is not None


def test_datetime_lookup_tool() -> None:
    registry = ToolRegistry()
    selected = registry.select_tools("What is the current UTC date and time today?")
    assert any(name == "datetime_lookup" for name, _ in selected)

    res = registry.execute_tool("datetime_lookup", "current_utc")
    assert res.status == "SUCCESS"
    assert "UTC:" in res.output_summary


def test_web_search_handles_timeout_gracefully() -> None:
    registry = ToolRegistry(timeout_s=0.1)
    with patch("app.services.tool_registry.httpx.get", side_effect=TimeoutError("timed out")):
        res = registry.execute_tool("web_search", "latest AI news")
    assert res.status == "FAILED"
    assert "timed out" in (res.error_message or "")


def test_routing_engine_executes_tools_and_persists_in_sqlite() -> None:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_gemini.generate_text.return_value = GeminiTextResult(
        text="12 * 8 equals 96.",
        model="gemini-3.5-flash-lite",
        prompt_tokens=15,
        completion_tokens=8,
        total_tokens=23,
    )
    mock_gemini.generate_structured.return_value = json.dumps(
        {"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"}
    )
    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10,
        classification="EASY",
        reasoning="Simple arithmetic",
        detected_factors=["arithmetic"],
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

    res = engine.route_and_execute("Calculate 12 * 8")
    assert len(res.tool_executions) == 1
    assert res.tool_executions[0].tool_name == "calculator"
    assert res.tool_executions[0].output_summary == "96"
    assert res.execution_graph is not None
    assert "tool_execution" in res.execution_graph.executed_nodes

    persisted = store.list_traces()[0]
    assert len(persisted.tool_executions) == 1
    assert persisted.tool_executions[0].output_summary == "96"


def test_tool_execution_respects_budget_limits() -> None:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=10,
        classification="EASY",
        reasoning="Simple",
        detected_factors=["math"],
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
        "Calculate 12 * 8",
        budget=BudgetConfigSchema(max_execution_time_ms=0.0001),
    )
    assert res.tool_executions == []
    assert res.execution_graph is not None
    assert "tool_execution" in res.execution_graph.skipped_nodes


def test_calculator_ignores_iso_dates_and_extracts_real_math() -> None:
    registry = ToolRegistry()
    selected = registry.select_tools("Persistence check 2026-12-01: What is 7 * 8?")
    calc_inputs = [inp for name, inp in selected if name == "calculator"]
    assert calc_inputs == ["7 * 8"]

    res = registry.execute_tool("calculator", calc_inputs[0])
    assert res.status == "SUCCESS"
    assert res.output_summary == "56"


def test_calculator_not_selected_for_date_only_or_non_math_queries() -> None:
    registry = ToolRegistry()
    assert not any(
        name == "calculator"
        for name, _ in registry.select_tools("Meeting scheduled on 2026-12-01")
    )
    assert not any(
        name == "calculator"
        for name, _ in registry.select_tools("Explain distributed consensus.")
    )
