"""EvidenceChain v2 API routes.

Endpoints:
- POST /tensor/capabilities/evidence/submit  Submit evidence chain
- GET  /tensor/capabilities/evidence/{slug}  Get capability detail
- GET  /tensor/capabilities/evidence         List all capabilities
- GET  /tensor/capabilities/evidence/history/{slug}  Get upgrade history
- POST /tensor/capabilities/evidence/rollback  Trigger rollback check
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.deps import require_auth
from services.capability_evidence_chain_v2 import (
    AutoUpgradeEngine,
    CapabilityState,
    EvidenceChain,
    RollbackGuard,
    UpgradeEvent,
    EVIDENCE_LEVELS,
    UPGRADABLE_LEVELS,
    TARGET_LEVEL,
)

router = APIRouter(prefix="/tensor/capabilities/evidence", tags=["evidence-chain-v2"])
logger = logging.getLogger(__name__)

# Global engine instances (in production, these would be dependency-injected)
_engine = AutoUpgradeEngine()
_rollback = RollbackGuard()


# ── Request/Response Models ───────────────────────────────────────────

class EvidenceChainSubmitRequest(BaseModel):
    """Request model for evidence chain submission."""
    capability_slug: str = Field(..., description="Capability slug")
    criterion_id: str = Field(..., description="Criterion ID")
    criterion_result: bool = Field(..., description="Criterion result (True=pass)")
    artifact_paths: List[str] = Field(default_factory=list, description="Artifact paths")
    artifact_sha256: Dict[str, str] = Field(default_factory=dict, description="Artifact SHA256 map")
    reviewer_id: str = Field(default="", description="Reviewer ID")
    review_timestamp: str = Field(default="", description="Review timestamp")
    review_result: str = Field(default="pending", description="Review result")


class EvidenceChainSubmitResponse(BaseModel):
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


class RollbackCheckRequest(BaseModel):
    """Request model for rollback check."""
    capability_slug: str = Field(..., description="Capability slug")
    criterion_result: bool = Field(..., description="New criterion result")
    criterion_id: str = Field(..., description="Criterion ID")
    reviewer_id: str = Field(default="", description="Reviewer ID")
    review_timestamp: str = Field(default="", description="Review timestamp")


class RollbackCheckResponse(BaseModel):
    """Response model for rollback check."""
    rollback_triggered: bool
    event: Optional[dict] = None
    message: str


# ── Endpoints ─────────────────────────────────────────────────────────

@router.post("/submit", response_model=EvidenceChainSubmitResponse)
def submit_evidence_chain(
    request: EvidenceChainSubmitRequest,
    user: dict = Depends(require_auth),
):
    """Submit evidence chain for capability upgrade evaluation."""
    try:
        evidence = EvidenceChain(
            capability_slug=request.capability_slug,
            criterion_id=request.criterion_id,
            criterion_result=request.criterion_result,
            artifact_paths=request.artifact_paths,
            artifact_sha256=request.artifact_sha256,
            reviewer_id=request.reviewer_id,
            review_timestamp=request.review_timestamp,
            review_result=request.review_result,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    result = _engine.submit_evidence(evidence)
    return EvidenceChainSubmitResponse(**result)


@router.get("/{slug}", response_model=CapabilityDetailResponse)
def get_capability_detail(
    slug: str,
    user: dict = Depends(require_auth),
):
    """Get capability detail including evidence chain and upgrade history."""
    state = _engine.get_capability(slug)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Capability {slug} not found")
    return CapabilityDetailResponse(**state.to_dict())


@router.get("", response_model=CapabilityListResponse)
def list_capabilities(
    grade: Optional[str] = Query(None, description="Filter by grade"),
    user: dict = Depends(require_auth),
):
    """List all capabilities with their current grades."""
    capabilities = _engine.list_capabilities()
    if grade:
        capabilities = [c for c in capabilities if c.grade == grade]
    return CapabilityListResponse(
        count=len(capabilities),
        items=[c.to_dict() for c in capabilities]
    )


@router.get("/history/{slug}", response_model=UpgradeHistoryResponse)
def get_upgrade_history(
    slug: str,
    user: dict = Depends(require_auth),
):
    """Get upgrade history for a specific capability."""
    events = _engine.get_upgrade_history(slug)
    return UpgradeHistoryResponse(
        count=len(events),
        items=[e.to_dict() for e in events]
    )


@router.post("/rollback/check", response_model=RollbackCheckResponse)
def check_rollback(
    request: RollbackCheckRequest,
    user: dict = Depends(require_auth),
):
    """Check if rollback is needed based on new evidence."""
    state = _engine.get_capability(request.capability_slug)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Capability {request.capability_slug} not found")

    evidence = EvidenceChain(
        capability_slug=request.capability_slug,
        criterion_id=request.criterion_id,
        criterion_result=request.criterion_result,
        reviewer_id=request.reviewer_id,
        review_timestamp=request.review_timestamp,
    )

    event = _rollback.check_rollback(
        capability_slug=request.capability_slug,
        current_grade=state.grade,
        new_evidence=evidence,
    )

    if event:
        # Apply rollback
        state.grade = event.level_after
        state.upgrade_history.append(event.to_dict())
        return RollbackCheckResponse(
            rollback_triggered=True,
            event=event.to_dict(),
            message=f"Rollback triggered: {event.level_before} -> {event.level_after}",
        )
    else:
        return RollbackCheckResponse(
            rollback_triggered=False,
            message="No rollback needed",
        )


@router.get("/rollback/log", response_model=UpgradeHistoryResponse)
def get_rollback_log(
    user: dict = Depends(require_auth),
):
    """Get all rollback events."""
    events = _rollback.get_rollback_log()
    return UpgradeHistoryResponse(
        count=len(events),
        items=[e.to_dict() for e in events]
    )
