"""Read-only probes for the three consistency sources.

* P2 ``probe_health``: GET the platform health endpoint (status, version,
  capability-ledger digest).
* P3 ``probe_campaign_state``: aggregate the live campaign state through
  read-only API calls only (active plan count, in-flight node count, and a
  DB heartbeat derived from the newest update/heartbeat timestamps).
* ``compute_sha256``: digest of a ledger file's raw bytes.

No probe in this module writes anything: every network call is a GET and
every file access is a read.
"""
from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def _get_json(url: str, token: Optional[str], timeout: float) -> dict:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_ts(value) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def probe_health(health_url: str, timeout: float = 8.0) -> dict:
    """GET the health endpoint; returns a normalized payload + fetch time."""
    payload = _get_json(health_url, None, timeout)
    ledger = payload.get("capability_ledger") or {}
    return {
        "status": payload.get("status"),
        "version": payload.get("version"),
        "ledger_path": ledger.get("path"),
        "ledger_sha256": ledger.get("sha256"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


def compute_sha256(path: str | Path) -> Optional[str]:
    """sha256 of the file's raw bytes, or ``None`` when unreadable."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def probe_campaign_state(
    api_base: str,
    token: Optional[str] = None,
    timeout: float = 8.0,
    max_plans: int = 100,
) -> dict:
    """Aggregate live campaign state via read-only GET calls.

    Returns::

        {"active_plans": int | None,
         "running_nodes": int | None,
         "running_missions": int | None,
         "db_heartbeat": ISO str | None,   # max over all sources below
         "mission_heartbeat": ISO str | None,
         "plan_heartbeat": ISO str | None,
         "node_heartbeat": ISO str | None,
         "plans_capped": bool,
         "fetched_at": ISO str,
         "errors": [str, ...]}
    """
    state = {
        "active_plans": None,
        "running_nodes": None,
        "running_missions": None,
        "db_heartbeat": None,
        "mission_heartbeat": None,
        "plan_heartbeat": None,
        "node_heartbeat": None,
        "plans_capped": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "errors": [],
    }
    newest = None

    def _bump(iso: Optional[str]) -> None:
        nonlocal newest
        dt = _parse_ts(iso)
        if dt is not None and (newest is None or dt > newest):
            newest = dt

    # 1) running missions + their heartbeats (read-only overview endpoint)
    try:
        overview = _get_json(f"{api_base}/public/overview", token, timeout)
        running = overview.get("running") or []
        state["running_missions"] = len(running)
        for row in running:
            _bump(row.get("heartbeat_at"))
        state["mission_heartbeat"] = newest.isoformat() if newest else None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        state["errors"].append(f"overview: {exc}")

    # 2) active plans
    plan_ids: list[int] = []
    try:
        plans = _get_json(
            f"{api_base}/tensor/campaigns/plans?status=active&limit={max_plans}",
            token,
            timeout,
        )
        items = plans.get("items") or []
        state["active_plans"] = len(items)
        state["plans_capped"] = len(items) >= max_plans
        for row in items:
            plan_ids.append(row["id"])
            _bump(row.get("updated_at"))
        state["plan_heartbeat"] = newest.isoformat() if newest else None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        state["errors"].append(f"plans: {exc}")

    # 3) nodes of each active plan (in-flight count + newest update time)
    in_flight = 0
    nodes_seen = 0
    for pid in plan_ids:
        try:
            nodes = _get_json(
                f"{api_base}/tensor/campaigns/plans/{pid}/nodes", token, timeout
            )
        except (urllib.error.URLError, OSError, ValueError) as exc:
            state["errors"].append(f"nodes({pid}): {exc}")
            continue
        for row in nodes.get("items") or []:
            nodes_seen += 1
            if row.get("status") == "in-flight":
                in_flight += 1
            _bump(row.get("updated_at"))
    if plan_ids:
        state["running_nodes"] = in_flight
        state["node_heartbeat"] = newest.isoformat() if newest else None
    state["db_heartbeat"] = newest.isoformat() if newest else None
    state["nodes_seen"] = nodes_seen
    return state
