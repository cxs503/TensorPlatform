"""Structured entry model for the bootstrap ledger.

An entry is the atomic unit of the ledger::

    {id, date, scope, trigger, text, refs, half_life_days, sup}

* ``id``             stable identifier, e.g. ``e-2026-11-03-001``
* ``date``           ISO date the entry was written (``YYYY-MM-DD``)
* ``scope``          synthetic domain name the entry belongs to (e.g. ``Foobar``)
* ``trigger``        why the entry exists (``manual`` / ``incident`` / ``campaign``)
* ``text``           the entry body (single paragraph)
* ``refs``           paths (relative to the ledger root) the entry depends on
* ``half_life_days`` after this many days the entry is considered expired
                     (``None`` = never expires)
* ``sup``            id of the entry that superseded this one (``None`` = active)

The ledger file is append-only: entries are never deleted or rewritten.
Invalidation and merging happen by setting ``sup`` on the older member of a
duplicate cluster; the audit trail stays intact.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date as _date
from pathlib import Path
from typing import Any, Optional

SCHEMA_VERSION = "bootstrap-ledger/1.0"

REQUIRED_KEYS = ("id", "date", "scope", "trigger", "text", "refs", "half_life_days", "sup")


@dataclass(frozen=True)
class Entry:
    id: str
    date: str
    scope: str
    trigger: str
    text: str
    refs: tuple = field(default_factory=tuple)
    half_life_days: Optional[int] = None
    sup: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date,
            "scope": self.scope,
            "trigger": self.trigger,
            "text": self.text,
            "refs": list(self.refs),
            "half_life_days": self.half_life_days,
            "sup": self.sup,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Entry":
        missing = [k for k in REQUIRED_KEYS if k not in d]
        if missing:
            raise ValueError(f"entry {d.get('id', '?')}: missing keys {missing}")
        return cls(
            id=str(d["id"]),
            date=str(d["date"]),
            scope=str(d["scope"]),
            trigger=str(d["trigger"]),
            text=str(d["text"]),
            refs=tuple(str(r) for r in d["refs"]),
            half_life_days=d["half_life_days"],
            sup=d["sup"],
        )

    def entry_date(self) -> _date:
        return _date.fromisoformat(self.date)

    def is_active(self) -> bool:
        return self.sup is None


def canonical_bytes(d: dict) -> bytes:
    """Canonical JSON encoding of an entry dict (stable across runs)."""
    return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def entry_sha256(d: dict) -> str:
    """sha256 hex digest of the canonical encoding of an entry dict."""
    return hashlib.sha256(canonical_bytes(d)).hexdigest()


def load_ledger(path: str | Path) -> list:
    """Load a ledger JSON file (a list of entry dicts) into Entry objects."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "entries" in raw:
        raw = raw["entries"]
    if not isinstance(raw, list):
        raise ValueError(f"{path}: ledger must be a JSON list of entries (or an object with 'entries')")
    entries = [Entry.from_dict(d) for d in raw]
    ids = [e.id for e in entries]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate entry ids present")
    return entries


def save_ledger(path: str | Path, entries: list, schema_version: str = SCHEMA_VERSION) -> None:
    """Write the ledger back as JSON (append-only: order preserved, nothing dropped)."""
    payload: dict[str, Any] = {"schema_version": schema_version, "entries": [e.to_dict() for e in entries]}
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
