"""Reference anchors API — CRUD + adjudicator + retrospective scan.

Domain-neutral: no ship-domain vocabulary lives in this module.
All domain semantics are injected via API payloads / external artifacts.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import require_auth
from api.domain.tensor_common import resolved_org
from database.config import get_db
from models.reference_anchors import ReferenceAnchor
from schemas.reference_anchors import (
    AdjudicatorRequest,
    AdjudicatorResult,
    ReferenceAnchorCreate,
    ReferenceAnchorResponse,
    ReferenceAnchorUpdate,
)
from services.reference_uq_adjudicator import adjudicate
from services.reference_uq_retrospective import (
    count_unachievable_by_verdict,
    scan_reports_for_unachievable,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reference-anchors", tags=["Reference Anchors"])


# ── CRUD Endpoints ──────────────────────────────────────────────────────


@router.post("", response_model=ReferenceAnchorResponse, status_code=201)
def create_anchor(
    body: ReferenceAnchorCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Create a reference anchor."""
    # Check for duplicate slug
    existing = db.execute(
        text("SELECT id FROM reference_anchors WHERE slug = :slug"),
        {"slug": body.slug},
    ).mappings().first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Slug '{body.slug}' already exists")

    anchor = ReferenceAnchor(
        slug=body.slug,
        value=body.value,
        u_ref=body.u_ref,
        u_ref_k=body.u_ref_k,
        method_spread=body.method_spread,
        source=body.source,
        provenance_sha256=body.provenance_sha256,
        domain_display=body.domain_display,
    )
    db.add(anchor)
    db.commit()
    db.refresh(anchor)
    return anchor.to_dict()


@router.get("", response_model=List[ReferenceAnchorResponse])
def list_anchors(
    slug: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """List reference anchors with optional filters."""
    filters = []
    params: dict[str, Any] = {"limit": min(max(limit, 1), 200)}

    if slug:
        filters.append("slug = :slug")
        params["slug"] = slug
    if source:
        filters.append("source = :source")
        params["source"] = source

    where = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = db.execute(
        text(f"SELECT * FROM reference_anchors {where} ORDER BY created_at DESC LIMIT :limit"),
        params,
    ).mappings().all()
    return [r.__dict__ | {"_sa_instance_state": None} for r in rows]


@router.get("/{slug}", response_model=ReferenceAnchorResponse)
def get_anchor(
    slug: str,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Get a reference anchor by slug."""
    row = db.execute(
        text("SELECT * FROM reference_anchors WHERE slug = :slug"),
        {"slug": slug},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Anchor '{slug}' not found")
    return row.__dict__ | {"_sa_instance_state": None}


@router.put("/{slug}", response_model=ReferenceAnchorResponse)
def update_anchor(
    slug: str,
    body: ReferenceAnchorUpdate,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Update a reference anchor."""
    row = db.execute(
        text("SELECT * FROM reference_anchors WHERE slug = :slug"),
        {"slug": slug},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Anchor '{slug}' not found")

    update_fields = []
    params: dict[str, Any] = {"slug": slug}
    for field in ["value", "u_ref", "u_ref_k", "method_spread", "source",
                  "provenance_sha256", "domain_display"]:
        val = getattr(body, field, None)
        if val is not None:
            update_fields.append(f"{field} = :{field}")
            params[field] = val

    if update_fields:
        update_fields.append("updated_at = now()")
        db.execute(
            text(f"UPDATE reference_anchors SET {', '.join(update_fields)} WHERE slug = :slug"),
            params,
        )
        db.commit()

    # Return updated row
    row = db.execute(
        text("SELECT * FROM reference_anchors WHERE slug = :slug"),
        {"slug": slug},
    ).mappings().first()
    return row.__dict__ | {"_sa_instance_state": None}


@router.delete("/{slug}", status_code=204)
def delete_anchor(
    slug: str,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Delete a reference anchor."""
    result = db.execute(
        text("DELETE FROM reference_anchors WHERE slug = :slug"),
        {"slug": slug},
    )
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail=f"Anchor '{slug}' not found")


# ── Adjudicator Endpoint ───────────────────────────────────────────────


@router.post("/adjudicate", response_model=AdjudicatorResult)
def post_adjudicate(
    body: AdjudicatorRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Adjudicate whether a criterion is achievable given the uncertainty floor.

    Input: (threshold, u_ref, k)
    Output: PASS | UNACHIEVABLE | GAP + explanation
    """
    result = adjudicate(
        threshold=body.threshold,
        u_ref=body.u_ref,
        k=body.k,
    )
    return result


@router.get("/adjudicate", response_model=AdjudicatorResult)
def get_adjudicate(
    threshold: float = Query(..., description="Acceptance threshold"),
    u_ref: Optional[float] = Query(default=None, description="Reference uncertainty"),
    k: int = Query(default=2, ge=1, le=6, description="Coverage factor"),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """GET variant of adjudicate endpoint."""
    result = adjudicate(threshold=threshold, u_ref=u_ref, k=k)
    return result


# ── Retrospective Scan Endpoint ────────────────────────────────────────


@router.get("/retrospective", response_model=List[Dict[str, Any]])
def get_retrospective(
    limit: int = Query(default=100, ge=1, le=500, description="Max reports to scan"),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Scan historical reports for unachievable criteria."""
    return scan_reports_for_unachievable(db, limit=limit)


@router.get("/retrospective/summary", response_model=Dict[str, int])
def get_retrospective_summary(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Summary count of unachievable criteria by verdict type."""
    return count_unachievable_by_verdict(db, limit=limit)
