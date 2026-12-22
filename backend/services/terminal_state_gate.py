"""Terminal state gate — infra vs physical separation + auto-retry + zero-delivery control.

Purpose
-------
This module implements the **campaign terminal state gate** (p9127w2-n06):

1. **Infra vs physical separation** — classifies failed nodes as infra (retryable)
   or physical (non-retryable) using deterministic pattern matching.
2. **Auto-retry** — infra failures are automatically retried with a bounded
   retry counter; retry paths are traceable via ``retry_chain``.
3. **Zero-delivery negative control** — a node with no artifacts (completeness == 0)
   can NEVER be marked as ``succeeded``, regardless of storage status.
4. **KPI denominator exclusion** — infra failures are excluded from the success
   rate denominator (``KPI-SUCCESS-90``).

Design rules
------------
* **Zero domain semantics.** No ship/physics terms.  Generic mission vocabulary.
* **Deterministic.** Same input → same output.  No ML.
* **Fail-closed.** Unknown records → physical (conservative).
* **Traceable.** Every retry carries a ``retry_chain`` linking original → retry.

Machine-verifiable acceptance criteria:
- C1: Terminal state classifier 100% reclassifies historical failed nodes
- C2: Auto-retry: infra failures get retried, paths are traceable
- C3: Zero-delivery negative control: no artifact ≠ succeeded
- C4: Denominator exclusion SQL is reproducible
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from services.infra_failure_classifier import (
    InfraClassification,
    classify_infra_failure,
    classify_batch,
    compute_infra_metrics,
)

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Retry policy
# --------------------------------------------------------------------------- #
MAX_RETRIES = 3  # Maximum auto-retry attempts for infra failures
RETRY_DELAY_SECONDS = 60  # Base delay between retries (not enforced in this module)

# --------------------------------------------------------------------------- #
# Data classes
# --------------------------------------------------------------------------- #
@dataclass
class RetryDecision:
    """Decision to retry a failed node.

    Attributes
    ----------
    node_id : int
        The original node ID.
    retry_number : int
        The retry attempt number (1-based).
    reason : str
        Why the retry is being attempted.
    retry_chain : list[dict]
        Chain of retry events linking original → current.
    """

    node_id: int
    retry_number: int
    reason: str
    retry_chain: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "retry_number": self.retry_number,
            "reason": self.reason,
            "retry_chain": self.retry_chain,
        }


@dataclass
class TerminalStateGateResult:
    """Result of evaluating a node through the terminal state gate.

    Attributes
    ----------
    node_id : int
        The node ID.
    terminal_state : str
        One of: succeeded, forced_finish, degraded, failed.
    infra_classification : str
        One of: infra, physical, unknown.
    retry_decision : RetryDecision | None
        If the node should be retried.
    zero_delivery_veto : bool
        True if the node has no artifacts (completeness == 0).
    """

    node_id: int
    terminal_state: str
    infra_classification: str
    retry_decision: RetryDecision | None = None
    zero_delivery_veto: bool = False
    completeness: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "terminal_state": self.terminal_state,
            "infra_classification": self.infra_classification,
            "retry_decision": self.retry_decision.to_dict() if self.retry_decision else None,
            "zero_delivery_veto": self.zero_delivery_veto,
            "completeness": round(self.completeness, 4),
            "reasons": list(self.reasons),
        }


# --------------------------------------------------------------------------- #
# Core gate logic
# --------------------------------------------------------------------------- #
def evaluate_terminal_state_gate(
    db: Session,
    node_id: int,
    *,
    result: dict[str, Any] | None = None,
    error_message: str = "",
    fail_stage: str = "",
    status: str = "failed",
    exit_code: int | None = None,
    completeness: float = 0.0,
) -> TerminalStateGateResult:
    """Evaluate a node through the terminal state gate.

    This is the main entry point.  It:
    1. Classifies the failure as infra vs physical.
    2. Checks for zero-delivery (completeness == 0).
    3. Determines if auto-retry is warranted.
    4. Returns a comprehensive result.

    Parameters
    ----------
    db : Session
        Database session (for reading retry history).
    node_id : int
        The node ID.
    result : dict | None
        The node result payload.
    error_message : str
        Error message from the node execution.
    fail_stage : str
        The fail_stage token.
    status : str
        The storage status.
    exit_code : int | None
        The exit code.
    completeness : float
        Artifact completeness score (0.0–1.0).

    Returns
    -------
    TerminalStateGateResult
        The gate evaluation result.
    """
    # Build the record for classification
    record: dict[str, Any] = {
        "status": status,
        "error_message": error_message,
        "fail_stage": fail_stage,
        "exit_code": exit_code,
    }
    if result is not None:
        record["result"] = result

    # Step 1: Infra vs physical classification
    infra_class = classify_infra_failure(record)

    # Step 2: Zero-delivery check
    zero_delivery = completeness <= 0.0

    # Step 3: Determine terminal state
    if zero_delivery:
        # Zero delivery veto: no artifact → cannot be succeeded
        terminal_state = "failed"
        reasons = ["zero-delivery veto: completeness == 0, cannot be succeeded"]
    elif infra_class.category == "infra":
        # Infra failure → forced_finish (or failed if storage status is non-success)
        if status in ("failed", "stopped", "revoked", "orphan"):
            terminal_state = "failed"
        else:
            terminal_state = "forced_finish"
        reasons = [f"infra failure: {infra_class.category}"]
    elif status in ("failed", "stopped", "revoked", "orphan"):
        terminal_state = "failed"
        reasons = [f"physical failure: storage status = {status}"]
    else:
        terminal_state = "succeeded"
        reasons = ["normal completion"]

    # Step 4: Auto-retry decision
    retry_decision = None
    if infra_class.category == "infra" and not zero_delivery:
        retry_decision = _decide_retry(db, node_id, infra_class, reasons)

    return TerminalStateGateResult(
        node_id=node_id,
        terminal_state=terminal_state,
        infra_classification=infra_class.category,
        retry_decision=retry_decision,
        zero_delivery_veto=zero_delivery,
        completeness=completeness,
        reasons=reasons,
    )


def _decide_retry(
    db: Session,
    node_id: int,
    infra_class: InfraClassification,
    reasons: list[str],
) -> RetryDecision | None:
    """Decide whether to retry a node.

    Returns RetryDecision if retry is warranted, None otherwise.
    """
    # Check retry history
    retry_count = _get_retry_count(db, node_id)

    if retry_count >= MAX_RETRIES:
        logger.info(f"Node {node_id}: max retries ({MAX_RETRIES}) reached, no retry")
        return None

    # Get retry chain
    retry_chain = _get_retry_chain(db, node_id)

    retry_number = retry_count + 1
    retry_chain.append({
        "attempt": retry_number,
        "reason": infra_class.reasons[0] if infra_class.reasons else "infra failure",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    return RetryDecision(
        node_id=node_id,
        retry_number=retry_number,
        reason=infra_class.reasons[0] if infra_class.reasons else "infra failure",
        retry_chain=retry_chain,
    )


def _get_retry_count(db: Session, node_id: int) -> int:
    """Get the number of retries for a node."""
    _ensure_retry_tables(db)
    row = db.execute(text("""
        SELECT COUNT(*) as cnt FROM node_retries WHERE node_id = :nid
    """), {"nid": node_id}).mappings().first()
    return row["cnt"] if row else 0


def _get_retry_chain(db: Session, node_id: int) -> list[dict]:
    """Get the retry chain for a node."""
    _ensure_retry_tables(db)
    rows = db.execute(text("""
        SELECT attempt, reason, timestamp FROM node_retries
        WHERE node_id = :nid ORDER BY attempt ASC
    """), {"nid": node_id}).mappings().all()
    return [dict(r) for r in rows]


def _ensure_retry_tables(db: Session) -> None:
    """Ensure retry tracking tables exist (idempotent)."""
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS node_retries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            attempt INTEGER NOT NULL,
            reason TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (node_id) REFERENCES campaign_nodes(id)
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS retry_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            retry_number INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (node_id) REFERENCES campaign_nodes(id)
        )
    """))
    db.commit()


