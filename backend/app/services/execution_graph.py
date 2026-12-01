import time
import uuid
from typing import Callable, Dict, List, Optional

from app.schemas.complexity import ComplexityAnalysisResult
from app.schemas.graph import ExecutionEdge, ExecutionGraph, ExecutionNode


class DynamicExecutionPlanner:
    """Dynamically constructs a per-query execution graph with real dependencies."""

    @staticmethod
    def build_graph(
        query: str,
        complexity: ComplexityAnalysisResult,
        needs_retrieval: bool,
        needs_verification: bool,
        selected_tools: Optional[List[str]] = None,
        modality: str = "text",
    ) -> ExecutionGraph:
        graph_id = str(uuid.uuid4())[:8]
        nodes: List[ExecutionNode] = [
            ExecutionNode(
                id="modality_detection",
                type="MODALITY_DETECTION",
                label=f"Modality Detection ({modality})",
                depends_on=[],
            ),
            ExecutionNode(
                id="complexity_analysis",
                type="COMPLEXITY_ANALYSIS",
                label=f"Complexity Analysis ({complexity.classification})",
                depends_on=["modality_detection"],
            ),
        ]
        edges: List[ExecutionEdge] = [
            ExecutionEdge(source="modality_detection", target="complexity_analysis")
        ]

        inference_deps = ["complexity_analysis"]

        if modality in ("image", "audio"):
            media_node_id = (
                "vision_processing" if modality == "image" else "audio_processing"
            )
            media_node_type = (
                "VISION_PROCESSING" if modality == "image" else "AUDIO_PROCESSING"
            )
            media_label = (
                "Vision Processing (Gemini Multimodal)"
                if modality == "image"
                else "Audio Processing (Gemini Multimodal)"
            )
            nodes.append(
                ExecutionNode(
                    id=media_node_id,
                    type=media_node_type,  # type: ignore[arg-type]
                    label=media_label,
                    depends_on=["modality_detection"],
                    condition=f"modality == {modality}",
                )
            )
            edges.append(
                ExecutionEdge(
                    source="modality_detection",
                    target=media_node_id,
                    condition=modality,
                )
            )
            inference_deps.append(media_node_id)

        if needs_retrieval:
            nodes.append(
                ExecutionNode(
                    id="retrieval",
                    type="RETRIEVAL",
                    label="Local KB Retrieval (TF-IDF)",
                    depends_on=["complexity_analysis"],
                    condition="complexity in (MEDIUM, HARD) or kb_relevant",
                )
            )
            edges.append(
                ExecutionEdge(
                    source="complexity_analysis",
                    target="retrieval",
                    condition="retrieval_required",
                )
            )
            inference_deps.append("retrieval")
        else:
            nodes.append(
                ExecutionNode(
                    id="retrieval",
                    type="RETRIEVAL",
                    label="Local KB Retrieval (TF-IDF)",
                    depends_on=["complexity_analysis"],
                    status="SKIPPED",
                    skip_reason="Simple query does not require local KB retrieval",
                )
            )

        if selected_tools:
            nodes.append(
                ExecutionNode(
                    id="tool_execution",
                    type="TOOL_EXECUTION",
                    label=f"External Tools ({', '.join(selected_tools)})",
                    depends_on=["complexity_analysis"],
                    condition="tools_required",
                )
            )
            edges.append(
                ExecutionEdge(
                    source="complexity_analysis",
                    target="tool_execution",
                    condition="tools_selected",
                )
            )
            inference_deps.append("tool_execution")
        else:
            nodes.append(
                ExecutionNode(
                    id="tool_execution",
                    type="TOOL_EXECUTION",
                    label="External Tools",
                    depends_on=["complexity_analysis"],
                    status="SKIPPED",
                    skip_reason="No external tool required for this query",
                )
            )

        nodes.append(
            ExecutionNode(
                id="model_inference",
                type="MODEL_INFERENCE",
                label="Primary Model Inference",
                depends_on=inference_deps,
            )
        )
        for dep in inference_deps:
            edges.append(ExecutionEdge(source=dep, target="model_inference"))

        term_deps = ["model_inference"]

        if needs_verification:
            nodes.append(
                ExecutionNode(
                    id="verification",
                    type="VERIFICATION",
                    label="Independent Answer Verification",
                    depends_on=["model_inference"],
                    condition="verification_enabled",
                )
            )
            edges.append(
                ExecutionEdge(source="model_inference", target="verification")
            )
            nodes.append(
                ExecutionNode(
                    id="conditional_escalation",
                    type="ESCALATION",
                    label="Conditional Escalation (Max 1)",
                    depends_on=["verification"],
                    condition="confidence < threshold",
                )
            )
            edges.append(
                ExecutionEdge(
                    source="verification",
                    target="conditional_escalation",
                    condition="low_confidence",
                )
            )
            term_deps = ["conditional_escalation"]
        else:
            nodes.append(
                ExecutionNode(
                    id="verification",
                    type="VERIFICATION",
                    label="Independent Answer Verification",
                    depends_on=["model_inference"],
                    status="SKIPPED",
                    skip_reason="Lightweight query skipped independent verification",
                )
            )
            nodes.append(
                ExecutionNode(
                    id="conditional_escalation",
                    type="ESCALATION",
                    label="Conditional Escalation (Max 1)",
                    depends_on=["verification"],
                    status="SKIPPED",
                    skip_reason="Verification skipped",
                )
            )

        nodes.append(
            ExecutionNode(
                id="termination",
                type="TERMINATION",
                label="Controlled Termination",
                depends_on=term_deps,
            )
        )
        for dep in term_deps:
            edges.append(ExecutionEdge(source=dep, target="termination"))

        return ExecutionGraph(
            graph_id=graph_id,
            nodes=nodes,
            edges=edges,
            planned_nodes=[n.id for n in nodes],
        )


