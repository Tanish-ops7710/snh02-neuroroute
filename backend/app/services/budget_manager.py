from dataclasses import dataclass
import time
from typing import Dict, Literal, Optional

TerminationReason = Literal[
    "CONFIDENCE_REACHED",
    "MAX_ESCALATIONS",
    "BUDGET_EXHAUSTED",
    "TIME_LIMIT",
    "COST_LIMIT",
    "ERROR",
]


@dataclass(frozen=True)
class ModelPricing:
    """Estimated USD per 1M tokens (not actual billed cost)."""

    input_per_1m_usd: float
    output_per_1m_usd: float


# Configurable reference pricing table (source: Gemini public tier estimates, v2026-q4)
DEFAULT_MODEL_PRICING: Dict[str, ModelPricing] = {
    "gemini-3.5-flash-lite": ModelPricing(input_per_1m_usd=0.075, output_per_1m_usd=0.30),
    "gemini-2.5-flash-lite": ModelPricing(input_per_1m_usd=0.075, output_per_1m_usd=0.30),
    "gemini-2.5-flash": ModelPricing(input_per_1m_usd=0.15, output_per_1m_usd=0.60),
    "gemini-3.8-flash": ModelPricing(input_per_1m_usd=0.15, output_per_1m_usd=0.60),
}


def estimate_cost_usd(
    model: str,
    prompt_tokens: Optional[int],
    completion_tokens: Optional[int],
    pricing_table: Optional[Dict[str, ModelPricing]] = None,
) -> Optional[float]:
    """Calculate estimated USD cost if model pricing and token counts are known."""
    if prompt_tokens is None and completion_tokens is None:
        return None
    table = pricing_table if pricing_table is not None else DEFAULT_MODEL_PRICING
    pricing = table.get(model)
    if pricing is None:
        return None

    in_tok = prompt_tokens or 0
    out_tok = completion_tokens or 0
    cost = (in_tok / 1_000_000) * pricing.input_per_1m_usd + (
        out_tok / 1_000_000
    ) * pricing.output_per_1m_usd
    return round(cost, 8)


@dataclass
class BudgetLimits:
    max_input_tokens: int = 8000
    max_output_tokens: int = 4096
    max_total_tokens: int = 12000
    max_execution_time_ms: float = 30000.0
    max_estimated_cost_usd: float = 0.05


class BudgetTracker:
    """Tracks cumulative token, time, and estimated cost usage per request."""

    def __init__(
        self,
        limits: BudgetLimits,
        pricing_table: Optional[Dict[str, ModelPricing]] = None,
        pricing_version: str = "gemini-public-2026-q4",
    ) -> None:
        self.limits = limits
        self._pricing_table = (
            pricing_table if pricing_table is not None else DEFAULT_MODEL_PRICING
        )
        self.pricing_version = pricing_version
        self._start_time = time.perf_counter()
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.estimated_cost_usd: Optional[float] = 0.0
        self._has_unknown_cost = False

    def elapsed_ms(self) -> float:
        return round((time.perf_counter() - self._start_time) * 1000, 2)

    def record_usage(
        self,
        model: str,
        prompt_tokens: Optional[int],
        completion_tokens: Optional[int],
        total_tokens: Optional[int],
    ) -> None:
        if prompt_tokens is not None:
            self.input_tokens += prompt_tokens
        if completion_tokens is not None:
            self.output_tokens += completion_tokens
        if total_tokens is not None:
            self.total_tokens += total_tokens
        elif prompt_tokens is not None or completion_tokens is not None:
            self.total_tokens += (prompt_tokens or 0) + (completion_tokens or 0)

        step_cost = estimate_cost_usd(
            model, prompt_tokens, completion_tokens, self._pricing_table
        )
        if step_cost is None:
            if prompt_tokens is not None or completion_tokens is not None:
                self._has_unknown_cost = True
        elif self.estimated_cost_usd is not None:
            self.estimated_cost_usd = round(self.estimated_cost_usd + step_cost, 8)

    def check_can_execute(
        self,
        estimated_input_tokens: int = 0,
        estimated_output_tokens: int = 0,
        model: Optional[str] = None,
    ) -> Optional[TerminationReason]:
        """Return a TerminationReason if executing the next step would exceed a limit."""
        if self.elapsed_ms() >= self.limits.max_execution_time_ms:
            return "TIME_LIMIT"

        if (
            self.input_tokens + estimated_input_tokens > self.limits.max_input_tokens
            or self.output_tokens + estimated_output_tokens > self.limits.max_output_tokens
            or self.total_tokens + estimated_input_tokens + estimated_output_tokens
            > self.limits.max_total_tokens
        ):
            return "BUDGET_EXHAUSTED"

        if self._has_unknown_cost:
            return "COST_LIMIT"

        projected_step_cost = 0.0
        if model is not None and (estimated_input_tokens > 0 or estimated_output_tokens > 0):
            est = estimate_cost_usd(
                model,
                estimated_input_tokens,
                estimated_output_tokens,
                self._pricing_table,
            )
            if est is None:
                return "COST_LIMIT"
            projected_step_cost = est

        current_cost = self.estimated_cost_usd or 0.0
        if current_cost + projected_step_cost > self.limits.max_estimated_cost_usd:
            return "COST_LIMIT"

        return None
