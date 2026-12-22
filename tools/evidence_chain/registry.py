"""Evidence registry: append-only, machine-recomputable evidence records.

Each gate (self-consistency check, benchmark comparison) writes one record:

    {
      "check_id":   "<stable id from spec>",
      "kind":       "self_consistency" | "benchmark",
      "passed":     true | false,
      "timestamp":  "<UTC ISO-8601, injected clock — never read from wall clock
                      inside the record body so that idempotency holds>",
      "payload_sha256": "<sha256 of the canonical evidence payload>",
      "details":    {...gate-specific numbers...}
    }

The registry file is the single machine-readable source for "who ran what,
when, with what result". It is *derived* from the evidence artifact: the same
evidence + spec + clock always yields the same registry content (C6).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def canonical_sha256(obj: Any) -> str:
    """sha256 over the canonical JSON encoding (sorted keys, no whitespace)."""
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class EvidenceRegistry:
    """In-memory registry with deterministic serialization."""

    KINDS = ("self_consistency", "benchmark")

    def __init__(self, clock: Optional[str] = None) -> None:
        # clock is injected (C6 idempotency): the record timestamp must come
        # from the caller, not from time.time(), otherwise two runs differ.
        self._clock = clock
        self._records: List[Dict[str, Any]] = []

    @property
    def clock(self) -> Optional[str]:
        return self._clock

    def record(
        self,
        check_id: str,
        kind: str,
        passed: bool,
        payload: Any,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if kind not in self.KINDS:
            raise ValueError(f"unknown evidence kind: {kind!r}")
        rec = {
            "check_id": check_id,
            "kind": kind,
            "passed": bool(passed),
            "timestamp": self._clock,
            "payload_sha256": canonical_sha256(payload),
            "details": details or {},
        }
        self._records.append(rec)
        return rec

    @property
    def records(self) -> List[Dict[str, Any]]:
        return list(self._records)

    def all_passed(self) -> bool:
        return all(r["passed"] for r in self._records) and len(self._records) > 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": "1.0",
            "clock": self._clock,
            "records": self._records,
            "all_passed": self.all_passed(),
        }

    def dump(self, path: Path) -> str:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(self.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)
        path.write_text(blob + "\n", encoding="utf-8")
        return canonical_sha256(self.to_dict())

    @staticmethod
    def load(path: Path) -> "EvidenceRegistry":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        reg = EvidenceRegistry(clock=data.get("clock"))
        reg._records = list(data.get("records", []))
        return reg