class GraphExecutor:
    """Safely executes an ExecutionGraph respecting dependencies and skip/failure states."""

    def __init__(self, graph: ExecutionGraph) -> None:
        self.graph = graph
        self._node_map: Dict[str, ExecutionNode] = {n.id: n for n in graph.nodes}

    def mark_executed(
        self, node_id: str, latency_ms: float, output_summary: str
    ) -> None:
        node = self._node_map.get(node_id)
        if not node:
            return
        node.status = "EXECUTED"
        node.latency_ms = round(latency_ms, 2)
        node.output_summary = output_summary
        if node_id not in self.graph.executed_nodes:
            self.graph.executed_nodes.append(node_id)
        if node_id not in self.graph.execution_order:
            self.graph.execution_order.append(node_id)

    def mark_skipped(self, node_id: str, reason: str) -> None:
        node = self._node_map.get(node_id)
        if not node:
            return
        node.status = "SKIPPED"
        node.skip_reason = reason
        if node_id not in self.graph.skipped_nodes:
            self.graph.skipped_nodes.append(node_id)

    def mark_failed(self, node_id: str, latency_ms: float, error: str) -> None:
        node = self._node_map.get(node_id)
        if not node:
            return
        node.status = "FAILED"
        node.latency_ms = round(latency_ms, 2)
        node.error_message = error
        if node_id not in self.graph.execution_order:
            self.graph.execution_order.append(node_id)

    def finalize(self, termination_reason: str) -> ExecutionGraph:
        for node in self.graph.nodes:
            if node.status == "SKIPPED" and node.id not in self.graph.skipped_nodes:
                self.graph.skipped_nodes.append(node.id)
        self.mark_executed("termination", 0.0, termination_reason)
        self.graph.termination_reason = termination_reason
        return self.graph

    @staticmethod
    def run_step(fn: Callable[[], object]) -> tuple[object, float]:
        t0 = time.perf_counter()
        result = fn()
        return result, (time.perf_counter() - t0) * 1000
