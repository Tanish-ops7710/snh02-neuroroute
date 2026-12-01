from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.complexity import (
    ComplexityAnalysisRequest,
    ComplexityAnalysisResponse,
)
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.gemini_client import (
    GeminiAPIError,
    GeminiConfigurationError,
    GeminiMalformedResponseError,
    GeminiService,
    GeminiTimeoutError,
)

router = APIRouter(tags=["complexity"])


def get_complexity_estimator() -> ComplexityEstimatorService:
    """Dependency provider for ComplexityEstimatorService."""
    return ComplexityEstimatorService(GeminiService())


@router.post(
    "/analyze-complexity",
    response_model=ComplexityAnalysisResponse,
    status_code=status.HTTP_200_OK,
)
async def analyze_complexity(
    payload: ComplexityAnalysisRequest,
    estimator: ComplexityEstimatorService = Depends(get_complexity_estimator),
) -> ComplexityAnalysisResponse:
    """Analyze a user query's complexity using Gemini."""
    try:
        return estimator.estimate(payload.query)
    except GeminiConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GeminiTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except GeminiMalformedResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except GeminiAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
