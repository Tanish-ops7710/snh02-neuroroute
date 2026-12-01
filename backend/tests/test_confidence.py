import json
from unittest.mock import MagicMock

from app.schemas.complexity import ComplexityAnalysisResponse
from app.services.answer_verifier import AnswerVerifierService
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.gemini_client import (
    GeminiService,
    GeminiTextResult,
    GeminiTimeoutError,
)
from app.services.knowledge_base import KnowledgeDocument, LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def _make_engine_for_confidence(
    classification: str,
    answers: list[str],
    verifier_json_responses: list[str] | None = None,
    verifier_side_effect: Exception | None = None,
    threshold: int = 65,
) -> tuple[RoutingEngine, TraceStore]:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.8-flash"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    mock_gemini.generate_text.side_effect = [
        GeminiTextResult(
            text=ans,
            model="gemini-3.5-flash-lite" if i == 0 and classification == "EASY" else "gemini-3.8-flash",
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
        )
        for i, ans in enumerate(answers)
    ]

    if verifier_side_effect is not None:
        mock_gemini.generate_structured.side_effect = verifier_side_effect
    elif verifier_json_responses is not None:
        mock_gemini.generate_structured.side_effect = verifier_json_responses

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=20 if classification == "EASY" else 55 if classification == "MEDIUM" else 90,
        classification=classification,  # type: ignore[arg-type]
        reasoning="Test classification",
        detected_factors=["test"],
        recommended_tier="LOW_COST_FAST",
        model="gemini-3.8-flash",
    )

    kb = LocalKnowledgeBase(
        documents=[
            KnowledgeDocument(
                id="kb-1",
                title="Paris Capital",
                content="Paris is the capital of France and a major European city.",
            )
        ]
    )
    store = TraceStore(db_path=":memory:")
    verifier = AnswerVerifierService(mock_gemini)
    assessor = ConfidenceAssessorService(verifier)
    engine = RoutingEngine(
        gemini_service=mock_gemini,
        estimator=mock_estimator,
        knowledge_base=kb,
        trace_store=store,
        confidence_assessor=assessor,
        escalation_threshold=threshold,
    )
    return engine, store


def test_high_confidence_does_not_escalate() -> None:
    passed_ver = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Accurate and complete.",
        }
    )
    engine, store = _make_engine_for_confidence(
        classification="EASY",
        answers=["Paris is the capital of France."],
        verifier_json_responses=[passed_ver],
    )

    res = engine.route_and_execute("What is the capital of France?")
    assert res.escalated is False
    assert res.initial_route == "LIGHTWEIGHT"
    assert res.final_route == "LIGHTWEIGHT"
    assert res.confidence.verification_status == "PASSED"
    assert res.confidence.confidence_score >= 65
    assert store.list_traces()[0].escalated is False


def test_low_confidence_triggers_single_escalation() -> None:
    failed_ver = json.dumps(
        {
            "is_accurate": False,
            "completeness_ok": False,
            "issues": ["Too vague"],
            "summary": "Answer lacks detail.",
        }
    )
    passed_ver = json.dumps(
        {
            "is_accurate": True,
            "completeness_ok": True,
            "issues": [],
            "summary": "Grounded and complete.",
        }
    )
    engine, store = _make_engine_for_confidence(
        classification="EASY",
        answers=["Idk", "Paris is the capital of France based on the local knowledge base."],
        verifier_json_responses=[failed_ver, passed_ver],
        threshold=65,
    )

    res = engine.route_and_execute("What is the capital of France?")
    assert res.escalated is True
    assert res.initial_route == "LIGHTWEIGHT"
    assert res.final_route == "RETRIEVAL"
    assert res.escalation_reason is not None
    assert res.confidence.verification_status == "PASSED"
    trace = store.list_traces()[0]
    assert trace.escalated is True
    assert trace.initial_route == "LIGHTWEIGHT"
    assert trace.final_route == "RETRIEVAL"


def test_escalation_limit_is_one_per_query() -> None:
    failed_ver = json.dumps(
        {
            "is_accurate": False,
            "completeness_ok": False,
            "issues": ["Still incomplete"],
            "summary": "Needs more detail.",
        }
    )
    engine, _ = _make_engine_for_confidence(
        classification="EASY",
        answers=["Short", "Still short"],
        verifier_json_responses=[failed_ver, failed_ver],
        threshold=95,
    )

    res = engine.route_and_execute("What is the capital of France?")
    # Escalated once from LIGHTWEIGHT -> RETRIEVAL, did NOT escalate a second time to ADVANCED_REASONING
    assert res.escalated is True
    assert res.initial_route == "LIGHTWEIGHT"
    assert res.final_route == "RETRIEVAL"


def test_hard_route_cannot_escalate_further() -> None:
    failed_ver = json.dumps(
        {
            "is_accurate": False,
            "completeness_ok": False,
            "issues": ["Complex"],
            "summary": "Partial answer.",
        }
    )
    engine, _ = _make_engine_for_confidence(
        classification="HARD",
        answers=["Detailed attempt"],
        verifier_json_responses=[failed_ver],
        threshold=95,
    )

    res = engine.route_and_execute("Design a distributed database.")
    assert res.escalated is False
    assert res.initial_route == "ADVANCED_REASONING"
    assert res.final_route == "ADVANCED_REASONING"


def test_verifier_timeout_handled_gracefully() -> None:
    engine, store = _make_engine_for_confidence(
        classification="EASY",
        answers=["Paris is the capital of France."],
        verifier_side_effect=GeminiTimeoutError("Verifier timed out"),
        threshold=65,
    )

    res = engine.route_and_execute("What is the capital of France?")
    assert res.status == "SUCCESS"
    assert res.confidence.verification_status == "ERROR"
    assert store.list_traces()[0].verification_status == "ERROR"
