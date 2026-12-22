"""Decay events and the auto-revalidator (m34605).

Revalidation contract
---------------------
A capability's ``revalidation`` spec describes how to re-run its verification
case in the *current* environment. Supported kind:

- ``command``: ``{"kind": "command", "cmd": [argv...], "timeout": 30}``
  The command must print a single JSON object on stdout::

      {"metrics": {"<metric>": <number>, ...}}

  (any other stdout lines are ignored; the last parseable JSON object wins)

The revalidator compares every baseline metric against the fresh result with
the per-metric relative tolerance from ``criteria``:

    pass  <=>  for all m: |value_m - base_m| <= tol_m * max(|base_m|, 1e-300)

A missing metric or a non-finite value is a hard fail.
"""
from __future__ import annotations

import json
import math
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .registry import iso, utcnow

TRIGGERS = ("code_change", "dependency_update", "environment_drift", "periodic")


@dataclass
class DecayEvent:
    """One capability flagged by one (or more) decay triggers."""

    capability_id: str
    trigger: str
    detail: str
    detected_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "trigger": self.trigger,
            "detail": self.detail,
            "detected_at": iso(self.detected_at),
        }


@dataclass
class RevalidationResult:
    capability_id: str
    passed: bool
    metrics: Dict[str, float]
    baseline: Dict[str, float]
    deviations: Dict[str, Dict[str, float]]
    detail: str
    finished_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "passed": self.passed,
            "metrics": self.metrics,
            "baseline": self.baseline,
            "deviations": self.deviations,
            "detail": self.detail,
            "finished_at": iso(self.finished_at),
        }


def run_command_case(spec: Mapping[str, Any], cwd: Optional[str] = None) -> Dict[str, float]:
    """Execute a command-kind verification case; return its metrics dict."""
    if spec.get("kind") != "command":
        raise ValueError(f"unsupported revalidation kind: {spec.get('kind')!r}")
    cmd = list(spec["cmd"])
    timeout = float(spec.get("timeout", 30))
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"verification case exited {proc.returncode}: "
            f"{(proc.stderr or proc.stdout).strip()[-400:]}"
        )
    metrics: Dict[str, float] = {}
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("metrics"), dict):
            for k, v in obj["metrics"].items():
                if isinstance(v, (int, float)) and math.isfinite(float(v)):
                    metrics[str(k)] = float(v)
            break
    if not metrics:
        raise RuntimeError("verification case produced no parseable metrics JSON")
    return metrics


def compare_metrics(
    metrics: Mapping[str, float],
    baseline: Mapping[str, float],
    criteria: Mapping[str, Mapping[str, float]],
) -> Tuple[bool, Dict[str, Dict[str, float]], str]:
    """Compare fresh metrics against baseline within per-metric tolerances.

    Returns ``(passed, deviations, detail)`` where ``deviations`` maps each
    failing metric to ``{"value", "baseline", "tolerance", "abs_dev", "rel_dev"}``.
    """
    deviations: Dict[str, Dict[str, float]] = {}
    for name, base in baseline.items():
        if name not in metrics:
            deviations[name] = {
                "value": None, "baseline": float(base), "tolerance": None,
                "abs_dev": None, "rel_dev": None,
            }
            continue
        tol = float(criteria.get(name, {}).get("tolerance", 1e-6))
        value = float(metrics[name])
        scale = max(abs(float(base)), 1e-300)
        abs_dev = abs(value - float(base))
        if abs_dev > tol * scale:
            deviations[name] = {
                "value": value,
                "baseline": float(base),
                "tolerance": tol,
                "abs_dev": abs_dev,
                "rel_dev": abs_dev / scale,
            }
    passed = not deviations
    if passed:
        detail = "all metrics within tolerance"
    else:
        parts = [
            f"{k}: value={v['value']} baseline={v['baseline']} "
            f"rel_dev={v['rel_dev']:.3e} tol={v['tolerance']:.1e}"
            for k, v in deviations.items()
        ]
        detail = "out of tolerance: " + "; ".join(parts)
    return passed, deviations, detail
