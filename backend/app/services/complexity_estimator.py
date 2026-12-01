import json
from pydantic import ValidationError

from app.schemas.complexity import (
    ComplexityAnalysisResponse,
    ComplexityAnalysisResult,
)
from app.services.gemini_client import (
    GeminiMalformedResponseError,
    GeminiService,
)

COMPLEXITY_SYSTEM_INSTRUCTION = """You are NeuroRoute's query complexity estimator.
Analyze the user's query and classify its computational and reasoning complexity.

Classification rubric:
- EASY (score 0-33, recommended_tier LOW_COST_FAST): Simple factual lookup, basic formatting, short translation, or single-step direct questions.
- MEDIUM (score 34-66, recommended_tier BALANCED): Multi-step reasoning, moderate code generation/debugging, structured summarization, or domain synthesis.
- HARD (score 67-100, recommended_tier HIGH_CAPABILITY): Deep architectural design, complex multi-constraint problem solving, advanced math/proofs, or multi-file/system-level analysis.

Return valid JSON matching the requested schema. Keep reasoning concise and specific."""


class ComplexityEstimatorService:
    """Estimates query complexity using Gemini structured output."""

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def estimate(self, query: str) -> ComplexityAnalysisResponse:
        """Analyze a user query and return a validated complexity assessment."""
        raw_json = self._gemini.generate_structured(
            prompt=f"Analyze the complexity of this user query:\n\n{query}",
            response_schema=ComplexityAnalysisResult,
            system_instruction=COMPLEXITY_SYSTEM_INSTRUCTION,
        )

        try:
            payload = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise GeminiMalformedResponseError(
                "Gemini returned invalid JSON for complexity analysis."
            ) from exc

        try:
            validated = ComplexityAnalysisResult.model_validate(payload)
        except ValidationError as exc:
            raise GeminiMalformedResponseError(
                f"Gemini response failed schema validation: {exc.errors()}"
            ) from exc

        return ComplexityAnalysisResponse(
            **validated.model_dump(),
            model=self._gemini.model_name,
        )
