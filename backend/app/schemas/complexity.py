from typing import List, Literal
from pydantic import BaseModel, Field, field_validator

ComplexityClassification = Literal["EASY", "MEDIUM", "HARD"]
ComputationalTier = Literal["LOW_COST_FAST", "BALANCED", "HIGH_CAPABILITY"]


class ComplexityAnalysisRequest(BaseModel):
    """Request payload for query complexity analysis."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=8000,
        description="User query to analyze for inference complexity.",
    )

    @field_validator("query")
    @classmethod
    def validate_non_blank_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Query must not be empty or whitespace only.")
        return stripped


class ComplexityAnalysisResult(BaseModel):
    """Structured complexity estimation output."""

    complexity_score: int = Field(..., ge=0, le=100)
    classification: ComplexityClassification
    reasoning: str = Field(..., min_length=1)
    detected_factors: List[str] = Field(default_factory=list)
    recommended_tier: ComputationalTier


class ComplexityAnalysisResponse(ComplexityAnalysisResult):
    """API response for POST /api/v1/analyze-complexity."""

    model: str
