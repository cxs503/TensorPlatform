"""Pydantic schemas for reference_anchors API."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ReferenceAnchorCreate(BaseModel):
    """Create a reference anchor."""
    slug: str = Field(..., min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_\-\.]+$")
    value: float = Field(..., gt=-1e12, lt=1e12)
    u_ref: Optional[float] = Field(default=None, ge=0)
    u_ref_k: Optional[int] = Field(default=2, ge=1, le=6)
    method_spread: Optional[float] = Field(default=None, ge=0)
    source: Optional[str] = Field(default=None, max_length=256)
    provenance_sha256: Optional[str] = Field(default=None, max_length=64,
                                             pattern=r"^[0-9a-fA-F]{64}$")
    domain_display: Optional[str] = Field(default=None, max_length=128)


class ReferenceAnchorUpdate(BaseModel):
    """Update fields (all optional)."""
    value: Optional[float] = Field(default=None, gt=-1e12, lt=1e12)
    u_ref: Optional[float] = Field(default=None, ge=0)
    u_ref_k: Optional[int] = Field(default=None, ge=1, le=6)
    method_spread: Optional[float] = Field(default=None, ge=0)
    source: Optional[str] = Field(default=None, max_length=256)
    provenance_sha256: Optional[str] = Field(default=None, max_length=64,
                                             pattern=r"^[0-9a-fA-F]{64}$")
    domain_display: Optional[str] = Field(default=None, max_length=128)


class ReferenceAnchorResponse(BaseModel):
    """Read response."""
    id: int
    slug: str
    value: float
    u_ref: Optional[float]
    u_ref_k: Optional[int]
    method_spread: Optional[float]
    source: Optional[str]
    provenance_sha256: Optional[str]
    domain_display: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]

    class Config:
        from_attributes = True


class AdjudicatorRequest(BaseModel):
    """Input to the uncertainty floor adjudicator."""
    threshold: float = Field(..., description="Acceptance threshold (absolute)")
    u_ref: Optional[float] = Field(default=None, description="Reference uncertainty (None → GAP)")
    k: int = Field(default=2, ge=1, le=6, description="Coverage factor")


class AdjudicatorResult(BaseModel):
    """Adjudicator output."""
    verdict: str  # PASS | UNACHIEVABLE | GAP
    threshold: float
    u_ref: Optional[float]
    k: int
    effective_floor: Optional[float]  # u_ref * k if available
    explanation: str  # human-readable reason


class RetrospectiveItem(BaseModel):
    """One item from retrospective scan."""
    report_id: int
    criterion_name: str
    threshold: float
    u_ref: Optional[float]
    verdict: str  # UNACHIEVABLE | GAP
    artifact_ref: Optional[str]  # provenance sha256 or file path
    explanation: str
