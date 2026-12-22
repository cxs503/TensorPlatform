"""Staleness probing for ledger entries.

An entry is *stale* when at least one of its ``refs`` no longer exists under
the ledger root (existence probe), or when its age in days exceeds
``half_life_days`` (expiry). Staleness is a computed state, not a stored
mutation: the probe re-derives it on every run, so the ledger file itself
stays append-only.
"""
from __future__ import annotations

from pathlib import Path
from datetime import date, datetime, timezone
from typing import Iterable, Optional, Union


def probe_refs(entry, root: str) -> list:
    """Return absent or out-of-root refs; only relative paths may be evidence."""
    try:
        base = Path(root).resolve(strict=True)
        if not base.is_dir():
            return list(entry.refs)
    except (OSError, RuntimeError, ValueError):
        return list(entry.refs)

    missing = []
    for r in entry.refs:
        try:
            relative = Path(r)
            if not r or relative.is_absolute():
                missing.append(r)
                continue
            target = (base / relative).resolve(strict=True)
            target.relative_to(base)
        except (OSError, RuntimeError, ValueError):
            missing.append(r)
    return missing


def is_expired(entry, now: Optional[Union[date, datetime]] = None) -> bool:
    """True when the entry age (days) exceeds ``half_life_days``."""
    if entry.half_life_days is None:
        return False
    if now is None:
        now = datetime.now(timezone.utc).date()
    if isinstance(now, datetime):
        now = now.date()
    age_days = (now - entry.entry_date()).days
    return age_days > entry.half_life_days


def mark_stale(entries: Iterable, root: str, now: Optional[Union[date, datetime]] = None) -> dict:
    """Probe every entry; return ``{entry_id: [reason, ...]}`` for stale ones.

    Reasons: ``missing_ref:<path>`` and/or ``expired:<age>d>``.
    """
    stale: dict[str, list] = {}
    for e in entries:
        reasons = []
        for r in probe_refs(e, root):
            reasons.append(f"missing_ref:{r}")
        if is_expired(e, now):
            age = (now.date() if isinstance(now, datetime) else now) - e.entry_date()
            reasons.append(f"expired:{age.days}d")
        if reasons:
            stale[e.id] = reasons
    return stale
