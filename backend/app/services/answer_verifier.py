import json
from dataclasses import dataclass
from typing import List
from pydantic import BaseModel, Field, ValidationError

from app.schemas.routing import VerificationStatus
from app.services.gemini_client import GeminiService, GeminiServiceError


class VerificationPayload(BaseModel):
    """Structured output from the independent answer verifier."""

    is_accurate: bool
    completeness_ok: bool
    issues: List[str] = Field(default_factory=list)
    summary: str = Field(..., min_length=1)


@dataclass
class VerificationResult:
    status: VerificationStatus
    summary: str
    issues: List[str]


VERIFIER_SYSTEM_INSTRUCTION = """You are NeuroRoute's independent answer verifier.
Evaluate whether the generated answer is accurate, complete, and directly addresses the user query.
If retrieval context was provided, check that the answer does not contradict it.
Return valid JSON matching the requested schema."""


class AnswerVerifierService:
    """Runs an independent Gemini verification check on generated answers."""

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def verify(
        self, query: str, answer: str, context_snippets: List[str] | None = None
    ) -> VerificationResult:
        context_block = (
            "\n\n".join(context_snippets)
            if context_snippets
            else "No external retrieval context was used."
        )
        prompt = (
            f"User Query:\n{query}\n\n"
            f"Context:\n{context_block}\n\n"
            f"Generated Answer:\n{answer}"
        )

        try:
            raw_json = self._gemini.generate_structured(
                prompt=prompt,
                response_schema=VerificationPayload,
                system_instruction=VERIFIER_SYSTEM_INSTRUCTION,
            )
            payload = json.loads(raw_json)
            validated = VerificationPayload.model_validate(payload)
        except (GeminiServiceError, json.JSONDecodeError, ValidationError) as exc:
            return VerificationResult(
                status="ERROR",
                summary=f"Verification unavailable: {exc}",
                issues=[],
            )

        if validated.is_accurate and validated.completeness_ok:
            return VerificationResult(
                status="PASSED",
                summary=validated.summary,
                issues=validated.issues,
            )

        return VerificationResult(
            status="FAILED",
            summary=validated.summary,
            issues=validated.issues,
        )