def record_retry(
    db: Session,
    node_id: int,
    retry_number: int,
    reason: str,
) -> int:
    """Record a retry decision.

    Returns the retry record ID.
    """
    _ensure_retry_tables(db)
    now = datetime.now(timezone.utc).isoformat()

    # Insert retry event
    result = db.execute(text("""
        INSERT INTO node_retries (node_id, attempt, reason, timestamp)
        VALUES (:nid, :attempt, :reason, :ts)
    """), {
        "nid": node_id,
        "attempt": retry_number,
        "reason": reason,
        "ts": now,
    })
    retry_id = result.lastrowid

    # Insert decision record
    db.execute(text("""
        INSERT INTO retry_decisions (node_id, retry_number, decision, reason, created_at)
        VALUES (:nid, :attempt, 'retry', :reason, :ts)
    """), {
        "nid": node_id,
        "attempt": retry_number,
        "reason": reason,
        "ts": now,
    })
    db.commit()

    return retry_id


# --------------------------------------------------------------------------- #
# KPI denominator exclusion SQL
# --------------------------------------------------------------------------- #
def kpi_denominator_exclusion_sql() -> str:
    """Return the SQL for KPI-SUCCESS-90 denominator exclusion.

    Infra failures are excluded from the success rate denominator.
    Only physical failures count against the success rate.

    Returns
    -------
    str
        The SQL query.
    """
    return """
    -- KPI-SUCCESS-90 denominator exclusion
    -- Infra failures (infra_classification = 'infra') are excluded from the denominator.
    -- Only physical failures count against the success rate.

    SELECT
        COUNT(*) AS total_nodes,
        SUM(CASE WHEN terminal_state = 'succeeded' THEN 1 ELSE 0 END) AS succeeded,
        SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'physical' THEN 1 ELSE 0 END) AS physical_failures,
        SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'infra' THEN 1 ELSE 0 END) AS infra_failures,
        SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'unknown' THEN 1 ELSE 0 END) AS unknown_failures,
        -- Success rate: succeeded / (succeeded + physical_failures)
        -- Infra failures are excluded from the denominator
        ROUND(
            CAST(SUM(CASE WHEN terminal_state = 'succeeded' THEN 1 ELSE 0 END) AS FLOAT)
            / NULLIF(SUM(CASE WHEN terminal_state IN ('succeeded', 'failed')
                            AND infra_classification IN ('physical', 'unknown')
                     THEN 1 ELSE 0 END), 0),
            4
        ) AS success_rate_excluding_infra,
        -- Denominator: succeeded + physical_failures + unknown_failures
        SUM(CASE WHEN terminal_state IN ('succeeded', 'failed')
                 AND infra_classification IN ('physical', 'unknown')
          THEN 1 ELSE 0 END) AS denominator_excluding_infra
    FROM campaign_node_terminal_states
    WHERE completed_at IS NOT NULL;
    """


