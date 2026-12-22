"""Pre-dispatch admission hook (派单前 admission 钩子).

Given a task sheet, run the five-element detector and emit a three-tier verdict:
  pass  放行   (all five elements present)
  warn  警告   (a few missing — dispatch allowed, flagged)
  block 阻断   (too many missing — criterion not machine-computable, hold dispatch)

Thresholds are externalized in the rule set's `admission` block (C5).
The report is a plain dict (JSON-serializable) so the dispatcher can persist it.
"""
from __future__ import annotations

from typing import Any

from .detector import detect, missing_elements


def verdict_from_missing(n_missing: int, admission: dict[str, Any]) -> str:
    """Map a missing-element count to pass/warn/block using externalized thresholds."""
    if n_missing <= admission.get("pass_max_missing", 0):
        return "pass"
    if n_missing <= admission.get("warn_max_missing", 2):
        return "warn"
    return "block"


def admit(task_sheet: str, rules: dict[str, Any]) -> dict[str, Any]:
    """Run the gate. Returns the three-tier admission report."""
    detection = detect(task_sheet, rules)
    missing = missing_elements(detection)
    n_missing = len(missing)
    verdict = verdict_from_missing(n_missing, rules["admission"])
    present = [k for k, v in detection.items() if v]
    return {
        "verdict": verdict,
        "n_missing": n_missing,
        "n_present": len(present),
        "present": present,
        "missing": missing,
        "detection": detection,
        "schema_version": rules["schema_version"],
    }
