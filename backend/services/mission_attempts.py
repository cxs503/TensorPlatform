"""Read-only projections of observed execution ownership intervals.

The mission and its existing claim token remain the authority. This module
never grants a claim, retries a task, or interprets domain acceptance.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

CONTRACT_VERSION = 1

_PUBLIC_COLUMNS = """
    attempt_id, attempt_number, worker_id, runner, model, session_id,
    agent_session_id, status, source, observed_at, claimed_at, started_at,
    heartbeat_at, finished_at, end_reason, fail_stage, mission_budget_used
"""


def _public_attempt(row: Any) -> dict[str, Any]:
    result = dict(row)
    for key in ("attempt_id", "agent_session_id"):
        if result[key] is not None:
            result[key] = str(result[key])
    for key in ("observed_at", "claimed_at", "started_at", "heartbeat_at", "finished_at"):
        if result[key] is not None:
            result[key] = result[key].isoformat()
    return result


def latest_attempt(db: Session, mission_id: int, organization_id: int) -> dict[str, Any] | None:
    row = db.execute(text(f"""
        SELECT {_PUBLIC_COLUMNS} FROM tensor_mission_execution_attempts
        WHERE mission_id = :mid AND organization_id = :org
        ORDER BY attempt_number DESC LIMIT 1
    """), {"mid": mission_id, "org": organization_id}).mappings().first()
    return _public_attempt(row) if row else None


def attempt_history(
    db: Session, mission_id: int, organization_id: int, *, limit: int = 50,
    before_attempt: int | None = None,
) -> dict[str, Any]:
    rows = db.execute(text(f"""
        SELECT {_PUBLIC_COLUMNS} FROM tensor_mission_execution_attempts
        WHERE mission_id = :mid AND organization_id = :org
          AND (CAST(:before AS integer) IS NULL OR attempt_number < :before)
        ORDER BY attempt_number DESC LIMIT :limit
    """), {"mid": mission_id, "org": organization_id,
           "before": before_attempt, "limit": limit + 1}).mappings().all()
    has_more = len(rows) > limit
    items = [_public_attempt(row) for row in rows[:limit]]
    return {"contract_version": CONTRACT_VERSION,
            "history_scope": "observed_claims_only", "attempts": items,
            "has_more": has_more,
            "next_before_attempt": items[-1]["attempt_number"] if has_more else None}
