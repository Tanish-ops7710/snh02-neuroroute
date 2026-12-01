from typing import List, Literal, Optional
from pydantic import BaseModel, Field

NodeType = Literal[
    "MODALITY_DETECTION",
    "COMPLEXITY_ANALYSIS",
    "RETRIEVAL",
    "TOOL_EXECUTION",
    "VISION_PROCESSING",
    "AUDIO_PROCESSING",
    "MODEL_INFERENCE",
    "VERIFICATION",
    "ESCALATION",
    "TERMINATION",
]

NodeStatus = Literal["PENDING", "EXECUTED", "SKIPPED", "FAILED"]


class ExecutionNode(BaseModel):
    """A single computational node in a per-query execution graph."""

    id: str
    type: NodeType
    label: str
    depends_on: List[str] = Field(default_factory=list)
    condition: Optional[str] = None
    status: NodeStatus = "PENDING"
    latency_ms: Optional[float] = None
    skip_reason: Optional[str] = None
    output_summary: Optional[str] = None
    error_message: Optional[str] = None


class ExecutionEdge(BaseModel):
    """Directed dependency edge between two execution nodes."""

    source: str
    target: str
    condition: Optional[str] = None


class ExecutionGraph(BaseModel):
    """Dynamically constructed per-query computational execution graph."""

    graph_id: str
    nodes: List[ExecutionNode] = Field(default_factory=list)
    edges: List[ExecutionEdge] = Field(default_factory=list)
    planned_nodes: List[str] = Field(default_factory=list)
    executed_nodes: List[str] = Field(default_factory=list)
    skipped_nodes: List[str] = Field(default_factory=list)
    execution_order: List[str] = Field(default_factory=list)
    termination_reason: str = "Completed"
