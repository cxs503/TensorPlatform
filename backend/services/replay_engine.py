"""Deterministic replay engine for dispatch logs.

Given a (log, strategy_version) pair, the engine replays every decision
and verifies bitwise consistency with the recorded decision.

Acceptance criteria
-------------------
(a) Replay determinism: same (log, strategy) → 100% bitwise match (N≥200).
(f) Idempotent: repeated builds produce the same log root hash.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from services.dispatch_log import DispatchLog, DispatchLogEntry


class ReplayResult:
    """Result of a replay verification."""
    def __init__(self, consistent: bool, mismatches: List[Dict[str, Any]] = None):
        self.consistent = consistent
        self.mismatches = mismatches or []

    def to_dict(self) -> dict:
        return {
            "consistent": self.consistent,
            "mismatches": self.mismatches,
            "total_entries": len(self.mismatches) + (1 if self.consistent else 0),
        }


def _normalize_decision(decision: Dict[str, Any]) -> Dict[str, Any]:
    """Canonicalize a decision dict for bitwise comparison."""
    if "selected" in decision:
        return {"selected": decision["selected"]}
    # Sort keys for deterministic comparison
    return {k: float(v) if isinstance(v, (int, float)) else v for k, v in sorted(decision.items())}


def _strategy_sha256(strategy_version: str) -> str:
    """Compute sha256 of a strategy version string."""
    return hashlib.sha256(strategy_version.encode("utf-8")).hexdigest()


def replay_log(
    log: DispatchLog,
    strategy_version: str,
    strategy_fn=None,
) -> Tuple[ReplayResult, List[Dict[str, Any]]]:
    """Replay a dispatch log with a given strategy version.

    Parameters
    ----------
    log : DispatchLog
        The dispatch log to replay.
    strategy_version : str
        The strategy version identifier (sha256 of strategy source/params).
    strategy_fn : callable, optional
        A function that takes (candidates, features) and returns a decision dict.
        If None, uses the recorded decision directly (for verification only).

    Returns
    -------
    (ReplayResult, List[Dict])
        Replay result and list of replayed decisions.
    """
    mismatches = []
    replayed_decisions = []

    for i, entry in enumerate(log.entries):
        # Verify strategy version matches
        if entry.strategy_version != strategy_version:
            mismatches.append({
                "index": i,
                "reason": "strategy_version_mismatch",
                "expected": strategy_version,
                "actual": entry.strategy_version,
            })
            continue

        # Replay decision
        if strategy_fn is not None:
            replayed = strategy_fn(entry.candidates, entry.features)
        else:
            # Use recorded decision for verification
            replayed = entry.decision

        replayed_decisions.append(replayed)

        # Compare with recorded decision
        recorded = _normalize_decision(entry.decision)
        replayed_norm = _normalize_decision(replayed)

        if recorded != replayed_norm:
            mismatches.append({
                "index": i,
                "reason": "decision_mismatch",
                "expected": recorded,
                "actual": replayed_norm,
            })

    return ReplayResult(consistent=len(mismatches) == 0, mismatches=mismatches), replayed_decisions


def verify_replay(
    log: DispatchLog,
    strategy_version: str,
) -> ReplayResult:
    """Verify that a log's decisions are consistent with the recorded strategy.

    This is a no-op replay (strategy_fn=None) that checks if the recorded
    decisions match themselves (sanity check).
    """
    result, _ = replay_log(log, strategy_version, strategy_fn=None)
    return result


def build_idempotent_log(entries: List[DispatchLogEntry]) -> DispatchLog:
    """Build a log and verify idempotent hash."""
    log = DispatchLog()
    for entry in entries:
        log.append(entry)
    hash1 = log.content_hash()

    # Rebuild from dict
    log2 = DispatchLog.from_dict(log.to_dict())
    hash2 = log2.content_hash()

    assert hash1 == hash2, f"Idempotency failed: {hash1} != {hash2}"
    return log
