"""Baseline comparison and drift classification (domain-neutral).

Drift is judged per metric on a *relative* scale with a per-metric floor, so a
metric that legitimately sits near zero cannot manufacture an infinite residual:

    rel_drift(m) = |cur - base| / max(|base|, floor(m))

The decision table is deliberately unforgiving — drift is never "warned
through":

======================  =====================================================
classification          meaning
======================  =====================================================
``stable``              every metric within ``tol`` of the baseline.
``no_baseline``         first run for this node; artifact recorded as the
                        baseline candidate, nothing to compare against.
``drift_reproducible``  drift detected *and* the re-runs reproduce the current
                        numbers exactly → the code/config changed; a human (or
                        the campaign) must decide whether the baseline is
                        re-blessed. The run is FAILED, never passed.
``drift_unverified``    drift detected but no re-run was allowed
                        (``regression.reruns = 0``) → unproven either way.
``drift_nondeterministic``
                        re-runs disagree with each other → the generator is
                        non-deterministic, which is itself a failure: an
                        unrepeatable number cannot carry evidence.
======================  =====================================================
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

__all__ = ["compare", "decide", "load_baseline", "DEFAULT_FLOOR"]

DEFAULT_FLOOR = 1e-12


def _finite_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def compare(
    current: Mapping[str, Any],
    baseline: Mapping[str, Any],
    tol: float,
    floors: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    """Per-metric relative drift between a current run and a baseline."""
    floors = dict(floors or {})
    per_metric: Dict[str, Any] = {}
    drifted: List[str] = []
    invalid: List[str] = []
    tol_f = _finite_number(tol)
    if tol_f is None or tol_f < 0.0:
        invalid.append("invalid tolerance")
    for name, value in floors.items():
        floor_f = _finite_number(value)
        if floor_f is None or floor_f < 0.0:
            invalid.append(f"{name}: invalid floor")
    for metric in sorted(set(baseline) | set(current)):
        base = baseline.get(metric)
        cur = current.get(metric)
        base_f = _finite_number(base)
        cur_f = _finite_number(cur)
        floor = _finite_number(floors.get(metric, DEFAULT_FLOOR))
        reason = None
        if (metric in baseline and base_f is None) or (metric in current and cur_f is None):
            reason = "invalid metric (fail-closed)"
        elif tol_f is None or tol_f < 0.0 or floor is None or floor < 0.0:
            reason = "invalid tolerance or floor (fail-closed)"
        if reason:
            invalid.append(f"{metric}: {reason}")
        elif base_f is None or cur_f is None:
            reason = "metric missing on one side (fail-closed)"
            # A missing historical metric is lost evidence, not reproducible numerical drift.
            # New metrics on a genuine first run remain permitted by decide().
            if metric in baseline and metric not in current:
                invalid.append(f"{metric}: historical metric missing from current run")
        else:
            denom = max(abs(base_f), floor)
            drift = abs(cur_f - base_f) / denom if denom > 0.0 else abs(cur_f - base_f)
            if not math.isfinite(drift):
                reason = "nonfinite drift (fail-closed)"
                invalid.append(f"{metric}: {reason}")
        if reason:
            entry = {
                "baseline": base_f,
                "current": cur_f,
                "rel_drift": math.inf,
                "tolerance": tol_f,
                "exceeded": True,
                "reason": reason,
            }
        else:
            entry = {
                "baseline": base_f,
                "current": cur_f,
                "rel_drift": drift,
                "tolerance": tol_f,
                "exceeded": bool(drift > tol_f),
            }
        if entry["exceeded"]:
            drifted.append(metric)
        per_metric[metric] = entry

    return {
        "tol": tol,
        "floors": floors,
        "per_metric": per_metric,
        "drifted": drifted,
        "invalid": invalid,
        "max_rel_drift": math.inf if invalid else max(
            (e["rel_drift"] for e in per_metric.values()), default=0.0
        ),
        "within_tolerance": not drifted and not invalid,
    }


def decide(
    comparison: Mapping[str, Any],
    attempts: Sequence[Mapping[str, Any]],
    has_baseline: bool,
) -> Dict[str, Any]:
    """Classify the drift using every replay attempt the runner performed.

    ``attempts`` is the ordered list of observed payload digests (the first
    element being the judged run, the rest the triggered re-runs).
    """
    if comparison.get("invalid"):
        return {
            "classification": "drift_unverified",
            "passed": False,
            "n_attempts": len(attempts),
            "drifted": list(comparison.get("drifted", [])),
            "reason": "invalid numerical evidence: " + "; ".join(comparison["invalid"]),
            "max_rel_drift": comparison.get("max_rel_drift"),
        }
    if not has_baseline:
        return {
            "classification": "no_baseline",
            "passed": True,
            "n_attempts": len(attempts),
            "drifted": [],
            "reason": "first run for this node: no committed baseline to compare against",
        }
    if comparison.get("within_tolerance"):
        return {
            "classification": "stable",
            "passed": True,
            "n_attempts": len(attempts),
            "drifted": [],
            "reason": "all metrics within tolerance of the baseline",
            "max_rel_drift": comparison.get("max_rel_drift"),
        }

    digests = [a.get("payload_digest") for a in attempts]
    drifted = list(comparison.get("drifted", []))
    if len(attempts) < 2:
        return {
            "classification": "drift_unverified",
            "passed": False,
            "n_attempts": len(attempts),
            "drifted": drifted,
            "reason": "drift detected but no re-run was allowed (regression.reruns = 0)",
            "max_rel_drift": comparison.get("max_rel_drift"),
        }
    if len(set(digests)) == 1:
        return {
            "classification": "drift_reproducible",
            "passed": False,
            "n_attempts": len(attempts),
            "drifted": drifted,
            "reason": (
                "drift detected and reproduced identically by every re-run: the producing "
                "code/config changed; the baseline must be re-blessed explicitly"
            ),
            "max_rel_drift": comparison.get("max_rel_drift"),
            "attempt_digests": digests,
        }
    return {
        "classification": "drift_nondeterministic",
        "passed": False,
        "n_attempts": len(attempts),
        "drifted": drifted,
        "reason": "re-runs disagree with each other: the number is not reproducible",
        "max_rel_drift": comparison.get("max_rel_drift"),
        "attempt_digests": digests,
    }

def load_baseline(path: Path, node: str) -> Optional[Dict[str, Any]]:
    """Return None only for a genuinely absent baseline; reject damaged evidence."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate baseline key: {key}")
            result[key] = value
        return result

    def reject_constant(token):
        raise ValueError(f"nonstandard baseline number: {token}")

    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        if path.is_symlink():
            raise ValueError("baseline symlink target is missing") from exc
        return None
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"baseline unreadable: {type(exc).__name__}") from exc
    try:
        doc = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (ValueError, RecursionError) as exc:
        raise ValueError("baseline JSON is invalid") from exc
    if not isinstance(doc, dict):
        raise ValueError("baseline must be an object")
    if doc.get("schema") != "evidence-pipeline/baseline/1" or doc.get("node") != node:
        raise ValueError("baseline schema or node mismatch")
    metrics = doc.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("baseline metrics must be a nonempty object")
    if any(_finite_number(value) is None for value in metrics.values()):
        raise ValueError("baseline metrics contain invalid numerical evidence")
    return doc
