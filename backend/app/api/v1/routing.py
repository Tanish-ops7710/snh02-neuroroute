from functools import lru_cache
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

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
    return TraceStore(
        db_path=settings.DATABASE_PATH,
        database_url=settings.DATABASE_URL,
    )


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
        return engine.route_and_execute(payload.query, budget=payload.budget)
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


ALLOWED_MEDIA_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/ogg",
    "audio/webm",
    "audio/mp4",
}
MAX_MEDIA_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post(
    "/route-multimodal",
    response_model=RouteQueryResponse,
    status_code=status.HTTP_200_OK,
)
async def route_multimodal_query(
    query: str = Form(...),
    file: Optional[UploadFile] = File(default=None),
    engine: RoutingEngine = Depends(get_routing_engine),
) -> RouteQueryResponse:
    """Route a text or multimodal (image/audio) query with file validation."""
    clean_query = query.strip()
    if not clean_query:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Query must not be empty or whitespace only.",
        )

    media_bytes: Optional[bytes] = None
    media_mime_type: Optional[str] = None
    media_filename: Optional[str] = None

    if file is not None:
        media_mime_type = (file.content_type or "").lower()
        if media_mime_type not in ALLOWED_MEDIA_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Unsupported media type: {media_mime_type or 'unknown'}",
            )
        media_bytes = await file.read()
        if len(media_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded media file is empty.",
            )
        if len(media_bytes) > MAX_MEDIA_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Uploaded media file exceeds 10 MB limit.",
            )
        media_filename = file.filename

    try:
        return engine.route_and_execute(
            clean_query,
            media_bytes=media_bytes,
            media_mime_type=media_mime_type,
            media_filename=media_filename,
        )
    except GeminiConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except GeminiTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)
        ) from exc
    except (GeminiMalformedResponseError, GeminiAPIError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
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
