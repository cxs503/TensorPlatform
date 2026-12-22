"""Leakage detector for dispatch logs.

Detects if outcome data has leaked into feature snapshots.

Acceptance criteria
-------------------
(d) Leakage negative control: outcome mixed into features → detector alarms
    and evaluation is rejected.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from services.dispatch_log import DispatchLog, DispatchLogEntry


@dataclass
class LeakageReport:
    """Report of leakage detection results."""
    leakage_detected: bool = False
    leaked_entries: List[Dict[str, Any]] = field(default_factory=list)
    leaked_keys: Set[str] = field(default_factory=set)
    severity: str = "none"  # "none", "low", "high"

    def to_dict(self) -> dict:
        return {
            "leakage_detected": self.leakage_detected,
            "leaked_entries": self.leaked_entries,
            "leaked_keys": sorted(self.leaked_keys),
            "severity": self.severity,
        }


def detect_leakage(log: DispatchLog) -> LeakageReport:
    """Detect if outcome data has leaked into feature snapshots.

    Checks each entry's features dict for keys that match outcome keys
    from the same or subsequent entries.

    Returns
    -------
    LeakageReport
    """
    report = LeakageReport()

    # Collect all outcome keys from the log
    all_outcome_keys: Set[str] = set()
    for entry in log.entries:
        if entry.outcome is not None:
            all_outcome_keys.update(entry.outcome.keys())

    if not all_outcome_keys:
        return report  # No outcomes to check against

    # Check each entry's features for outcome key leakage
    for i, entry in enumerate(log.entries):
        if entry.features is None:
            continue

        feature_keys = set(entry.features.keys())
        # Also check nested feature values
        nested_keys = set()
        for candidate, feats in entry.features.items():
            if isinstance(feats, dict):
                nested_keys.update(feats.keys())

        # Check for leakage
        leaked = feature_keys & all_outcome_keys
        leaked_nested = nested_keys & all_outcome_keys
        all_leaked = leaked | leaked_nested

        if all_leaked:
            report.leakage_detected = True
            report.leaked_keys.update(all_leaked)
            report.leaked_entries.append({
                "index": i,
                "timestamp": entry.timestamp,
                "leaked_keys": sorted(all_leaked),
            })

    # Determine severity
    if report.leakage_detected:
        leak_ratio = len(report.leaked_entries) / max(len(log.entries), 1)
        if leak_ratio > 0.5:
            report.severity = "high"
        elif leak_ratio > 0.1:
            report.severity = "low"
        else:
            report.severity = "low"

    return report


def reject_if_leaked(report: LeakageReport) -> bool:
    """Return True if evaluation should be rejected due to leakage."""
    return report.leakage_detected and report.severity != "none"
