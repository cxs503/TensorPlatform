"""Artifact lineage graph & version-conflict detection (platform common).

Cross-task artifact lineage (DAG) with:
  - declaration-based producer/consumer/dependency modeling
  - acyclicity detection (AC1)
  - version-incompatibility detection (AC2)
  - circular-dependency detection (AC3)

Zero domain semantics: opaque ids, pure functions, stdlib + networkx only.
Complements tools/artifact_lineage (file-scan tamper DAG) with the
declaration-based cross-task layer.
"""
from .audit import (
    VersionConflict,
    audit_lineage,
    detect_version_conflicts,
    find_cycles,
    is_acyclic,
)
from .graph import ArtifactRecord, LineageError, LineageGraph
from .versioning import (
    Version,
    VersionError,
    parse_constraint,
    parse_version,
    satisfies,
)

__all__ = [
    "ArtifactRecord",
    "LineageError",
    "LineageGraph",
    "Version",
    "VersionConflict",
    "VersionError",
    "audit_lineage",
    "detect_version_conflicts",
    "find_cycles",
    "is_acyclic",
    "parse_constraint",
    "parse_version",
    "satisfies",
]
__version__ = "1.0.0"
