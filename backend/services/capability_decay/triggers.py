"""Decay detection triggers (m34605).

Four triggers, all evaluated per capability against the *current* world:

===================  =====================================================
trigger              condition
===================  =====================================================
``code_change``      code_sha256 of the verification case files changed
``dependency_update`` any declared dependency version changed
``environment_drift`` python version or platform changed
``periodic``         verified_at older than ``interval_days`` (default 30)
===================  =====================================================

Detection is pure and synchronous: ``scan_capability`` returns every trigger
that fired for one record. The engine's watcher thread calls it on a short
interval, which is what makes "detected within 60 s of the change" hold.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Mapping

from .fingerprint import diff_fingerprints
from .revalidator import DecayEvent
from .registry import PERIODIC_INTERVAL_DAYS, parse_iso


def scan_capability(
    record: Mapping[str, Any],
    current_fp: Mapping[str, Any],
    now: datetime,
    interval_days: float = PERIODIC_INTERVAL_DAYS,
) -> List[DecayEvent]:
    """Return all decay events for one capability record (may be empty)."""
    events: List[DecayEvent] = []
    cap_id = record["capability_id"]
    registered_fp = record.get("verification", {}).get("env_fingerprint", {}) or {}

    diffs = diff_fingerprints(registered_fp, current_fp)
    for trigger in ("code_change", "dependency_update", "environment_drift"):
        for detail in diffs.get(trigger, []):
            events.append(DecayEvent(cap_id, trigger, detail, detected_at=now))

    verified_at = parse_iso(record.get("verification", {}).get("verified_at"))
    if verified_at is None or (now - verified_at).days >= interval_days:
        age = (now - verified_at).days if verified_at else None
        events.append(
            DecayEvent(
                cap_id,
                "periodic",
                f"verification age {age}d >= {interval_days:g}d interval",
                detected_at=now,
            )
        )
    return events


def scan_all(
    records: List[Mapping[str, Any]],
    current_fps: Dict[str, Mapping[str, Any]],
    now: datetime,
    interval_days: float = PERIODIC_INTERVAL_DAYS,
) -> List[DecayEvent]:
    """Scan every record; ``current_fps`` maps capability_id -> fingerprint."""
    events: List[DecayEvent] = []
    for rec in records:
        fp = current_fps.get(rec["capability_id"])
        if fp is None:
            continue
        events.extend(scan_capability(rec, fp, now, interval_days))
    return events
