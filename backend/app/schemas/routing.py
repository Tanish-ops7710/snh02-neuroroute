from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.complexity import ComplexityAnalysisResult
from app.schemas.graph import ExecutionGraph
from app.services.budget_manager import TerminationReason
from app.services.tool_registry import ToolExecutionRecord

RouteType = Literal["LIGHTWEIGHT", "RETRIEVAL", "ADVANCED_REASONING"]
ExecutionStatus = Literal["SUCCESS", "ERROR"]
ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW"]
VerificationStatus = Literal["PASSED", "FAILED", "SKIPPED", "ERROR"]


class BudgetConfigSchema(BaseModel):
    """Optional per-request compute budget overrides."""

    max_input_tokens: Optional[int] = Field(default=None, ge=1)
    max_output_tokens: Optional[int] = Field(default=None, ge=1)
    max_total_tokens: Optional[int] = Field(default=None, ge=1)
    max_execution_time_ms: Optional[float] = Field(default=None, gt=0)
    max_estimated_cost_usd: Optional[float] = Field(default=None, ge=0)


class BudgetSummarySchema(BaseModel):
    """Configured limits, actual usage, remaining budget, and estimated cost."""

    max_input_tokens: int
    max_output_tokens: int
    max_total_tokens: int
    max_execution_time_ms: float
    max_estimated_cost_usd: float
    used_input_tokens: int
    used_output_tokens: int
    used_total_tokens: int
    remaining_total_tokens: int
    elapsed_ms: float
    estimated_cost_usd: Optional[float] = None
    pricing_version: str
    termination_reason: TerminationReason


class RouteQueryRequest(BaseModel):
    """Request payload for POST /api/v1/route-query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=8000,
        description="User query to classify and route.",
    )
    budget: Optional[BudgetConfigSchema] = None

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
    execution_graph: Optional[ExecutionGraph] = None
    tool_executions: List[ToolExecutionRecord] = Field(default_factory=list)
    modality: str = "text"
    media_filename: Optional[str] = None
    retrieved_documents: List[RetrievedDocument] = Field(default_factory=list)
    latency_ms: float
    token_usage: Optional[TokenUsage] = None
    estimated_cost_usd: Optional[float] = None
    termination_reason: Optional[TerminationReason] = None
    budget_summary: Optional[BudgetSummarySchema] = None
    modality: str = "text"
    media_filename: Optional[str] = None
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
    estimated_cost_usd: Optional[float] = None
    termination_reason: Optional[TerminationReason] = None
    budget_summary: Optional[BudgetSummarySchema] = None
    execution_graph: Optional[ExecutionGraph] = None
    tool_executions: List[ToolExecutionRecord] = Field(default_factory=list)
    modality: str = "text"
    media_filename: Optional[str] = None