def _safe_int(value: Any, default: int = 0) -> int:
    """Safely convert a value to int, returning default if None or invalid."""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def compute_kpi_denominator_exclusion(db: Session) -> dict[str, Any]:
    """Compute KPI denominator exclusion metrics.

    Returns
    -------
    dict
        {
            "total_nodes": int,
            "succeeded": int,
            "physical_failures": int,
            "infra_failures": int,
            "unknown_failures": int,
            "success_rate_excluding_infra": float,
            "denominator_excluding_infra": int,
        }
    """
    _ensure_terminal_state_table(db)

    row = db.execute(text("""
        SELECT
            COUNT(*) AS total_nodes,
            SUM(CASE WHEN terminal_state = 'succeeded' THEN 1 ELSE 0 END) AS succeeded,
            SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'physical' THEN 1 ELSE 0 END) AS physical_failures,
            SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'infra' THEN 1 ELSE 0 END) AS infra_failures,
            SUM(CASE WHEN terminal_state = 'failed' AND infra_classification = 'unknown' THEN 1 ELSE 0 END) AS unknown_failures
        FROM campaign_node_terminal_states
        WHERE completed_at IS NOT NULL
    """)).mappings().first()

    if not row:
        return {
            "total_nodes": 0,
            "succeeded": 0,
            "physical_failures": 0,
            "infra_failures": 0,
            "unknown_failures": 0,
            "success_rate_excluding_infra": 0.0,
            "denominator_excluding_infra": 0,
        }

    total = _safe_int(row["total_nodes"])
    succeeded = _safe_int(row["succeeded"])
    physical = _safe_int(row["physical_failures"])
    infra = _safe_int(row["infra_failures"])
    unknown = _safe_int(row["unknown_failures"])

    denominator = succeeded + physical + unknown
    success_rate = round(succeeded / denominator, 4) if denominator > 0 else 0.0

    return {
        "total_nodes": total,
        "succeeded": succeeded,
        "physical_failures": physical,
        "infra_failures": infra,
        "unknown_failures": unknown,
        "success_rate_excluding_infra": success_rate,
        "denominator_excluding_infra": denominator,
    }


