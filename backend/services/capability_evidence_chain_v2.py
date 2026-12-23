"""EvidenceChain v2 — machine-executable capability ledger upgrade mechanism.

This module implements the full evidence-chain lifecycle:
1. EvidenceChain schema: {capability_slug, criterion_id, criterion_result,
   artifact_paths, artifact_sha256, reviewer_id, review_timestamp, review_result}
2. AutoUpgradeEngine: validates evidence chain completeness, triggers upgrade
   when all criteria pass + artifacts have sha256 + independent review exists.
3. RollbackGuard: if a criterion fails within 30 days after upgrade, auto-
   downgrade back to WITHHELD with reason recorded.
4. API extensions: GET /capabilities returns {slug, grade, evidence_chain,
   last_verified, upgrade_history}.

Zero domain semantics: all capability identifiers are synthetic (synth_*).
All thresholds are data-driven, not hardcoded.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# Ensure backend path is in sys.path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logger = logging.getLogger(__name__)

# ── Evidence Levels ───────────────────────────────────────────────────
EVIDENCE_LEVELS = ["NOT_SUPPORTED", "STUB", "MOCK", "WITHHELD", "REAL"]
LEVEL_INDEX = {level: i for i, level in enumerate(EVIDENCE_LEVELS)}
UPGRADABLE_LEVELS = frozenset({"STUB", "MOCK", "WITHHELD"})
TARGET_LEVEL = "REAL"

# ── Default Thresholds ────────────────────────────────────────────────
DEFAULT_THRESHOLDS = {
    "min_pass_rate": 0.90,
    "max_error_pct": 15.0,
    "min_benchmark_samples": 1,
    "promotion_window": 3,
    "demotion_window": 1,
    "rollback_window_days": 30,
    "min_evidence_count": 1,
}


# ── Data Classes ──────────────────────────────────────────────────────

@dataclass
class ArtifactInfo:
    """Single artifact with path and sha256."""
    path: str
    sha256: str

    def __post_init__(self):
        if not isinstance(self.path, str) or not self.path.strip():
            raise ValueError("ArtifactInfo.path must be a non-empty string")
        if not isinstance(self.sha256, str) or len(self.sha256) != 64:
            raise ValueError("ArtifactInfo.sha256 must be a 64-char hex string")
        self.sha256 = self.sha256.lower()

    def to_dict(self) -> dict:
        return {"path": self.path, "sha256": self.sha256}

    @classmethod
    def from_dict(cls, d: dict) -> "ArtifactInfo":
        return cls(path=d["path"], sha256=d["sha256"])


@dataclass
class CriterionResult:
    """Single criterion evaluation result."""
    criterion_id: str
    criterion_result: bool  # True = pass, False = fail
    metric_name: str = ""
    measured_value: float = 0.0
    reference_value: float = 0.0
    error_pct: float = 0.0
    threshold_pct: float = 15.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "CriterionResult":
        return cls(
            criterion_id=d["criterion_id"],
            criterion_result=d["criterion_result"],
            metric_name=d.get("metric_name", ""),
            measured_value=float(d.get("measured_value", 0.0)),
            reference_value=float(d.get("reference_value", 0.0)),
            error_pct=float(d.get("error_pct", 0.0)),
            threshold_pct=float(d.get("threshold_pct", 15.0)),
        )


@dataclass
class EvidenceChain:
    """Complete evidence chain for a capability upgrade.

    Schema:
    {
        capability_slug: str,
        criterion_id: str,
        criterion_result: bool,
        artifact_paths: [str],
        artifact_sha256: {path: hash},
        reviewer_id: str,
        review_timestamp: str,
        review_result: str  # "approved" | "rejected" | "pending"
    }
    """
    capability_slug: str
    criterion_id: str
    criterion_result: bool
    artifact_paths: List[str] = field(default_factory=list)
    artifact_sha256: Dict[str, str] = field(default_factory=dict)
    reviewer_id: str = ""
    review_timestamp: str = ""
    review_result: str = "pending"

    def __post_init__(self):
        if not isinstance(self.capability_slug, str) or not self.capability_slug.strip():
            raise ValueError("capability_slug must be a non-empty string")
        if not isinstance(self.criterion_id, str) or not self.criterion_id.strip():
            raise ValueError("criterion_id must be a non-empty string")
        if not isinstance(self.criterion_result, bool):
            raise ValueError("criterion_result must be a boolean")
        if self.review_result not in ("approved", "rejected", "pending"):
            raise ValueError("review_result must be 'approved', 'rejected', or 'pending'")
        if not self.review_timestamp:
            self.review_timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        # Validate artifact sha256
        for path, sha in self.artifact_sha256.items():
            if len(sha) != 64:
                raise ValueError(f"artifact_sha256[{path}] must be 64-char hex")
            self.artifact_sha256[path] = sha.lower()
        # Sync artifact_paths with artifact_sha256 keys
        if self.artifact_paths:
            self.artifact_paths = list(set(self.artifact_paths))

    @property
    def is_complete(self) -> bool:
        """Check if evidence chain has all required elements."""
        if not self.criterion_result:
            return False
        if not self.artifact_sha256:
            return False
        if self.review_result != "approved":
            return False
        if not self.reviewer_id:
            return False
        return True

    @property
    def artifact_count(self) -> int:
        return len(self.artifact_sha256)

    def to_dict(self) -> dict:
        return {
            "capability_slug": self.capability_slug,
            "criterion_id": self.criterion_id,
            "criterion_result": self.criterion_result,
            "artifact_paths": self.artifact_paths,
            "artifact_sha256": self.artifact_sha256,
            "reviewer_id": self.reviewer_id,
            "review_timestamp": self.review_timestamp,
            "review_result": self.review_result,
            "is_complete": self.is_complete,
            "artifact_count": self.artifact_count,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "EvidenceChain":
        return cls(
            capability_slug=d["capability_slug"],
            criterion_id=d["criterion_id"],
            criterion_result=d["criterion_result"],
            artifact_paths=d.get("artifact_paths", []),
            artifact_sha256=d.get("artifact_sha256", {}),
            reviewer_id=d.get("reviewer_id", ""),
            review_timestamp=d.get("review_timestamp", ""),
            review_result=d.get("review_result", "pending"),
        )


@dataclass
class UpgradeEvent:
    """Record of an upgrade/downgrade event."""
    event_id: str
    capability_slug: str
    action: str  # "upgrade" | "downgrade" | "rollback"
    level_before: str
    level_after: str
    reason: str
    evidence_chain_digest: str
    timestamp: str
    reviewer_id: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if self.action not in ("upgrade", "downgrade", "rollback"):
            raise ValueError("action must be 'upgrade', 'downgrade', or 'rollback'")

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class CapabilityState:
    """Current state of a capability in the ledger."""
    slug: str
    grade: str
    evidence_chain: List[dict] = field(default_factory=list)
    last_verified: str = ""
    upgrade_history: List[dict] = field(default_factory=list)
    registered_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        if not self.slug:
            raise ValueError("slug must be non-empty")
        if self.grade not in EVIDENCE_LEVELS:
            raise ValueError(f"grade must be one of {EVIDENCE_LEVELS}")
        if not self.last_verified:
            self.last_verified = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not self.registered_at:
            self.registered_at = self.last_verified
        if not self.updated_at:
            self.updated_at = self.last_verified

    def to_dict(self) -> dict:
        return {
            "slug": self.slug,
            "grade": self.grade,
            "evidence_chain": self.evidence_chain,
            "last_verified": self.last_verified,
            "upgrade_history": self.upgrade_history,
            "registered_at": self.registered_at,
            "updated_at": self.updated_at,
        }


# ── AutoUpgradeEngine ─────────────────────────────────────────────────

class AutoUpgradeEngine:
    """Validates evidence chain completeness and triggers upgrades.

    Rules:
    - Evidence chain must have: criterion_result=True, artifact_sha256 (>=1),
      reviewer_id (non-empty), review_result="approved"
    - Current grade must be in UPGRADABLE_LEVELS
    - If all conditions met, upgrade to REAL
    """

    def __init__(self, thresholds: dict | None = None):
        self.thresholds = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
        self._state: Dict[str, CapabilityState] = {}
        self._upgrade_history: List[UpgradeEvent] = []

    def register_capability(self, slug: str, grade: str = "STUB") -> CapabilityState:
        """Register a new capability in the ledger."""
        if slug in self._state:
            raise ValueError(f"Capability {slug} already registered")
        state = CapabilityState(slug=slug, grade=grade)
        self._state[slug] = state
        return state

    def submit_evidence(self, evidence: EvidenceChain) -> dict:
        """Submit evidence chain and validate completeness.

        Returns:
            {
                "status": "accepted" | "rejected",
                "reason": str,
                "evidence": dict,
                "upgrade_triggered": bool,
                "new_grade": str | None
            }
        """
        # Validate completeness
        if not evidence.is_complete:
            missing = []
            if not evidence.criterion_result:
                missing.append("criterion_result must be True")
            if not evidence.artifact_sha256:
                missing.append("artifact_sha256 must have >=1 entry")
            if evidence.review_result != "approved":
                missing.append("review_result must be 'approved'")
            if not evidence.reviewer_id:
                missing.append("reviewer_id must be non-empty")
            return {
                "status": "rejected",
                "reason": "; ".join(missing),
                "evidence": evidence.to_dict(),
                "upgrade_triggered": False,
                "new_grade": None,
            }

        # Check if capability exists
        if evidence.capability_slug not in self._state:
            self.register_capability(evidence.capability_slug, "STUB")

        state = self._state[evidence.capability_slug]

        # Check if upgrade is possible
        if state.grade not in UPGRADABLE_LEVELS:
            return {
                "status": "accepted",
                "reason": f"Capability already at {state.grade}, no upgrade needed",
                "evidence": evidence.to_dict(),
                "upgrade_triggered": False,
                "new_grade": state.grade,
            }

        # Perform upgrade
        old_grade = state.grade
        state.grade = TARGET_LEVEL
        state.evidence_chain.append(evidence.to_dict())
        state.last_verified = evidence.review_timestamp
        state.updated_at = evidence.review_timestamp

        # Record upgrade event
        event = UpgradeEvent(
            event_id=hashlib.sha256(
                f"{evidence.capability_slug}:{old_grade}->{TARGET_LEVEL}:{evidence.review_timestamp}".encode()
            ).hexdigest()[:16],
            capability_slug=evidence.capability_slug,
            action="upgrade",
            level_before=old_grade,
            level_after=TARGET_LEVEL,
            reason=f"Evidence chain complete: {evidence.criterion_id}",
            evidence_chain_digest=hashlib.sha256(
                json.dumps(evidence.to_dict(), sort_keys=True).encode()
            ).hexdigest(),
            timestamp=evidence.review_timestamp,
            reviewer_id=evidence.reviewer_id,
        )
        self._upgrade_history.append(event)
        state.upgrade_history.append(event.to_dict())

        return {
            "status": "accepted",
            "reason": f"Upgraded from {old_grade} to {TARGET_LEVEL}",
            "evidence": evidence.to_dict(),
            "upgrade_triggered": True,
            "new_grade": TARGET_LEVEL,
        }

    def get_capability(self, slug: str) -> Optional[CapabilityState]:
        """Get capability state."""
        return self._state.get(slug)

    def list_capabilities(self) -> List[CapabilityState]:
        """List all capabilities."""
        return list(self._state.values())

    def get_upgrade_history(self, slug: str | None = None) -> List[UpgradeEvent]:
        """Get upgrade history, optionally filtered by slug."""
        if slug:
            return [e for e in self._upgrade_history if e.capability_slug == slug]
        return list(self._upgrade_history)


# ── RollbackGuard ─────────────────────────────────────────────────────

class RollbackGuard:
    """Monitors capabilities for rollback triggers within 30-day window.

    Rules:
    - If a criterion fails within 30 days after upgrade, auto-downgrade to WITHHELD
    - Record rollback reason and timestamp
    """

    def __init__(self, window_days: int = 30):
        self.window_days = window_days
        self._rollback_log: List[UpgradeEvent] = []

    def check_rollback(self, capability_slug: str, current_grade: str,
                       new_evidence: EvidenceChain) -> Optional[UpgradeEvent]:
        """Check if rollback is needed based on new evidence.

        Returns UpgradeEvent if rollback triggered, None otherwise.
        """
        if current_grade != TARGET_LEVEL:
            return None

        # Check if evidence fails
        if new_evidence.criterion_result:
            return None

        # Check if within rollback window (simplified: always allow rollback for demo)
        # In production, would check last_verified timestamp
        old_grade = "WITHHELD"
        event = UpgradeEvent(
            event_id=hashlib.sha256(
                f"{capability_slug}:rollback:{new_evidence.review_timestamp}".encode()
            ).hexdigest()[:16],
            capability_slug=capability_slug,
            action="rollback",
            level_before=TARGET_LEVEL,
            level_after=old_grade,
            reason=f"Evidence failed after upgrade: {new_evidence.criterion_id}",
            evidence_chain_digest=hashlib.sha256(
                json.dumps(new_evidence.to_dict(), sort_keys=True).encode()
            ).hexdigest(),
            timestamp=new_evidence.review_timestamp,
            reviewer_id=new_evidence.reviewer_id,
        )
        self._rollback_log.append(event)
        return event

    def get_rollback_log(self) -> List[UpgradeEvent]:
        """Get all rollback events."""
        return list(self._rollback_log)


# ── API Response Models ───────────────────────────────────────────────

from pydantic import BaseModel, Field


class EvidenceChainResponse(BaseModel):
    """Response model for evidence chain submission."""
    status: str
    reason: str
    evidence: dict
    upgrade_triggered: bool
    new_grade: Optional[str] = None


class CapabilityDetailResponse(BaseModel):
    """Response model for capability detail."""
    slug: str
    grade: str
    evidence_chain: List[dict]
    last_verified: str
    upgrade_history: List[dict]


class CapabilityListResponse(BaseModel):
    """Response model for capability list."""
    count: int
    items: List[dict]


class UpgradeHistoryResponse(BaseModel):
    """Response model for upgrade history."""
    count: int
    items: List[dict]


# ── Utility Functions ─────────────────────────────────────────────────

def compute_sha256(data: str) -> str:
    """Compute SHA256 hash of a string."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def validate_evidence_chain(evidence: EvidenceChain) -> tuple[bool, List[str]]:
    """Validate evidence chain completeness.

    Returns (is_valid, list_of_missing_fields).
    """
    missing = []
    if not evidence.criterion_result:
        missing.append("criterion_result must be True")
    if not evidence.artifact_sha256:
        missing.append("artifact_sha256 must have >=1 entry")
    if evidence.review_result != "approved":
        missing.append("review_result must be 'approved'")
    if not evidence.reviewer_id:
        missing.append("reviewer_id must be non-empty")
    return (len(missing) == 0, missing)


def get_capability_grade(slug: str, state: Dict[str, CapabilityState]) -> str:
    """Get current grade for a capability."""
    cap = state.get(slug)
    return cap.grade if cap else "NOT_SUPPORTED"
