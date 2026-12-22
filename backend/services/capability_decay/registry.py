"""Capability evidence registry (m34605).

JSON-persisted records of registered capabilities. Each record binds a
capability to its *evidence*: verification artifact (+sha256), baseline
metrics, acceptance criteria, the environment fingerprint at verification
time, and the revalidation spec.

Record schema (v1)::

    {
      "capability_id": "cap.alpha",
      "level": "REAL" | "MOCK" | "STUB" | "WITHHELD" | "NOT_SUPPORTED",
      "status": "VERIFIED" | "DECAYED",
      "verification": {
        "artifact": "path or null",
        "artifact_sha256": "hex or null",
        "verified_at": "ISO-8601",
        "env_fingerprint": {"python": ..., "platform": ..., "deps": {...},
                            "code_sha256": ...},
      },
      "baseline": {"metric": number},
      "criteria": {"metric": {"tolerance": relative_tolerance}},
      "revalidation": {"kind": "command", "cmd": [...], "timeout": 30},
      "code_files": ["..."],
      "decay_history": [{"at": ..., "trigger": ..., "outcome": ..., "detail": ...}],
      "last_revalidated_at": "ISO-8601 or null",
    }

Persistence layout under ``store_dir``:
- ``registry.json``     — all records (single source of truth)
- ``repair_tasks.json`` — auto-generated repair tasks
- ``events.jsonl``      — append-only audit trail of decay events / revalidations
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PERIODIC_INTERVAL_DAYS = 30.0

LEVELS = ("REAL", "MOCK", "STUB", "WITHHELD", "NOT_SUPPORTED")
STATUSES = ("VERIFIED", "DECAYED")

SCHEMA_VERSION = 1


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.astimezone(timezone.utc).isoformat() if dt is not None else None


def parse_iso(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class CapabilityRegistry:
    """In-memory + JSON-persisted capability evidence registry."""

    def __init__(self, store_dir: Path):
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self._path = self.store_dir / "registry.json"
        self._tasks_path = self.store_dir / "repair_tasks.json"
        self._events_path = self.store_dir / "events.jsonl"
        self._lock = threading.RLock()
        self._records: Dict[str, Dict[str, Any]] = {}
        self._repair_tasks: List[Dict[str, Any]] = []
        self._load()

    # ── persistence ────────────────────────────────────────────────
    def _load(self) -> None:
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                self._records = {r["capability_id"]: r for r in data.get("records", [])}
            except Exception:
                self._records = {}
        if self._tasks_path.exists():
            try:
                data = json.loads(self._tasks_path.read_text(encoding="utf-8"))
                self._repair_tasks = data.get("tasks", [])
            except Exception:
                self._repair_tasks = []

    def save(self) -> None:
        with self._lock:
            payload = {
                "schema_version": SCHEMA_VERSION,
                "saved_at": iso(utcnow()),
                "records": list(self._records.values()),
            }
            tmp = self._path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self._path)
            tasks_payload = {"schema_version": SCHEMA_VERSION, "tasks": self._repair_tasks}
            tmp2 = self._tasks_path.with_suffix(".json.tmp")
            tmp2.write_text(json.dumps(tasks_payload, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp2.replace(self._tasks_path)

    def append_event(self, event: Dict[str, Any]) -> None:
        """Append-only audit trail (one JSON object per line)."""
        with self._lock:
            with self._events_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def read_events(self, limit: int = 500) -> List[Dict[str, Any]]:
        if not self._events_path.exists():
            return []
        lines = self._events_path.read_text(encoding="utf-8").strip().splitlines()
        out = []
        for line in lines[-limit:]:
            try:
                out.append(json.loads(line))
            except Exception:
                continue
        return out

    # ── records ────────────────────────────────────────────────────
    def register(
        self,
        capability_id: str,
        level: str,
        baseline: Dict[str, float],
        criteria: Dict[str, Dict[str, float]],
        revalidation: Dict[str, Any],
        env_fingerprint: Dict[str, Any],
        code_files: Optional[List[str]] = None,
        artifact: Optional[str] = None,
        artifact_sha256: Optional[str] = None,
        verified_at: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        if level not in LEVELS:
            raise ValueError(f"unknown level {level!r}; expected one of {LEVELS}")
        at = verified_at or utcnow()
        record: Dict[str, Any] = {
            "capability_id": capability_id,
            "level": level,
            "status": "VERIFIED",
            "verification": {
                "artifact": artifact,
                "artifact_sha256": artifact_sha256,
                "verified_at": iso(at),
                "env_fingerprint": dict(env_fingerprint),
            },
            "baseline": dict(baseline),
            "criteria": {k: dict(v) for k, v in criteria.items()},
            "revalidation": dict(revalidation),
            "code_files": list(code_files or []),
            "decay_history": [],
            "last_revalidated_at": None,
        }
        with self._lock:
            self._records[capability_id] = record
            self.save()
        return record

    def get(self, capability_id: str) -> Optional[Dict[str, Any]]:
        return self._records.get(capability_id)

    def all(self) -> List[Dict[str, Any]]:
        return list(self._records.values())

    def set_status(self, capability_id: str, status: str, **fields: Any) -> Dict[str, Any]:
        rec = self._records[capability_id]
        rec["status"] = status
        for k, v in fields.items():
            rec[k] = v
        self.save()
        return rec

    # ── repair tasks ───────────────────────────────────────────────
    def open_repair_task(
        self,
        capability_id: str,
        reason: str,
        trigger: List[str],
        detail: str,
        at: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        at = at or utcnow()
        n = sum(1 for t in self._repair_tasks if t["capability_id"] == capability_id)
        task = {
            "task_id": f"repair-{capability_id}-{n + 1:03d}",
            "capability_id": capability_id,
            "reason": reason,
            "trigger": list(trigger),
            "detail": detail,
            "created_at": iso(at),
            "status": "OPEN",
            "resolved_at": None,
        }
        with self._lock:
            self._repair_tasks.append(task)
            self.save()
        return task

    def resolve_repair_tasks(self, capability_id: str, at: Optional[datetime] = None) -> int:
        at = at or utcnow()
        n = 0
        for t in self._repair_tasks:
            if t["capability_id"] == capability_id and t["status"] == "OPEN":
                t["status"] = "RESOLVED"
                t["resolved_at"] = iso(at)
                n += 1
        if n:
            self.save()
        return n

    def repair_tasks(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if status is None:
            return list(self._repair_tasks)
        return [t for t in self._repair_tasks if t["status"] == status]

    # ── periodic helper ────────────────────────────────────────────
    def is_periodically_stale(
        self,
        record: Dict[str, Any],
        now: datetime,
        interval_days: float = PERIODIC_INTERVAL_DAYS,
    ) -> bool:
        verified_at = parse_iso(record["verification"].get("verified_at"))
        if verified_at is None:
            return True
        return (now - verified_at) > timedelta(days=interval_days)
