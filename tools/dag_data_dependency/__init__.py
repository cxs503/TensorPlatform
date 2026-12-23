"""DAG data dependency detection module.

Provides tools for:
* Key extraction and normalisation from node outputs/inputs.
* Dependency graph construction and consistency checking.
* Detection of CONSISTENT, MISSING_EDGE, PARALLEL_LOSS, ORPHAN_OUTPUT states.
* Replay of downstream nodes with upstream artifacts to quantify loss.
* CLI interface for detection, scanning, replay, and summary.

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Deterministic**: same input → same output.
* **Lightweight**: pure functions, no DB access.
"""
from __future__ import annotations

from .keys import (
    KeySet,
    extract_all_node_keys,
    extract_keys_from_document,
    extract_keys_from_metrics,
    extract_node_input_keys,
    extract_node_output_keys,
    normalise_key,
)
from .graph import (
    DependencyGraph,
    DependencyState,
    Edge,
    NodeInfo,
    build_graph_from_nodes_and_edges,
    build_graph_from_plan,
)
from .detect import (
    DetectionResult,
    detect_all_plan_dependencies,
    detect_dependencies,
    detect_plan_dependencies,
    compute_summary,
)
from .replay import (
    ReplayResult,
    extract_values_from_artifact,
    get_nested_value,
    merge_artifacts,
    replay_pair,
    set_nested_value,
)
from .cli import main

__all__ = [
    "KeySet",
    "DependencyGraph",
    "DependencyState",
    "Edge",
    "NodeInfo",
    "DetectionResult",
    "ReplayResult",
    "build_graph_from_plan",
    "build_graph_from_nodes_and_edges",
    "detect_dependencies",
    "detect_plan_dependencies",
    "detect_all_plan_dependencies",
    "compute_summary",
    "replay_pair",
    "extract_values_from_artifact",
    "get_nested_value",
    "merge_artifacts",
    "set_nested_value",
    "normalise_key",
    "extract_keys_from_document",
    "extract_keys_from_metrics",
    "extract_node_input_keys",
    "extract_node_output_keys",
    "extract_all_node_keys",
    "main",
]
