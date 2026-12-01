from functools import lru_cache
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import get_settings
from app.schemas.routing import (
    ExecutionTraceRecord,
    RouteQueryRequest,
    RouteQueryResponse,
)
from app.services.complexity_estimator import ComplexityEstimatorService
from app.services.gemini_client import (
    GeminiAPIError,
    GeminiConfigurationError,
    GeminiMalformedResponseError,
    GeminiService,
    GeminiTimeoutError,
)
from app.services.knowledge_base import LocalKnowledgeBase
from app.services.routing_engine import RoutingEngine
from app.services.trace_store import TraceStore

router = APIRouter(tags=["routing"])


@lru_cache
def get_trace_store() -> TraceStore:
    settings = get_settings()
    return TraceStore(db_path=settings.DATABASE_PATH)


@lru_cache
def get_knowledge_base() -> LocalKnowledgeBase:
    return LocalKnowledgeBase()


def get_routing_engine(
    trace_store: TraceStore = Depends(get_trace_store),
    kb: LocalKnowledgeBase = Depends(get_knowledge_base),
) -> RoutingEngine:
    settings = get_settings()
    gemini = GeminiService()
    estimator = ComplexityEstimatorService(gemini)
    return RoutingEngine(
        gemini_service=gemini,
        estimator=estimator,
        knowledge_base=kb,
        trace_store=trace_store,
        escalation_threshold=settings.CONFIDENCE_ESCALATION_THRESHOLD,
    )


@router.post(
    "/route-query",
    response_model=RouteQueryResponse,
    status_code=status.HTTP_200_OK,
)
async def route_query(
    payload: RouteQueryRequest,
    engine: RoutingEngine = Depends(get_routing_engine),
) -> RouteQueryResponse:
    """Classify a query, route it to the appropriate execution path, and record trace."""
    try:
        return engine.route_and_execute(payload.query)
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


@router.get(
    "/traces",
    response_model=List[ExecutionTraceRecord],
    status_code=status.HTTP_200_OK,
)
async def list_traces(
    limit: int = Query(default=50, ge=1, le=200),
    trace_store: TraceStore = Depends(get_trace_store),
) -> List[ExecutionTraceRecord]:
    """Return persisted routing execution traces ordered newest-first."""
    return trace_store.list_traces(limit=limit)
