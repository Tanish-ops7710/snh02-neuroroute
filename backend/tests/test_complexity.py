import asyncio
import json
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.complexity import analyze_complexity
from app.schemas.complexity import ComplexityAnalysisRequest
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.gemini_client import (
    GeminiAPIError,
    GeminiConfigurationError,
    GeminiMalformedResponseError,
    GeminiService,
    GeminiTimeoutError,
)


def _make_mock_gemini(raw_json: str, model_name: str = "gemini-2.5-flash") -> GeminiService:
    mock_service = MagicMock(spec=GeminiService)
    mock_service.model_name = model_name
    mock_service.generate_structured.return_value = raw_json
    return mock_service


def test_complexity_estimator_parses_valid_response() -> None:
    payload = {
        "complexity_score": 82,
        "classification": "HARD",
        "reasoning": "Requires distributed systems architecture and trade-off analysis.",
        "detected_factors": ["Multi-step architecture", "Consistency trade-offs"],
        "recommended_tier": "HIGH_CAPABILITY",
    }
    estimator = ComplexityEstimatorService(_make_mock_gemini(json.dumps(payload)))
    result = estimator.estimate("Design a multi-region active-active database.")

    assert result.complexity_score == 82
    assert result.classification == "HARD"
    assert result.recommended_tier == "HIGH_CAPABILITY"
    assert result.model == "gemini-2.5-flash"
    assert len(result.detected_factors) == 2


def test_complexity_estimator_rejects_malformed_json() -> None:
    estimator = ComplexityEstimatorService(_make_mock_gemini("not valid json {"))
    with pytest.raises(GeminiMalformedResponseError):
        estimator.estimate("What is 2+2?")


def test_complexity_estimator_rejects_invalid_schema() -> None:
    bad_payload = {
        "complexity_score": 150,  # out of 0-100 range
        "classification": "EASY",
        "reasoning": "Simple math.",
        "detected_factors": [],
        "recommended_tier": "LOW_COST_FAST",
    }
    estimator = ComplexityEstimatorService(_make_mock_gemini(json.dumps(bad_payload)))
    with pytest.raises(GeminiMalformedResponseError):
        estimator.estimate("What is 2+2?")


def test_request_validation_rejects_blank_query() -> None:
    with pytest.raises(ValidationError):
        ComplexityAnalysisRequest(query="   ")


def test_endpoint_returns_analysis_with_mocked_estimator() -> None:
    payload = {
        "complexity_score": 15,
        "classification": "EASY",
        "reasoning": "Single-step factual lookup.",
        "detected_factors": ["Direct factual query"],
        "recommended_tier": "LOW_COST_FAST",
    }
    estimator = ComplexityEstimatorService(_make_mock_gemini(json.dumps(payload)))
    request = ComplexityAnalysisRequest(query="What is the capital of France?")

    response = asyncio.run(analyze_complexity(request, estimator=estimator))
    assert response.classification == "EASY"
    assert response.complexity_score == 15


@pytest.mark.parametrize(
    ("exc", "expected_status"),
    [
        (GeminiConfigurationError("missing key"), 503),
        (GeminiTimeoutError("timed out"), 504),
        (GeminiMalformedResponseError("bad json"), 502),
        (GeminiAPIError("upstream error"), 502),
    ],
)
def test_endpoint_maps_gemini_errors_to_http_status(
    exc: Exception, expected_status: int
) -> None:
    mock_estimator = MagicMock(spec=ComplexityEstimatorService)
    mock_estimator.estimate.side_effect = exc
    request = ComplexityAnalysisRequest(query="Explain quantum entanglement.")

    with pytest.raises(HTTPException) as http_exc:
        asyncio.run(analyze_complexity(request, estimator=mock_estimator))
    assert http_exc.value.status_code == expected_status
