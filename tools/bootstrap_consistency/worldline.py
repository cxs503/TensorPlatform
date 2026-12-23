"""WORLD line parsing for the cold-start package header.

The cold-start package header carries a single machine-checkable line::

    WORLD: YYYY-MM-DD HH:MM:SS[Z] <assertion text>

Two generations of the line exist in the wild:

* legacy, hand-maintained, e.g.
  ``WORLD: 2026-12-23 01:49:07 dispatcher heartbeat ok (live state via
  campaign_plans/nodes tables)``
* machine-synthesized by ``tools/bootstrap_ledger/world.py``::

    WORLD: 2026-12-23 01:49:07Z health=healthy src=GET /health

The parser accepts both and extracts the machine-readable claims embedded
in the assertion text:

* ``health=<status>`` -> status claim
* ``heartbeat ok`` / ``heartbeat normal`` / ``心跳正常`` -> dispatcher-alive claim
* ``running_nodes=<n>`` -> numeric claim about in-flight nodes
* ``active_plans=<n>`` -> numeric claim about active plans

Timestamps without a trailing ``Z`` are interpreted as UTC: legacy lines
carry no timezone marker (declared limitation, see the prereg).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

LINE_PREFIX = "WORLD:"
TS_FMT = "%Y-%m-%d %H:%M:%S"

_ALIVE_MARKERS = ("heartbeat ok", "heartbeat normal", "心跳正常")
_RE_HEALTH = re.compile(r"\bhealth=([A-Za-z0-9_.-]+)")
_RE_RUNNING = re.compile(r"\brunning_nodes=(\d+)")
_RE_PLANS = re.compile(r"\bactive_plans=(\d+)")


def extract_world_line(text: str) -> tuple[Optional[str], Optional[int]]:
    """Return ``(line, lineno)`` of the first WORLD line, or ``(None, None)``."""
    for lineno, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(LINE_PREFIX):
            return line.strip(), lineno
    return None, None


def parse_world_line(line: str) -> Optional[dict]:
    """Parse a WORLD line into a dict, or ``None`` when unparseable.

    Returned dict::

        {"ts": datetime | None, "status": str | None,
         "claims": {"dispatcher_alive": bool,
                    "running_nodes": int | None,
                    "active_plans": int | None},
         "raw": str}
    """
    if not line or not line.lstrip().startswith(LINE_PREFIX):
        return None
    rest = line.lstrip()[len(LINE_PREFIX):].strip()
    parts = rest.split()
    if len(parts) < 2:
        return None
    ts: Optional[datetime] = None
    try:
        raw_ts = parts[0] + " " + parts[1]
        if raw_ts.endswith("Z"):
            raw_ts = raw_ts[:-1]
        ts = datetime.strptime(raw_ts, TS_FMT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    assertion = " ".join(parts[2:]) if len(parts) > 2 else rest
    m_health = _RE_HEALTH.search(assertion)
    m_running = _RE_RUNNING.search(assertion)
    m_plans = _RE_PLANS.search(assertion)
    lowered = assertion.lower()
    return {
        "ts": ts,
        "status": m_health.group(1) if m_health else None,
        "claims": {
            "dispatcher_alive": any(m in lowered for m in _ALIVE_MARKERS),
            "running_nodes": int(m_running.group(1)) if m_running else None,
            "active_plans": int(m_plans.group(1)) if m_plans else None,
        },
        "raw": line,
    }


def parse_bootstrap_world(bootstrap_text: str) -> Optional[dict]:
    """Locate and parse the WORLD line of a full bootstrap document."""
    line, lineno = extract_world_line(bootstrap_text)
    if line is None:
        return None
    parsed = parse_world_line(line)
    if parsed is None:
        return None
    parsed["lineno"] = lineno
    return parsed
