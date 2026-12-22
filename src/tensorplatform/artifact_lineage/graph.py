"""Cross-task artifact lineage graph (declaration-based).

An :class:`ArtifactRecord` declares one artifact: its version, the task that
produced it, the tasks that consume it, and its dependencies on other
artifacts with version constraints.  :class:`LineageGraph` assembles records
into a directed dependency graph (edge: consumer artifact -> dependency
artifact, labeled with the required constraint) plus task-level
producer/consumer indexes.

Zero domain semantics: ids are opaque strings; no I/O, no network.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Set, Tuple

import networkx as nx

from .versioning import Version, VersionError

__all__ = ["ArtifactRecord", "LineageGraph", "LineageError"]


class LineageError(ValueError):
    """Raised on structurally invalid lineage input."""


@dataclass
class ArtifactRecord:
    """One artifact declaration (producer/consumer/dependency metadata)."""

    artifact_id: str
    version: str
    producer: str
    consumers: Tuple[str, ...] = ()
    requires: Dict[str, str] = field(default_factory=dict)  # dep_id -> constraint

    def validate(self) -> None:
        if not self.artifact_id or not self.artifact_id.strip():
            raise LineageError("artifact_id must be non-empty")
        if not self.producer or not self.producer.strip():
            raise LineageError(f"{self.artifact_id}: producer must be non-empty")
        try:
            Version.parse(self.version)
        except VersionError as exc:
            raise LineageError(f"{self.artifact_id}: {exc}") from exc
        for dep in self.requires:
            if dep == self.artifact_id:
                raise LineageError(f"{self.artifact_id}: self-dependency")


class LineageGraph:
    """Directed artifact-dependency graph + task producer/consumer indexes."""

    def __init__(self, records: Iterable[ArtifactRecord]):
        self.records: Dict[str, ArtifactRecord] = {}
        for rec in records:
            rec.validate()
            if rec.artifact_id in self.records:
                raise LineageError(f"duplicate artifact_id: {rec.artifact_id}")
            self.records[rec.artifact_id] = rec

        self._g = nx.DiGraph()
        for rec in self.records.values():
            self._g.add_node(
                rec.artifact_id,
                version=rec.version,
                producer=rec.producer,
            )
        for rec in self.records.values():
            for dep, spec in rec.requires.items():
                if dep not in self.records:
                    raise LineageError(
                        f"{rec.artifact_id}: unknown dependency {dep!r}"
                    )
                self._g.add_edge(rec.artifact_id, dep, constraint=spec)

        self._produces: Dict[str, List[str]] = {}
        self._consumed_by: Dict[str, List[str]] = {}
        for rec in self.records.values():
            self._produces.setdefault(rec.producer, []).append(rec.artifact_id)
            for task in rec.consumers:
                self._consumed_by.setdefault(task, []).append(rec.artifact_id)
        for d in (self._produces, self._consumed_by):
            for k in d:
                d[k].sort()

    # -- graph access -------------------------------------------------------
    @property
    def graph(self) -> nx.DiGraph:
        return self._g

    @property
    def n_artifacts(self) -> int:
        return self._g.number_of_nodes()

    @property
    def n_edges(self) -> int:
        return self._g.number_of_edges()

    # -- task-level indexes --------------------------------------------------
    def producers_of(self, artifact_id: str) -> List[str]:
        rec = self._require(artifact_id)
        return [rec.producer]

    def produced_by_task(self, task: str) -> List[str]:
        return list(self._produces.get(task, ()))

    def consumed_by_task(self, task: str) -> List[str]:
        return list(self._consumed_by.get(task, ()))

    # -- artifact-level tracing ----------------------------------------------
    def dependents_of(self, artifact_id: str) -> List[str]:
        """Artifacts that directly require ``artifact_id``."""
        self._require(artifact_id)
        return sorted(self._g.predecessors(artifact_id))

    def dependencies_of(self, artifact_id: str) -> List[str]:
        """Artifacts that ``artifact_id`` directly requires."""
        self._require(artifact_id)
        return sorted(self._g.successors(artifact_id))

    def forward_trace(self, artifact_id: str) -> Set[str]:
        """Transitive dependents (downstream consumers).

        Edges point consumer -> dependency, so dependents are the
        *ancestors* of the node.
        """
        self._require(artifact_id)
        return set(nx.ancestors(self._g, artifact_id))

    def backward_trace(self, artifact_id: str) -> Set[str]:
        """Transitive dependencies (upstream producers).

        Edges point consumer -> dependency, so dependencies are the
        *descendants* of the node.
        """
        self._require(artifact_id)
        return set(nx.descendants(self._g, artifact_id))

    def _require(self, artifact_id: str) -> ArtifactRecord:
        if artifact_id not in self.records:
            raise LineageError(f"unknown artifact: {artifact_id!r}")
        return self.records[artifact_id]
