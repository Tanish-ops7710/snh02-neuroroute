import json
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api.v1.routing import get_routing_engine
from app.main import app
from app.schemas.complexity import ComplexityAnalysisResponse
from app.schemas.routing import BudgetConfigSchema
from app.services.answer_verifier import AnswerVerifierService
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.confidence_assessor import ConfidenceAssessorService
from app.services.gemini_client import GeminiAPIError, GeminiService, GeminiTextResult
from app.services.knowledge_base import LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore


def _make_multimodal_engine(fail_multimodal: bool = False) -> tuple[RoutingEngine, TraceStore]:
    mock_gemini = MagicMock(spec=GeminiService)
    mock_gemini.model_name = "gemini-3.5-flash-lite"
    mock_gemini.fast_model_name = "gemini-3.5-flash-lite"
    if fail_multimodal:
        mock_gemini.generate_multimodal.side_effect = GeminiAPIError("Upstream error")
    else:
        mock_gemini.generate_multimodal.return_value = GeminiTextResult(
            text="The image shows a network topology diagram.",
            model="gemini-3.5-flash-lite",
            prompt_tokens=100,
            completion_tokens=25,
            total_tokens=125,
        )
        mock_gemini.generate_text.return_value = GeminiTextResult(
            text="The image shows a network topology diagram.",
            model="gemini-3.5-flash-lite",
            prompt_tokens=100,
            completion_tokens=25,
            total_tokens=125,
        )
    mock_gemini.generate_structured.return_value = json.dumps(
        {"is_accurate": True, "completeness_ok": True, "issues": [], "summary": "OK"}
    )

    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.return_value = ComplexityAnalysisResponse(
        complexity_score=40,
        classification="MEDIUM",
        reasoning="Multimodal analysis",
        detected_factors=["image_input"],
        recommended_tier="BALANCED",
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
    return engine, store


def test_image_processing_executes_vision_node_and_persists() -> None:
    engine, store = _make_multimodal_engine()
    res = engine.route_and_execute(
        "Describe this diagram",
        media_bytes=b"\x89PNG\r\n\x1a\nfake-png",
        media_mime_type="image/png",
        media_filename="diagram.png",
    )
    assert res.modality == "image"
    assert res.media_filename == "diagram.png"
    assert res.execution_graph is not None
    assert "vision_processing" in res.execution_graph.executed_nodes
    assert store.list_traces()[0].modality == "image"


def test_audio_processing_executes_audio_node() -> None:
    engine, store = _make_multimodal_engine()
    res = engine.route_and_execute(
        "Summarize this audio clip",
        media_bytes=b"RIFFfakewav",
        media_mime_type="audio/wav",
        media_filename="clip.wav",
    )
    assert res.modality == "audio"
    assert res.execution_graph is not None
    assert "audio_processing" in res.execution_graph.executed_nodes
    assert store.list_traces()[0].media_filename == "clip.wav"


def test_multimodal_respects_budget_limits() -> None:
    engine, _ = _make_multimodal_engine()
    res = engine.route_and_execute(
        "Describe this image",
        budget=BudgetConfigSchema(max_input_tokens=1),
        media_bytes=b"\x89PNG\r\n\x1a\nfake-png",
        media_mime_type="image/png",
        media_filename="diagram.png",
    )
    assert res.termination_reason == "BUDGET_EXHAUSTED"


def test_multimodal_endpoint_rejects_unsupported_mime_and_empty_file() -> None:
    engine, _ = _make_multimodal_engine()
    app.dependency_overrides[get_routing_engine] = lambda: engine
    try:
        client = TestClient(app)
        bad_type = client.post(
            "/api/v1/route-multimodal",
            data={"query": "Analyze this"},
            files={"file": ("script.exe", b"MZ", "application/x-msdownload")},
        )
        assert bad_type.status_code == 415

        empty_file = client.post(
            "/api/v1/route-multimodal",
            data={"query": "Analyze this"},
            files={"file": ("empty.png", b"", "image/png")},
        )
        assert empty_file.status_code == 400
    finally:
        app.dependency_overrides.clear()
