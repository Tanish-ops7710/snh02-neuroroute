import ast
from datetime import datetime, timezone
import operator
import re
import time
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple
import httpx
from pydantic import BaseModel

ToolStatus = Literal["SUCCESS", "FAILED", "SKIPPED"]


class ToolExecutionRecord(BaseModel):
    """Recorded metadata for a single external tool invocation."""

    tool_name: str
    input_summary: str
    output_summary: str = ""
    status: ToolStatus
    latency_ms: float = 0.0
    error_message: Optional[str] = None


_SAFE_BIN_OPS: Dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_SAFE_UNARY_OPS: Dict[type, Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ISO_DATE_RE = re.compile(r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b")
_MATH_EXPR_RE = re.compile(r"(\d+(?:\.\d+)?(?:\s*[\+\-\*\/\%]\s*\d+(?:\.\d+)?)+)")
_DATETIME_RE = re.compile(r"\b(date|time|today|now|day of week|utc|timestamp)\b", re.I)
_SEARCH_RE = re.compile(r"\b(search|latest|current|news|lookup|web)\b", re.I)


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BIN_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large")
        return _SAFE_BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY_OPS:
        return _SAFE_UNARY_OPS[type(node.op)](_eval_ast_node(node.operand))
    raise ValueError(f"Unsupported or unsafe expression element: {type(node).__name__}")


def run_calculator(expr: str) -> str:
    """Safely evaluate a basic arithmetic expression using AST."""
    clean = expr.strip()
    if not clean or len(clean) > 120:
        raise ValueError("Invalid calculator expression length.")
    tree = ast.parse(clean, mode="eval")
    result = _eval_ast_node(tree)
    if result.is_integer():
        return str(int(result))
    return str(round(result, 6))


def run_datetime_lookup(_: str) -> str:
    """Return current UTC date, time, day of week, and ISO timestamp."""
    now = datetime.now(timezone.utc)
    return (
        f"UTC: {now.isoformat()} | Date: {now.strftime('%Y-%m-%d')} | "
        f"Day: {now.strftime('%A')}"
    )


def run_web_search(query: str, timeout_s: float = 5.0) -> str:
    """Perform a safe DuckDuckGo Instant Answer API lookup with strict timeout."""
    clean = query.strip()
    if not clean or len(clean) > 300:
        raise ValueError("Invalid search query.")
    resp = httpx.get(
        "https://api.duckduckgo.com/",
        params={"q": clean, "format": "json", "no_html": "1", "skip_disambig": "1"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    data: Dict[str, Any] = resp.json()
    abstract = str(data.get("AbstractText") or "").strip()
    heading = str(data.get("Heading") or "").strip()
    if abstract:
        return f"{heading}: {abstract}" if heading else abstract
    return "No instant-answer summary returned for this query."


class ToolRegistry:
    """Safe registry for selecting and executing validated external tools."""

    def __init__(self, timeout_s: float = 5.0) -> None:
        self._timeout_s = timeout_s
        self._tools: Dict[str, Callable[[str], str]] = {
            "calculator": run_calculator,
            "datetime_lookup": run_datetime_lookup,
            "web_search": lambda q: run_web_search(q, timeout_s=self._timeout_s),
        }

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    @staticmethod
    def select_tools(query: str) -> List[Tuple[str, str]]:
        """Select relevant tools and their extracted inputs based on query."""
        selected: List[Tuple[str, str]] = []
        query_without_dates = _ISO_DATE_RE.sub(" ", query)
        math_match = _MATH_EXPR_RE.search(query_without_dates)
        if math_match:
            selected.append(("calculator", math_match.group(1)))
        if _DATETIME_RE.search(query):
            selected.append(("datetime_lookup", "current_utc"))
        if _SEARCH_RE.search(query):
            selected.append(("web_search", query[:200]))
        return selected

    def execute_tool(self, tool_name: str, raw_input: str) -> ToolExecutionRecord:
        """Validate and execute a registered tool safely."""
        if tool_name not in self._tools:
            return ToolExecutionRecord(
                tool_name=tool_name,
                input_summary=raw_input[:80],
                status="FAILED",
                error_message=f"Unknown or unregistered tool: {tool_name}",
            )

        t0 = time.perf_counter()
        try:
            output = self._tools[tool_name](raw_input)
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            return ToolExecutionRecord(
                tool_name=tool_name,
                input_summary=raw_input[:80],
                output_summary=output[:240],
                status="SUCCESS",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            return ToolExecutionRecord(
                tool_name=tool_name,
                input_summary=raw_input[:80],
                status="FAILED",
                latency_ms=latency_ms,
                error_message=str(exc),
            )
