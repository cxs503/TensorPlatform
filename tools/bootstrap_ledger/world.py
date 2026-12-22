"""Machine-synthesized WORLD line for the cold-start package header.

The WORLD line used to be hand-edited and went stale silently. Now it is
generated from a live ``GET /health``: the line embeds the *measured* fetch
time (client clock at response receipt), so the gap between the printed
timestamp and the actual health measurement is bounded by the fetch itself
(acceptance: <= 60 s).

The line format is fixed and parseable::

    WORLD: YYYY-MM-DD HH:MM:SSZ health=<status> src=GET /health
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from typing import Optional, Tuple

LINE_PREFIX = "WORLD:"
LINE_FMT = "%Y-%m-%d %H:%M:%S"


def fetch_health(url: str, timeout: float = 5.0) -> Tuple[dict, datetime]:
    """GET the health endpoint.

    Returns ``(payload, fetched_at)`` where ``fetched_at`` is the UTC time the
    response was received (the measured health time).
    """
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
        fetched_at = datetime.now(timezone.utc)
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        payload = {"status": "unparseable"}
    if not isinstance(payload, dict):
        payload = {"status": "unparseable"}
    return payload, fetched_at


def synthesize_world_line(payload: dict, fetched_at: datetime) -> Tuple[str, dict]:
    """Build the WORLD line from a health payload and the measured fetch time.

    Returns ``(line, meta)``. ``meta`` carries the machine-readable fields:
    ``ts`` (ISO-8601 UTC, equals the line timestamp), ``status``, ``fetched_at``.
    """
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    ts = fetched_at.astimezone(timezone.utc)
    status = str(payload.get("status", "unknown"))
    line = f"{LINE_PREFIX} {ts.strftime(LINE_FMT)}Z health={status} src=GET /health"
    meta = {
        "ts": ts.strftime(LINE_FMT) + "Z",
        "status": status,
        "fetched_at": ts.isoformat(),
    }
    return line, meta


def parse_world_line(line: str) -> Optional[dict]:
    """Parse a WORLD line back into ``{"ts": datetime, "status": str}`` (or None)."""
    if not line.startswith(LINE_PREFIX):
        return None
    rest = line[len(LINE_PREFIX):].strip()
    parts = rest.split()
    if len(parts) < 3:
        return None
    try:
        ts = datetime.strptime(parts[0] + " " + parts[1].rstrip("Z"), LINE_FMT).replace(tzinfo=timezone.utc)
    except (ValueError, IndexError):
        return None
    status = None
    for p in parts:
        if p.startswith("health="):
            status = p[len("health="):]
    return {"ts": ts, "status": status}
