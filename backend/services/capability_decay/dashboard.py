"""Decay dashboard: real-time capability counts, alerts, repair tasks (m34605).

The snapshot is computed *from the registry* on every call (zero hand-copy):
counts by evidence level (REAL/MOCK/STUB/WITHHELD/NOT_SUPPORTED) crossed with
lifecycle status (VERIFIED/DECAYED), one alert per DECAYED capability, and the
auto-generated repair task queue.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Mapping

from .registry import LEVELS, STATUSES, iso, utcnow


def build_snapshot(
    records: List[Mapping[str, Any]],
    repair_tasks: List[Mapping[str, Any]],
    now: datetime | None = None,
) -> Dict[str, Any]:
    now = now or utcnow()
    counts_by_level: Dict[str, int] = {lv: 0 for lv in LEVELS}
    counts_by_status: Dict[str, int] = {st: 0 for st in STATUSES}
    level_status: Dict[str, Dict[str, int]] = {
        lv: {st: 0 for st in STATUSES} for lv in LEVELS
    }
    decayed: List[Dict[str, Any]] = []

    for rec in records:
        lv = rec.get("level", "WITHHELD")
        st = rec.get("status", "DECAYED")
        if lv in counts_by_level:
            counts_by_level[lv] += 1
        if st in counts_by_status:
            counts_by_status[st] += 1
        if lv in level_status and st in level_status[lv]:
            level_status[lv][st] += 1
        if st == "DECAYED":
            hist = rec.get("decay_history") or []
            last = hist[-1] if hist else {}
            decayed.append(
                {
                    "capability_id": rec["capability_id"],
                    "level": lv,
                    "last_decay_at": last.get("at"),
                    "last_trigger": last.get("trigger"),
                    "last_detail": last.get("detail"),
                }
            )

    alerts = [
        {
            "alert_id": f"decay-{d['capability_id']}",
            "kind": "CAPABILITY_DECAYED",
            "capability_id": d["capability_id"],
            "message": (
                f"capability {d['capability_id']} ({d['level']}) is DECAYED"
                + (f" via {d['last_trigger']}" if d.get("last_trigger") else "")
            ),
            "created_at": d.get("last_decay_at") or iso(now),
        }
        for d in decayed
    ]

    open_tasks = [t for t in repair_tasks if t.get("status") == "OPEN"]
    return {
        "generated_at": iso(now),
        "total": len(records),
        "counts_by_level": counts_by_level,
        "counts_by_status": counts_by_status,
        "counts_by_level_status": level_status,
        "decayed": decayed,
        "alerts": alerts,
        "repair_tasks": list(repair_tasks),
        "open_repair_tasks": len(open_tasks),
    }
