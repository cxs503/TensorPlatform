"""Dependency graph construction and consistency checking for DAG data dependencies.

Builds a directed graph from plan nodes and edges, then checks for:
* CONSISTENT: all declared edges have matching key intersections.
* MISSING_EDGE: a node consumes keys that no declared upstream node produces.
* PARALLEL_LOSS: two nodes run in parallel (no declared edge) but one's
  outputs overlap with the other's inputs (implicit dependency).
* ORPHAN_OUTPUT: a node produces keys that no downstream node consumes.

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Deterministic**: same input → same graph and states.
* **Lightweight**: pure functions, no DB access.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class DependencyState(str, Enum):
    """Four possible states for a dependency relationship."""
    CONSISTENT = "CONSISTENT"
    MISSING_EDGE = "MISSING_EDGE"
    PARALLEL_LOSS = "PARALLEL_LOSS"
    ORPHAN_OUTPUT = "ORPHAN_OUTPUT"


# ---------------------------------------------------------------------------
# Graph data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Edge:
    """A declared dependency edge between two nodes."""
    source: str  # upstream node_id
    target: str  # downstream node_id
    keys: Tuple[str, ...] = ()  # declared key intersection

    def __post_init__(self):
        object.__setattr__(self, "keys", tuple(sorted(set(self.keys))))

    def as_dict(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "keys": list(self.keys),
            "key_count": len(self.keys),
        }


@dataclass(frozen=True)
class NodeInfo:
    """Metadata for a single node in the DAG."""
    node_id: str
    output_keys: Tuple[str, ...] = ()
    input_keys: Tuple[str, ...] = ()
    status: str = "pending"  # pending, running, done, failed

    def __post_init__(self):
        object.__setattr__(self, "output_keys", tuple(sorted(set(self.output_keys))))
        object.__setattr__(self, "input_keys", tuple(sorted(set(self.input_keys))))

    def as_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "output_key_count": len(self.output_keys),
            "input_key_count": len(self.input_keys),
            "status": self.status,
        }


@dataclass
class DependencyGraph:
    """Directed graph of nodes and edges with dependency analysis."""

    nodes: Dict[str, NodeInfo] = field(default_factory=dict)
    edges: List[Edge] = field(default_factory=list)
    parallel_loss_pairs: List[Tuple[str, str]] = field(default_factory=list)
    missing_edges: List[Tuple[str, str, Tuple[str, ...]]] = field(default_factory=list)
    orphan_outputs: List[Tuple[str, Tuple[str, ...]]] = field(default_factory=list)

    def add_node(self, node: NodeInfo):
        """Add a node to the graph."""
        self.nodes[node.node_id] = node

    def add_edge(self, edge: Edge):
        """Add a declared edge to the graph."""
        self.edges.append(edge)

    def get_upstream_keys(self, node_id: str) -> Set[str]:
        """Get all keys produced by declared upstream nodes."""
        keys: Set[str] = set()
        for edge in self.edges:
            if edge.target == node_id:
                keys.update(edge.keys)
        return keys

    def get_downstream_keys(self, node_id: str) -> Set[str]:
        """Get all keys consumed by declared downstream nodes."""
        keys: Set[str] = set()
        for edge in self.edges:
            if edge.source == node_id:
                keys.update(edge.keys)
        return keys

    def has_path(self, source: str, target: str) -> bool:
        """Check if there is a path from source to target (BFS)."""
        if source == target:
            return True
        visited: Set[str] = set()
        queue: List[str] = [source]
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            for edge in self.edges:
                if edge.source == current and edge.target not in visited:
                    if edge.target == target:
                        return True
                    queue.append(edge.target)
        return False

    def is_parallel(self, node_a: str, node_b: str) -> bool:
        """Check if two nodes are parallel (no path between them in either direction)."""
        return not self.has_path(node_a, node_b) and not self.has_path(node_b, node_a)

    def as_dict(self) -> dict:
        return {
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "parallel_loss_count": len(self.parallel_loss_pairs),
            "missing_edge_count": len(self.missing_edges),
            "orphan_output_count": len(self.orphan_outputs),
            "nodes": {nid: n.as_dict() for nid, n in self.nodes.items()},
            "edges": [e.as_dict() for e in self.edges],
        }


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_graph_from_plan(
    plan_data: Dict[str, Any],
) -> DependencyGraph:
    """Build a dependency graph from plan data.

    Args:
        plan_data: A plan dict with ``nodes`` and ``edges`` (or ``dag``) fields.

    Returns:
        DependencyGraph with nodes and edges populated.
    """
    graph = DependencyGraph()

    nodes = plan_data.get("nodes", [])
    edges = plan_data.get("edges", plan_data.get("dag", []))

    # Add nodes
    for node in nodes:
        node_id = node.get("id", node.get("node_id", ""))
        if not node_id:
            continue
        output_keys = node.get("output_keys", ())
        input_keys = node.get("input_keys", ())
        status = node.get("status", "pending")
        graph.add_node(NodeInfo(
            node_id=node_id,
            output_keys=output_keys,
            input_keys=input_keys,
            status=status,
        ))

    # Add edges
    for edge in edges:
        source = edge.get("source", edge.get("from", ""))
        target = edge.get("target", edge.get("to", ""))
        keys = edge.get("keys", edge.get("data_keys", ()))
        if source and target:
            graph.add_edge(Edge(source=source, target=target, keys=keys))

    return graph


def build_graph_from_nodes_and_edges(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> DependencyGraph:
    """Build a dependency graph from separate nodes and edges lists.

    Args:
        nodes: List of node dicts.
        edges: List of edge dicts.

    Returns:
        DependencyGraph with nodes and edges populated.
    """
    graph = DependencyGraph()

    for node in nodes:
        node_id = node.get("id", node.get("node_id", ""))
        if not node_id:
            continue
        output_keys = node.get("output_keys", node.get("outputs", ()))
        input_keys = node.get("input_keys", node.get("inputs", ()))
        status = node.get("status", "pending")
        graph.add_node(NodeInfo(
            node_id=node_id,
            output_keys=output_keys,
            input_keys=input_keys,
            status=status,
        ))

    for edge in edges:
        source = edge.get("source", edge.get("from", ""))
        target = edge.get("target", edge.get("to", ""))
        keys = edge.get("keys", edge.get("data_keys", ()))
        if source and target:
            graph.add_edge(Edge(source=source, target=target, keys=keys))

    return graph
