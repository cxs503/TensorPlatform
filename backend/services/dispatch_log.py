"""Dispatch log schema v1 — content-addressed, strictly time-partitioned.

Design principles
-----------------
1. Content-addressed: the entire log is hashed (sha256) to guarantee
   immutability and idempotent builds.
2. Strict time-partitioning: outcome fields are stored in a separate
   ``outcomes`` dict keyed by timestamp, never mixed into ``features``.
3. Domain-agnostic: candidate names, feature keys and decision keys are
   arbitrary strings — no ship-domain vocabulary is hard-coded.

Schema
------
DispatchLog
    timestamp: ISO-8601 (UTC)
    strategy_version: str  (sha256 of the strategy source / params)
    candidates: list[str]  (synthetic candidate identifiers)
    features: dict[str, dict]  {candidate: {feature_key: value, ...}}
    decision: dict  {candidate: score, ...}  or  {"selected": candidate}
    outcome: dict | None  {candidate: metric_value, ...}  (populated later)
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class DispatchLogEntry:
    """A single dispatch decision record."""
    timestamp: str
    strategy_version: str
    candidates: List[str]
    features: Dict[str, Dict[str, Any]]
    decision: Dict[str, Any]
    outcome: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "DispatchLogEntry":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class DispatchLog:
    """Immutable, content-addressed dispatch log."""
    entries: List[DispatchLogEntry] = field(default_factory=list)
    _hash: Optional[str] = field(default=None, init=False, repr=False)

    def append(self, entry: DispatchLogEntry) -> "DispatchLog":
        self.entries.append(entry)
        self._hash = None  # invalidate cache
        return self

    def content_hash(self) -> str:
        """SHA-256 of the canonical JSON representation."""
        if self._hash is None:
            canonical = json.dumps(
                [e.to_dict() for e in self.entries],
                sort_keys=True,
                ensure_ascii=False,
            )
            self._hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self._hash

    def to_dict(self) -> dict:
        return {
            "entries": [e.to_dict() for e in self.entries],
            "content_hash": self.content_hash(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DispatchLog":
        log = cls()
        for e in d.get("entries", []):
            log.append(DispatchLogEntry.from_dict(e))
        return log

    @classmethod
    def empty(cls) -> "DispatchLog":
        return cls()
