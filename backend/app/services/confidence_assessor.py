import re
from typing import List

from app.schemas.routing import (
    ConfidenceAssessment,
    ConfidenceLevel,
    RetrievedDocument,
    RouteType,
    VerificationStatus,
)
from app.services.answer_verifier import AnswerVerifierService

_TOKEN_RE = re.compile(r"[a-z0-9]{3,}")


def _token_set(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


class ConfidenceAssessorService:
    """Evaluates generated answers using observable signals and optional verification."""

    def __init__(self, verifier: AnswerVerifierService) -> None:
        self._verifier = verifier

    @staticmethod
    def _classify_level(score: int) -> ConfidenceLevel:
        if score >= 75:
            return "HIGH"
        if score >= 50:
            return "MEDIUM"
        return "LOW"

    def assess(
        self,
        *,
        query: str,
        answer: str,
        route: RouteType,
        retrieved_docs: List[RetrievedDocument],
        run_verification: bool = True,
    ) -> ConfidenceAssessment:
        signals: List[str] = []
        score = 50  # neutral baseline

        # 1. Answer completeness signal
        word_count = len(answer.split())
        if word_count == 0:
            score -= 40
            signals.append("Empty answer generated")
        elif route == "LIGHTWEIGHT" and word_count >= 1:
            score += 20
            signals.append(f"Concise direct answer ({word_count} words)")
        elif word_count >= 25:
            score += 18
            signals.append(f"Substantive answer length ({word_count} words)")
        elif word_count >= 8:
            score += 8
            signals.append(f"Moderate answer length ({word_count} words)")
        else:
            score -= 10
            signals.append(f"Brief answer for {route} route ({word_count} words)")

        # 2. Query-answer lexical alignment (evidence of addressing the prompt)
        query_terms = _token_set(query)
        answer_terms = _token_set(answer)
        if query_terms:
            overlap_ratio = len(query_terms & answer_terms) / len(query_terms)
            if overlap_ratio >= 0.4:
                score += 12
                signals.append(f"High query term coverage ({overlap_ratio:.0%})")
            elif overlap_ratio >= 0.15:
                score += 5
                signals.append(f"Moderate query term coverage ({overlap_ratio:.0%})")
            else:
                score -= 8
                signals.append(f"Low query term coverage ({overlap_ratio:.0%})")

        # 3. Retrieval relevance & evidence coverage (for RETRIEVAL route)
        if route == "RETRIEVAL":
            if retrieved_docs:
                top_score = max(d.score for d in retrieved_docs)
                if top_score >= 0.12:
                    score += 12
                    signals.append(
                        f"Strong retrieval match ({len(retrieved_docs)} docs, top={top_score:.2f})"
                    )
                else:
                    score += 5
                    signals.append(
                        f"Weak retrieval match ({len(retrieved_docs)} docs, top={top_score:.2f})"
                    )
            else:
                score -= 12
                signals.append("No local knowledge base documents matched")

        # 4. Independent verification step
        verification_status: VerificationStatus = "SKIPPED"
        if run_verification:
            snippets = [d.snippet for d in retrieved_docs] if retrieved_docs else None
            ver_result = self._verifier.verify(query, answer, snippets)
            verification_status = ver_result.status
            if ver_result.status == "PASSED":
                score += 15
                signals.append("Independent verification passed")
            elif ver_result.status == "FAILED":
                score -= 25
                signals.append(f"Independent verification failed: {ver_result.summary}")
            else:
                signals.append("Independent verification unavailable (graceful fallback)")

        bounded_score = max(0, min(100, score))
        return ConfidenceAssessment(
            confidence_score=bounded_score,
            confidence_level=self._classify_level(bounded_score),
            supporting_signals=signals,
            verification_status=verification_status,
        )
