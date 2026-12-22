"""Lineage audit: acyclicity, cycle enumeration, version-conflict detection.

All functions are pure (no I/O) and deterministic.  The audit report is a
plain dict suitable for JSON serialization (zero hand-copied numbers:
every field is computed from the input records).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List, Tuple

import networkx as nx

from .graph import ArtifactRecord, LineageGraph
from .versioning import Version, satisfies

__all__ = [
    "VersionConflict",
    "is_acyclic",
    "find_cycles",
    "detect_version_conflicts",
    "audit_lineage",
]

_CYCLE_CAP = 256


@dataclass(frozen=True)
class VersionConflict:
    """A consumer artifact requires a constraint the provider cannot meet."""

    consumer: str
    dependency: str
    provided: str
    required: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


def is_acyclic(graph: LineageGraph) -> bool:
    """True iff the artifact-dependency graph has no directed cycle."""
    return nx.is_directed_acyclic_graph(graph.graph)


def find_cycles(graph: LineageGraph, cap: int = _CYCLE_CAP) -> List[Tuple[str, ...]]:
    """Enumerate simple directed cycles (deterministic order, capped)."""
    out: List[Tuple[str, ...]] = []
    for cyc in nx.simple_cycles(graph.graph):
        out.append(tuple(cyc))
        if len(out) >= cap:
            break
    return out


def detect_version_conflicts(graph: LineageGraph) -> List[VersionConflict]:
    """Flag every edge whose provided version violates the required spec."""
    out: List[VersionConflict] = []
    for consumer, dep, data in graph.graph.edges(data=True):
        spec = data["constraint"]
        provided = graph.records[dep].version
        try:
            ok = satisfies(Version.parse(provided), spec)
        except Exception:
            ok = False  # unparseable provided version = conflict by definition
        if not ok:
            out.append(
                VersionConflict(
                    consumer=consumer,
                    dependency=dep,
                    provided=provided,
                    required=spec,
                )
            )
    return sorted(out, key=lambda c: (c.consumer, c.dependency))


def audit_lineage(records: Iterable[ArtifactRecord]) -> Dict:
    """Full lineage audit report (JSON-serializable).

    verdict = PASS iff the graph is acyclic AND no version conflicts exist.
    """
    graph = LineageGraph(list(records))
    acyclic = is_acyclic(graph)
    cycles = [] if acyclic else find_cycles(graph)
    conflicts = detect_version_conflicts(graph)
    return {
        "n_artifacts": graph.n_artifacts,
        "n_edges": graph.n_edges,
        "acyclic": acyclic,
        "n_cycles": len(cycles),
        "cycles": [list(c) for c in cycles],
        "n_conflicts": len(conflicts),
        "conflicts": [c.to_dict() for c in conflicts],
        "verdict": "PASS" if (acyclic and not conflicts) else "FAIL",
    }