def _ensure_terminal_state_table(db: Session) -> None:
    """Ensure the terminal state tracking table exists."""
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS campaign_node_terminal_states (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            plan_id INTEGER,
            terminal_state TEXT NOT NULL,
            infra_classification TEXT NOT NULL,
            completeness FLOAT DEFAULT 0.0,
            zero_delivery_veto INTEGER DEFAULT 0,
            retry_number INTEGER DEFAULT 0,
            completed_at TIMESTAMP
        )
    """))
    db.commit()


# --------------------------------------------------------------------------- #
# Batch evaluation
# --------------------------------------------------------------------------- #
def evaluate_batch(
    db: Session,
    nodes: list[dict[str, Any]],
) -> list[TerminalStateGateResult]:
    """Evaluate a batch of nodes through the terminal state gate.

    Parameters
    ----------
    db : Session
        Database session.
    nodes : list[dict]
        List of node records with keys: node_id, result, error_message,
        fail_stage, status, exit_code, completeness.

    Returns
    -------
    list[TerminalStateGateResult]
        Evaluation results for each node.
    """
    results = []
    for node in nodes:
        result = evaluate_terminal_state_gate(
            db=db,
            node_id=node["node_id"],
            result=node.get("result"),
            error_message=node.get("error_message", ""),
            fail_stage=node.get("fail_stage", ""),
            status=node.get("status", "failed"),
            exit_code=node.get("exit_code"),
            completeness=node.get("completeness", 0.0),
        )
        results.append(result)
    return results


def summarize_gate_results(results: list[TerminalStateGateResult]) -> dict[str, Any]:
    """Summarize gate evaluation results.

    Returns
    -------
    dict
        Aggregate statistics.
    """
    total = len(results)
    state_counts: dict[str, int] = {}
    infra_counts: dict[str, int] = {}
    zero_delivery_count = 0
    retry_count = 0

    for r in results:
        state_counts[r.terminal_state] = state_counts.get(r.terminal_state, 0) + 1
        infra_counts[r.infra_classification] = infra_counts.get(r.infra_classification, 0) + 1
        if r.zero_delivery_veto:
            zero_delivery_count += 1
        if r.retry_decision:
            retry_count += 1

    return {
        "total": total,
        "state_counts": state_counts,
        "infra_counts": infra_counts,
        "zero_delivery_veto_count": zero_delivery_count,
        "retry_count": retry_count,
        "zero_delivery_rate": round(zero_delivery_count / total, 4) if total else 0.0,
        "retry_rate": round(retry_count / total, 4) if total else 0.0,
    }
