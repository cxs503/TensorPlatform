"""Five-element detector (五要素检测器).

Pure function: task-sheet text + compiled rules -> per-element presence booleans.
No domain semantics: only the external rule set decides what counts.
"""
from __future__ import annotations

from typing import Any


def detect(task_sheet: str, rules: dict[str, Any]) -> dict[str, bool]:
    """Return {element_name: present?} for every element in the rule set, in order."""
    text = task_sheet or ""
    out: dict[str, bool] = {}
    for name in rules["element_order"]:
        pats = rules["elements"][name]["patterns"]
        out[name] = any(p.search(text) for p in pats)
    return out


def missing_elements(detection: dict[str, bool]) -> list[str]:
    """Names of elements NOT present, in rule order."""
    return [k for k, v in detection.items() if not v]
