"""Key extraction and normalization for DAG data dependency detection.

Reuses the metric/key extraction logic from ``tools.node_acceptance`` to
identify what each node produces (output keys) and consumes (input keys),
then applies a lightweight normalisation layer so that keys from different
nodes can be matched reliably.

Design rules:
* **Domain-neutral**: no domain vocabulary in code; keys are opaque strings.
* **Deterministic**: same input → same normalised key list.
* **Lightweight**: no DB access, pure function.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

def normalise_key(raw: str) -> str:
    """Normalise a raw key string to a canonical form.

    Rules:
    1. Strip leading/trailing whitespace.
    2. Lowercase.
    3. Replace dots, hyphens, underscores, and spaces with a single dot.
    4. Collapse multiple dots.
    5. Strip leading/trailing dots.

    Examples::

        >>> normalise_key("  Anchors[0].Relative_Error  ")
        'sensor[0].error'
        >>> normalise_key("metric.value")
        'metric.value'
    """
    if not raw:
        return ""
    s = raw.strip().lower()
    # Replace separators with dot
    s = re.sub(r"[-_\s]+", ".", s)
    # Collapse multiple dots
    s = re.sub(r"\.{2,}", ".", s)
    # Strip leading/trailing dots
    s = s.strip(".")
    return s


def extract_keys_from_document(doc: Any, prefix: str = "") -> List[str]:
    """Extract all leaf keys from a nested dict/list structure.

    Recursively walks the document and yields dotted key paths for all
    leaf values (numbers, booleans, strings).

    Args:
        doc: A dict, list, or scalar.
        prefix: Current key prefix (for recursion).

    Returns:
        List of normalised key strings.
    """
    keys: List[str] = []
    if isinstance(doc, dict):
        for k, v in doc.items():
            child_prefix = f"{prefix}.{k}" if prefix else k
            keys.extend(extract_keys_from_document(v, child_prefix))
    elif isinstance(doc, list):
        for i, v in enumerate(doc):
            child_prefix = f"{prefix}[{i}]"
            keys.extend(extract_keys_from_document(v, child_prefix))
    else:
        # Leaf node
        if prefix:
            keys.append(normalise_key(prefix))
    return keys


def extract_keys_from_metrics(metrics: List[Dict[str, Any]]) -> List[str]:
    """Extract keys from a list of MetricRecord-like dicts.

    Each metric dict should have a ``key`` field.

    Args:
        metrics: List of metric dicts (e.g. from NodeEvidence.metrics).

    Returns:
        List of normalised key strings.
    """
    keys: List[str] = []
    for m in metrics:
        raw_key = m.get("key", "")
        if raw_key:
            keys.append(normalise_key(raw_key))
    return keys


# ---------------------------------------------------------------------------
# Key sets
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class KeySet:
    """A set of normalised keys with provenance metadata."""

    keys: Tuple[str, ...] = ()
    source: str = ""  # node_id or artifact path
    role: str = ""    # "output" | "input" | "declared"

    def __post_init__(self):
        object.__setattr__(self, "keys", tuple(sorted(set(self.keys))))

    def __contains__(self, key: str) -> bool:
        return key in self.keys

    def __len__(self) -> int:
        return len(self.keys)

    def __iter__(self):
        return iter(self.keys)

    def intersection(self, other: "KeySet") -> "KeySet":
        """Return keys present in both sets."""
        return KeySet(
            keys=tuple(sorted(set(self.keys) & set(other.keys))),
            source=f"{self.source}&{other.source}",
            role="intersection",
        )

    def difference(self, other: "KeySet") -> "KeySet":
        """Return keys in self but not in other."""
        return KeySet(
            keys=tuple(sorted(set(self.keys) - set(other.keys))),
            source=self.source,
            role="difference",
        )

    def union(self, other: "KeySet") -> "KeySet":
        """Return keys in either set."""
        return KeySet(
            keys=tuple(sorted(set(self.keys) | set(other.keys))),
            source=f"{self.source}|{other.source}",
            role="union",
        )

    def as_dict(self) -> dict:
        return {
            "keys": list(self.keys),
            "source": self.source,
            "role": self.role,
            "count": len(self.keys),
        }


# ---------------------------------------------------------------------------
# Node key extraction
# ---------------------------------------------------------------------------

def extract_node_output_keys(node_evidence: Any) -> KeySet:
    """Extract output keys from a node's evidence/artifacts.

    Looks for metrics and document keys in the node evidence.

    Args:
        node_evidence: A NodeEvidence-like object or dict with ``metrics``
                       and/or ``documents`` fields.

    Returns:
        KeySet of output keys.
    """
    keys: List[str] = []

    if isinstance(node_evidence, dict):
        metrics = node_evidence.get("metrics", [])
        documents = node_evidence.get("documents", [])
    else:
        metrics = getattr(node_evidence, "metrics", [])
        documents = getattr(node_evidence, "documents", [])

    # Extract from metrics
    keys.extend(extract_keys_from_metrics(metrics))

    # Extract from documents
    for doc_path, doc in documents:
        keys.extend(extract_keys_from_document(doc))

    return KeySet(keys=tuple(keys), source="node_output", role="output")


def extract_node_input_keys(node_data: Any) -> KeySet:
    """Extract input keys from a node's declared inputs/dependencies.

    Args:
        node_data: A node dict with ``inputs`` or ``dependencies`` fields.

    Returns:
        KeySet of input keys.
    """
    keys: List[str] = []

    if isinstance(node_data, dict):
        inputs = node_data.get("inputs", [])
        dependencies = node_data.get("dependencies", [])
    else:
        inputs = getattr(node_data, "inputs", [])
        dependencies = getattr(node_data, "dependencies", [])

    # Extract from inputs
    if isinstance(inputs, list):
        for inp in inputs:
            if isinstance(inp, dict):
                keys.append(normalise_key(inp.get("key", inp.get("name", ""))))
            elif isinstance(inp, str):
                keys.append(normalise_key(inp))

    # Extract from dependencies (if they reference keys)
    if isinstance(dependencies, list):
        for dep in dependencies:
            if isinstance(dep, dict):
                keys.append(normalise_key(dep.get("key", dep.get("name", ""))))
            elif isinstance(dep, str):
                keys.append(normalise_key(dep))

    return KeySet(keys=tuple(keys), source="node_input", role="input")


def extract_all_node_keys(
    node_evidence: Any,
    node_data: Any = None,
) -> Tuple[KeySet, KeySet]:
    """Extract both output and input keys for a node.

    Returns:
        Tuple of (output_keys, input_keys).
    """
    output_keys = extract_node_output_keys(node_evidence)
    input_keys = extract_node_input_keys(node_data) if node_data else KeySet()
    return output_keys, input_keys
