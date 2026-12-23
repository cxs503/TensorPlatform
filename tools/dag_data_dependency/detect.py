"""Dependency detection: identify CONSISTENT, MISSING_EDGE, PARALLEL_LOSS, ORPHAN_OUTPUT.

For each plan, this module:
1. Builds the dependency graph from declared edges.
2. Checks key intersections for each declared edge.
3. Identifies PARALLEL_LOSS pairs (implicit dependencies between parallel nodes).
4. Identifies MISSING_EDGE cases (consumed keys with no producing upstream).
5. Identifies ORPHAN_OUTPUT cases (produced keys with no consuming downstream.

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Deterministic**: same input → same states.
* **Lightweight**: pure functions, no DB access.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .graph import (
    DependencyGraph,
    DependencyState,
    Edge,
    NodeInfo,
    build_graph_from_plan,
    build_graph_from_nodes_and_edges,
)


# ---------------------------------------------------------------------------
# Detection results
# ---------------------------------------------------------------------------

@dataclass
class DetectionResult:
    """Result of dependency detection for a single plan."""

    plan_id: str
    state: DependencyState
    details: Dict[str, Any] = field(default_factory=dict)
    parallel_loss_pairs: List[Tuple[str, str, Tuple[str, ...]]] = field(default_factory=list)
    missing_edges: List[Tuple[str, str, Tuple[str, ...]]] = field(default_factory=list)
    orphan_outputs: List[Tuple[str, Tuple[str, ...]]] = field(default_factory=list)
    consistent_edges: List[Tuple[str, str, Tuple[str, ...]]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "state": self.state.value,
            "parallel_loss_count": len(self.parallel_loss_pairs),
            "missing_edge_count": len(self.missing_edges),
            "orphan_output_count": len(self.orphan_outputs),
            "consistent_edge_count": len(self.consistent_edges),
            "parallel_loss_pairs": [
                {"source": s, "target": t, "keys": list(k)}
                for s, t, k in self.parallel_loss_pairs
            ],
            "missing_edges": [
                {"target": t, "source": s, "keys": list(k)}
                for s, t, k in self.missing_edges
            ],
            "orphan_outputs": [
                {"node": n, "keys": list(k)}
                for n, k in self.orphan_outputs
            ],
            "consistent_edges": [
                {"source": s, "target": t, "keys": list(k)}
                for s, t, k in self.consistent_edges
            ],
        }


# ---------------------------------------------------------------------------
# Detection logic
# ---------------------------------------------------------------------------

def detect_dependencies(
    graph: DependencyGraph,
) -> DetectionResult:
    """Detect dependency states in a graph.

    Args:
        graph: A DependencyGraph with nodes and edges populated.

    Returns:
        DetectionResult with the dominant state and details.
    """
    result = DetectionResult(plan_id="multi", state=DependencyState.CONSISTENT)

    # 1. Check declared edges for key consistency
    for edge in graph.edges:
        source_node = graph.nodes.get(edge.source)
        target_node = graph.nodes.get(edge.target)

        if source_node and target_node:
            source_outputs = set(source_node.output_keys)
            target_inputs = set(target_node.input_keys)
            intersection = source_outputs & target_inputs

            if intersection:
                result.consistent_edges.append((edge.source, edge.target, tuple(intersection)))

    # 2. Detect PARALLEL_LOSS: parallel nodes with key overlap
    node_ids = list(graph.nodes.keys())
    for i, node_a in enumerate(node_ids):
        for node_b in node_ids[i + 1:]:
            if graph.is_parallel(node_a, node_b):
                node_a_info = graph.nodes[node_a]
                node_b_info = graph.nodes[node_b]

                # Check if A's outputs overlap with B's inputs
                a_outputs = set(node_a_info.output_keys)
                b_inputs = set(node_b_info.input_keys)
                overlap_ab = a_outputs & b_inputs

                # Check if B's outputs overlap with A's inputs
                b_outputs = set(node_b_info.output_keys)
                a_inputs = set(node_a_info.input_keys)
                overlap_ba = b_outputs & a_inputs

                if overlap_ab:
                    result.parallel_loss_pairs.append((node_a, node_b, tuple(overlap_ab)))
                elif overlap_ba:
                    result.parallel_loss_pairs.append((node_b, node_a, tuple(overlap_ba)))

    # 3. Detect ORPHAN_OUTPUT: produced keys with no consuming downstream
    all_downstream_keys: Set[str] = set()
    for edge in graph.edges:
        all_downstream_keys.update(edge.keys)

    for node_id, node_info in graph.nodes.items():
        orphan_keys = set(node_info.output_keys) - all_downstream_keys
        if orphan_keys:
            result.orphan_outputs.append((node_id, tuple(orphan_keys)))

    # 4. Detect MISSING_EDGE: consumed keys with no producing upstream
    all_upstream_keys: Set[str] = set()
    for edge in graph.edges:
        all_upstream_keys.update(edge.keys)

    for node_id, node_info in graph.nodes.items():
        missing_keys = set(node_info.input_keys) - all_upstream_keys
        if missing_keys:
            # Check if any node produces these keys
            has_producer = False
            for other_id, other_info in graph.nodes.items():
                if other_id != node_id:
                    producing_keys = set(other_info.output_keys) & missing_keys
                    if producing_keys:
                        has_producer = True
                        result.missing_edges.append((other_id, node_id, tuple(producing_keys)))
            if not has_producer:
                # No one produces these keys at all -> definitely missing edge
                result.missing_edges.append((None, node_id, tuple(missing_keys)))

    # 5. Determine dominant state
    if result.parallel_loss_pairs:
        result.state = DependencyState.PARALLEL_LOSS
    elif result.missing_edges:
        result.state = DependencyState.MISSING_EDGE
    elif result.orphan_outputs:
        result.state = DependencyState.ORPHAN_OUTPUT
    else:
        result.state = DependencyState.CONSISTENT

    return result


def detect_plan_dependencies(
    plan_data: Dict[str, Any],
    plan_id: Optional[str] = None,
) -> DetectionResult:
    """Detect dependencies for a single plan.

    Args:
        plan_data: A plan dict with ``nodes`` and ``edges`` fields.
        plan_id: Optional plan ID override.

    Returns:
        DetectionResult for the plan.
    """
    graph = build_graph_from_plan(plan_data)
    pid = plan_id or plan_data.get("id", plan_data.get("plan_id", "unknown"))
    return detect_dependencies(graph)


def detect_all_plan_dependencies(
    plans: List[Dict[str, Any]],
) -> List[DetectionResult]:
    """Detect dependencies for multiple plans.

    Args:
        plans: List of plan dicts.

    Returns:
        List of DetectionResult, one per plan.
    """
    results: List[DetectionResult] = []
    for plan in plans:
        result = detect_plan_dependencies(plan)
        results.append(result)
    return results


def compute_summary(results: List[DetectionResult]) -> Dict[str, int]:
    """Compute summary counts across all detection results.

    Args:
        results: List of DetectionResult.

    Returns:
        Dict with counts for each state.
    """
    summary = {
        "CONSISTENT": 0,
        "MISSING_EDGE": 0,
        "PARALLEL_LOSS": 0,
        "ORPHAN_OUTPUT": 0,
        "total": len(results),
    }
    for r in results:
        summary[r.state.value] = summary.get(r.state.value, 0) + 1
    return summary
