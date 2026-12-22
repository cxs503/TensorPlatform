"""Trust state machine — four-state gradient for knowledge governance.

States:
- production: Entry exists in production environment
- evidence: Entry has evidence chain (sha256 traceable)
- reviewed: Entry passed independent review (producer cannot self-review)
- published: Entry approved for AI training set export

Transitions:
production → evidence → reviewed → published
Any state can be downgraded, but upgrades require explicit validation.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class TrustState(str, Enum):
    PRODUCTION = "production"
    EVIDENCE = "evidence"
    REVIEWED = "reviewed"
    PUBLISHED = "published"


class TrustTransitionError(Exception):
    """Raised when a trust state transition is invalid."""
    pass


@dataclass
class TrustRecord:
    """Record of a trust state transition."""
    entry_id: str
    from_state: Optional[str]
    to_state: str
    timestamp: str
    actor: str  # Who triggered the transition
    reason: str
    evidence_hash: Optional[str] = None  # sha256 of evidence bundle

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "from_state": self.from_state,
            "to_state": self.to_state,
            "timestamp": self.timestamp,
            "actor": self.actor,
            "reason": self.reason,
            "evidence_hash": self.evidence_hash,
        }


class TrustStateMachine:
    """Manages trust state transitions for knowledge entries.

    Enforces:
    - Linear upgrade path: production → evidence → reviewed → published
    - Producer cannot self-review (actor != producer)
    - Evidence hash verification for evidence→reviewed transition
    - Audit trail for all transitions
    """

    # Valid upgrade transitions
    VALID_UPGRADES = {
        TrustState.PRODUCTION: TrustState.EVIDENCE,
        TrustState.EVIDENCE: TrustState.REVIEWED,
        TrustState.REVIEWED: TrustState.PUBLISHED,
    }

    def __init__(self):
        self._states: dict[str, str] = {}  # entry_id -> current state
        self._records: list[TrustRecord] = []
        self._producers: dict[str, str] = {}  # entry_id -> producer_id

    def set_producer(self, entry_id: str, producer_id: str) -> None:
        """Register the producer of an entry."""
        self._producers[entry_id] = producer_id

    def get_state(self, entry_id: str) -> Optional[str]:
        """Get current trust state for an entry."""
        return self._states.get(entry_id)

    def transition(
        self,
        entry_id: str,
        to_state: str,
        actor: str,
        reason: str = "",
        evidence_hash: Optional[str] = None,
    ) -> TrustRecord:
        """Execute a trust state transition.

        Args:
            entry_id: Knowledge entry identifier
            to_state: Target state (production/evidence/reviewed/published)
            actor: Who is performing the transition
            reason: Reason for transition
            evidence_hash: sha256 of evidence bundle (required for evidence→reviewed)

        Returns:
            TrustRecord documenting the transition

        Raises:
            TrustTransitionError: If transition is invalid
        """
        to_enum = TrustState(to_state)
        from_state = self._states.get(entry_id)
        from_enum = TrustState(from_state) if from_state else None

        # Check self-review prohibition
        if to_enum == TrustState.REVIEWED:
            producer = self._producers.get(entry_id)
            if producer and actor == producer:
                raise TrustTransitionError(
                    f"Producer '{producer}' cannot self-review entry '{entry_id}'"
                )

        # Entries must begin in production; upgrades cannot skip states.
        if from_enum is None:
            if to_enum != TrustState.PRODUCTION:
                raise TrustTransitionError("Initial state must be production")
        else:
            order = tuple(TrustState)
            if (order.index(to_enum) > order.index(from_enum)
                    and self.VALID_UPGRADES.get(from_enum) != to_enum):
                raise TrustTransitionError(
                    f"Invalid trust upgrade: {from_enum.value} → {to_enum.value}"
                )

        # Evidence hash required for evidence→reviewed
        if from_enum == TrustState.EVIDENCE and to_enum == TrustState.REVIEWED:
            if not evidence_hash:
                raise TrustTransitionError(
                    "Evidence hash required for evidence→reviewed transition"
                )

        # Record transition
        record = TrustRecord(
            entry_id=entry_id,
            from_state=from_state,
            to_state=to_state,
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor=actor,
            reason=reason,
            evidence_hash=evidence_hash,
        )

        self._states[entry_id] = to_state
        self._records.append(record)

        return record

    def get_history(self, entry_id: str) -> list[dict]:
        """Get full transition history for an entry."""
        return [r.to_dict() for r in self._records if r.entry_id == entry_id]

    def verify_producer_not_self_review(self, entry_id: str, actor: str) -> bool:
        """Check if actor is allowed to review this entry."""
        producer = self._producers.get(entry_id)
        return producer is None or actor != producer

    def get_exportable_entries(self) -> list[str]:
        """Get entries eligible for AI training export (published state)."""
        return [
            entry_id for entry_id, state in self._states.items()
            if state == TrustState.PUBLISHED
        ]

    def get_state_distribution(self) -> dict[str, int]:
        """Get count of entries in each state."""
        dist = {s.value: 0 for s in TrustState}
        for state in self._states.values():
            dist[state] = dist.get(state, 0) + 1
        return dist
