"""Replay downstream nodes with upstream artifacts to quantify parallel loss.

For each PARALLEL_LOSS pair, this module:
1. Takes the upstream node's artifact (output keys/values).
2. Replaces the downstream node's semi-empirical/default values with the
   upstream artifact values.
3. Read-only calls the downstream criterion runner to re-evaluate.
4. Records conclusion flips and numerical changes.

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Deterministic**: same input → same replay results.
* **Read-only**: does not modify any artifacts or DB state.
* **Lightweight**: pure functions, no DB access.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Replay result
# ---------------------------------------------------------------------------

@dataclass
class ReplayResult:
    """Result of replaying a downstream node with upstream artifact."""

    source_node: str
    target_node: str
    shared_keys: Tuple[str, ...] = ()
    original_verdict: str = ""
    replayed_verdict: str = ""
    verdict_flipped: bool = False
    numerical_changes: List[Dict[str, Any]] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "source_node": self.source_node,
            "target_node": self.target_node,
            "shared_keys": list(self.shared_keys),
            "original_verdict": self.original_verdict,
            "replayed_verdict": self.replayed_verdict,
            "verdict_flipped": self.verdict_flipped,
            "numerical_changes": self.numerical_changes,
            "details": self.details,
        }


# ---------------------------------------------------------------------------
# Replay logic
# ---------------------------------------------------------------------------

def replay_pair(
    source_artifact: Dict[str, Any],
    target_artifact: Dict[str, Any],
    shared_keys: Tuple[str, ...],
    criterion_runner: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
) -> ReplayResult:
    """Replay a downstream node with upstream artifact values.

    Args:
        source_artifact: The upstream node's output artifact (dict).
        target_artifact: The downstream node's original artifact (dict).
        shared_keys: Keys that overlap between source and target.
        criterion_runner: Optional read-only function to re-evaluate criteria.
                          Takes a modified artifact dict, returns verdict dict.

    Returns:
        ReplayResult with verdict changes and numerical diffs.
    """
    result = ReplayResult(
        source_node="source",
        target_node="target",
        shared_keys=shared_keys,
    )

    # Extract values from source artifact for shared keys
    source_values = extract_values_from_artifact(source_artifact, shared_keys)
    target_values = extract_values_from_artifact(target_artifact, shared_keys)

    # Record numerical changes
    for key in shared_keys:
        orig_val = target_values.get(key)
        repl_val = source_values.get(key)
        if orig_val is not None and repl_val is not None:
            if isinstance(orig_val, (int, float)) and isinstance(repl_val, (int, float)):
                diff = repl_val - orig_val
                result.numerical_changes.append({
                    "key": key,
                    "original": orig_val,
                    "replayed": repl_val,
                    "diff": diff,
                    "relative_change": diff / orig_val if orig_val != 0 else None,
                })

    # Run criterion replay if provided
    if criterion_runner:
        # Create modified artifact with upstream values
        modified_artifact = merge_artifacts(target_artifact, source_values)
        try:
            original_verdict = target_artifact.get("verdict", target_artifact.get("status", ""))
            replayed_verdict = criterion_runner(modified_artifact)
            result.original_verdict = str(original_verdict)
            result.replayed_verdict = str(replayed_verdict)
            result.verdict_flipped = (original_verdict != replayed_verdict)
        except Exception as exc:
            result.details["criterion_runner_error"] = str(exc)
            result.original_verdict = str(target_artifact.get("verdict", target_artifact.get("status", "")))
            result.replayed_verdict = "ERROR"
            result.verdict_flipped = True
    else:
        result.original_verdict = str(target_artifact.get("verdict", target_artifact.get("status", "")))
        result.replayed_verdict = result.original_verdict  # No change without runner
        result.verdict_flipped = False

    return result


def extract_values_from_artifact(
    artifact: Dict[str, Any],
    keys: Tuple[str, ...],
) -> Dict[str, Any]:
    """Extract values from an artifact for given keys.

    Supports dotted key paths (e.g. "sensor[0].error").

    Args:
        artifact: The artifact dict.
        keys: List of key paths to extract.

    Returns:
        Dict mapping key paths to their values.
    """
    values: Dict[str, Any] = {}
    for key in keys:
        val = get_nested_value(artifact, key)
        if val is not None:
            values[key] = val
    return values


def get_nested_value(obj: Any, key: str) -> Any:
    """Get a value from a nested dict/list using a dotted key path.

    Args:
        obj: The dict/list to traverse.
        key: Dotted key path (e.g. "sensor[0].error").

    Returns:
        The value at the key path, or None if not found.
    """
    if not key:
        return None

    parts = _parse_key_path(key)
    current = obj
    for part in parts:
        if isinstance(current, dict):
            if part in current:
                current = current[part]
            else:
                return None
        elif isinstance(current, list):
            try:
                idx = int(part)
                if 0 <= idx < len(current):
                    current = current[idx]
                else:
                    return None
            except ValueError:
                return None
        else:
            return None
    return current


def _parse_key_path(key: str) -> List[str]:
    """Parse a dotted key path into parts.

    Handles array indices like "anchors[0]".

    Args:
        key: Dotted key path.

    Returns:
        List of key parts.
    """
    # Split by dots, brackets, or both
    parts = re.split(r"[.\[\]]+", key)
    return [p for p in parts if p]


def merge_artifacts(
    base: Dict[str, Any],
    updates: Dict[str, Any],
) -> Dict[str, Any]:
    """Merge update values into base artifact.

    Creates a deep copy of base and applies updates at the specified key paths.

    Args:
        base: The base artifact dict.
        updates: Dict mapping key paths to new values.

    Returns:
        New artifact dict with updates applied.
    """
    result = copy.deepcopy(base)
    for key, value in updates.items():
        set_nested_value(result, key, value)
    return result


def set_nested_value(obj: Any, key: str, value: Any):
    """Set a value in a nested dict/list using a dotted key path.

    Args:
        obj: The dict/list to modify.
        key: Dotted key path.
        value: Value to set.
    """
    parts = _parse_key_path(key)
    current = obj
    for i, part in enumerate(parts[:-1]):
        if isinstance(current, dict):
            if part not in current:
                current[part] = {}
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
                while len(current) <= idx:
                    current.append({})
                current = current[idx]
            except ValueError:
                return
    # Set the final value
    last_part = parts[-1]
    if isinstance(current, dict):
        current[last_part] = value
    elif isinstance(current, list):
        try:
            idx = int(last_part)
            while len(current) <= idx:
                current.append(None)
            current[idx] = value
        except ValueError:
            pass
