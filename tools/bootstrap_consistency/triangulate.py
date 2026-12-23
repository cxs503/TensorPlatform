"""Pure consistency-triangle rules (no I/O, fully testable).

The triangle has three edges, each comparing two independent sources:

* R1 ``world_date_vs_db_heartbeat``: the WORLD line timestamp vs the live
  DB heartbeat. A gap beyond the frozen threshold means the line's world
  assertion no longer carries fresh evidence (stale or future-dated).
* R2 ``claimed_state_vs_aggregates``: numeric / liveness claims embedded in
  the WORLD assertion text vs the plan/node aggregates
  (R2a running-node count, R2b dispatcher-alive claim).
* R3 ``ledger_sha256``: the digest advertised by the health endpoint vs the
  digest recomputed from the ledger file bytes.

Every rule is a pure function of its inputs; thresholds come from the
prereg (``prereg/p34153w3_n06_prereg.json``) and are injected, never
hard-coded here as policy.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

# Frozen in prereg/p34153w3_n06_prereg.json (criteria_thresholds).
DEFAULT_THRESHOLDS = {
    "R1_max_abs_gap_hours": 24.0,
    "R2b_max_db_heartbeat_age_minutes": 15.0,
}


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


def triangulate(
    world: Optional[dict],
    health: Optional[dict],
    db_state: Optional[dict],
    ledger_sha_actual: Optional[str],
    now: Optional[datetime] = None,
    thresholds: Optional[dict] = None,
) -> list[dict]:
    """Run all triangle rules; return the list of drift findings.

    ``world``    parsed WORLD line (see ``worldline.parse_world_line``)
    ``health``   normalized health payload (see ``probes.probe_health``)
    ``db_state`` live campaign state (see ``probes.probe_campaign_state``)
    ``ledger_sha_actual`` recomputed sha256 of the ledger file (or None)
    ``now``      audit time (defaults to the current UTC time)

    Each finding::

        {"rule": str, "severity": "drift", "detail": str,
         "world_value": ..., "live_value": ...}
    """
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    findings: list[dict] = []

    world_ts = world.get("ts") if world else None
    db_hb = _parse_ts((db_state or {}).get("db_heartbeat"))

    # R1: WORLD date vs DB heartbeat (absolute gap, both directions)
    if world_ts is not None and db_hb is not None:
        gap = abs(world_ts - db_hb)
        limit = timedelta(hours=th["R1_max_abs_gap_hours"])
        if gap > limit:
            findings.append({
                "rule": "R1_world_date_vs_db_heartbeat",
                "severity": "drift",
                "detail": (
                    f"WORLD line timestamp {world_ts.isoformat()} differs from "
                    f"live DB heartbeat {db_hb.isoformat()} by "
                    f"{gap.total_seconds() / 3600.0:.2f} h (limit "
                    f"{th['R1_max_abs_gap_hours']} h)"
                ),
                "world_value": world_ts.isoformat(),
                "live_value": db_hb.isoformat(),
            })

    claims = (world or {}).get("claims", {})
    # R2a: claimed running-node count vs live aggregate (exact match)
    claimed_running = claims.get("running_nodes")
    live_running = (db_state or {}).get("running_nodes")
    if claimed_running is not None and live_running is not None \
            and claimed_running != live_running:
        findings.append({
            "rule": "R2a_claimed_running_nodes",
            "severity": "drift",
            "detail": (
                f"WORLD line claims running_nodes={claimed_running} but the "
                f"live plan/node aggregate reports {live_running} in-flight nodes"
            ),
            "world_value": claimed_running,
            "live_value": live_running,
        })

    # R2b: dispatcher-alive claim vs DB heartbeat age at audit time
    if claims.get("dispatcher_alive") and db_hb is not None:
        age = now - db_hb
        limit = timedelta(minutes=th["R2b_max_db_heartbeat_age_minutes"])
        if age > limit:
            findings.append({
                "rule": "R2b_claimed_dispatcher_alive",
                "severity": "drift",
                "detail": (
                    "WORLD line asserts the dispatcher heartbeat is ok, but the "
                    f"live DB heartbeat is {age.total_seconds() / 60.0:.1f} min "
                    f"old at audit time (limit "
                    f"{th['R2b_max_db_heartbeat_age_minutes']} min)"
                ),
                "world_value": "dispatcher heartbeat ok",
                "live_value": db_hb.isoformat(),
            })

    # R3: health-advertised ledger digest vs recomputed digest (exact match)
    advertised = (health or {}).get("ledger_sha256")
    if advertised and ledger_sha_actual and advertised != ledger_sha_actual:
        findings.append({
            "rule": "R3_ledger_sha256",
            "severity": "drift",
            "detail": (
                "health endpoint advertises capability-ledger sha256 "
                f"{advertised} but the ledger file recomputes to "
                f"{ledger_sha_actual}"
            ),
            "world_value": advertised,
            "live_value": ledger_sha_actual,
        })

    return findings
