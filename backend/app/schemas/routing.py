from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.complexity import ComplexityAnalysisResult

RouteType = Literal["LIGHTWEIGHT", "RETRIEVAL", "ADVANCED_REASONING"]
ExecutionStatus = Literal["SUCCESS", "ERROR"]
ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW"]
VerificationStatus = Literal["PASSED", "FAILED", "SKIPPED", "ERROR"]


class RouteQueryRequest(BaseModel):
    """Request payload for POST /api/v1/route-query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=8000,
        description="User query to classify and route.",
    )

    @field_validator("query")
    @classmethod
    def validate_non_blank_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Query must not be empty or whitespace only.")
        return stripped


class TokenUsage(BaseModel):
    """Token usage reported by Gemini when available."""

    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class RetrievedDocument(BaseModel):
    """A document chunk retrieved from the local knowledge base."""

    id: str
    title: str
    score: float
    snippet: str


class ConfidenceAssessment(BaseModel):
    """Confidence and verification assessment for a generated answer."""

    confidence_score: int = Field(..., ge=0, le=100)
    confidence_level: ConfidenceLevel
    supporting_signals: List[str] = Field(default_factory=list)
    verification_status: VerificationStatus


class RouteQueryResponse(BaseModel):
    """Response payload for POST /api/v1/route-query."""

    trace_id: int
    query: str
    answer: str
    selected_route: RouteType
    initial_route: RouteType
    final_route: RouteType
    escalated: bool = False
    escalation_reason: Optional[str] = None
    model: str
    complexity: ComplexityAnalysisResult
    confidence: ConfidenceAssessment
    retrieved_documents: List[RetrievedDocument] = Field(default_factory=list)
    latency_ms: float
    token_usage: Optional[TokenUsage] = None
    status: ExecutionStatus
    timestamp: str


class ExecutionTraceRecord(BaseModel):
    """Persisted execution trace record."""

    id: int
    query: str
    complexity_score: int
    classification: str
    selected_route: RouteType
    initial_route: Optional[RouteType] = None
    final_route: Optional[RouteType] = None
    escalated: bool = False
    escalation_reason: Optional[str] = None
    confidence_score: Optional[int] = None
    verification_status: Optional[VerificationStatus] = None
    model: str
    latency_ms: float
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    timestamp: str
    status: ExecutionStatus
    error_message: Optional[str] = None
