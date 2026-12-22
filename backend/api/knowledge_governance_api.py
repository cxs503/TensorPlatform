"""Knowledge Governance API — FastAPI endpoints for trust management, scanning, and export.

Endpoints:
- POST /governance/trust/{entry_id}/transition — Transition trust state
- GET /governance/trust/{entry_id} — Get trust state and history
- POST /governance/scan — Trigger repository scan
- GET /governance/scan/coverage — Get scan coverage report
- POST /governance/export — Export published knowledge for training
- GET /governance/export/stats — Get export statistics
- GET /governance/health — Health check
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.modules.knowledge_governance import (
    EpistemicExporter,
    KnowledgeScanner,
    QRBlindVerifier,
    TrustStateMachine,
    TrustState,
)

router = APIRouter(prefix="/tensor/knowledge-governance", tags=["Knowledge Governance"])

# Global instances
_trust_machine = TrustStateMachine()
_scanner = KnowledgeScanner()
_exporter: Optional[EpistemicExporter] = None


def get_exporter() -> EpistemicExporter:
    """Get or create exporter instance."""
    global _exporter
    if _exporter is None:
        _exporter = EpistemicExporter(_trust_machine)
    return _exporter


# Request/Response models

class TrustTransitionRequest(BaseModel):
    """Request to transition trust state."""
    entry_id: str = Field(..., description="Knowledge entry ID")
    to_state: str = Field(..., description="Target state: production/evidence/reviewed/published")
    actor: str = Field(..., description="Actor performing transition")
    reason: str = Field(default="", description="Reason for transition")
    evidence_hash: Optional[str] = Field(default=None, description="SHA256 of evidence bundle")


class TrustStateResponse(BaseModel):
    """Trust state response."""
    entry_id: str
    current_state: str
    history: list[dict]
    is_exportable: bool


class ScanRequest(BaseModel):
    """Request to scan repositories."""
    repo_paths: list[str] = Field(..., description="List of repository paths to scan")
    repo_names: list[str] = Field(..., description="List of repository names")
    patterns: Optional[list[str]] = Field(default=None, description="File patterns to match")


class ScanResponse(BaseModel):
    """Scan result response."""
    total_assets: int
    coverage_percent: float
    scan_timestamp: str


class ExportRequest(BaseModel):
    """Request to export published knowledge."""
    entries: list[dict] = Field(..., description="Knowledge entries to export")
    format: str = Field(default="jsonl", description="Export format: jsonl/json")


class ExportResponse(BaseModel):
    """Export result response."""
    total_exported: int
    export_path: str
    export_timestamp: str


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    trust_states: dict
    scan_coverage: float
    uptime_ms: float


# Endpoints

@router.post("/trust/{entry_id}/transition", response_model=dict)
async def transition_trust_state(request: TrustTransitionRequest):
    """Transition trust state for a knowledge entry."""
    try:
        record = _trust_machine.transition(
            entry_id=request.entry_id,
            to_state=request.to_state,
            actor=request.actor,
            reason=request.reason,
            evidence_hash=request.evidence_hash,
        )
        return {
            "ok": True,
            "entry_id": request.entry_id,
            "from_state": record.from_state,
            "to_state": record.to_state,
            "timestamp": record.timestamp,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/trust/{entry_id}", response_model=TrustStateResponse)
async def get_trust_state(entry_id: str):
    """Get trust state and history for an entry."""
    current_state = _trust_machine.get_state(entry_id)
    if current_state is None:
        raise HTTPException(status_code=404, detail="Entry not found in trust machine")

    history = _trust_machine.get_history(entry_id)
    is_exportable = current_state == TrustState.PUBLISHED.value

    return {
        "entry_id": entry_id,
        "current_state": current_state,
        "history": history,
        "is_exportable": is_exportable,
    }


@router.post("/scan", response_model=ScanResponse)
async def scan_repositories(request: ScanRequest):
    """Scan repositories for knowledge assets."""
    if len(request.repo_paths) != len(request.repo_names):
        raise HTTPException(status_code=400, detail="repo_paths and repo_names must have same length")

    assets = []
    for path, name in zip(request.repo_paths, request.repo_names):
        assets.extend(_scanner.scan_repository(path, name, request.patterns))

    coverage = _scanner.get_coverage_report()

    return {
        "total_assets": len(assets),
        "coverage_percent": coverage["coverage_percent"],
        "scan_timestamp": coverage["scan_timestamp"],
    }


@router.get("/scan/coverage", response_model=dict)
async def get_scan_coverage():
    """Get scan coverage report."""
    return _scanner.get_coverage_report()


@router.post("/export", response_model=ExportResponse)
async def export_published(request: ExportRequest):
    """Export published knowledge for AI training."""
    exporter = get_exporter()
    samples = exporter.export_published(request.entries, format=request.format)

    if not samples:
        raise HTTPException(status_code=400, detail="No published entries found for export")

    export_path = exporter.export_to_file(format=request.format)

    return {
        "total_exported": len(samples),
        "export_path": export_path,
        "export_timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/export/stats", response_model=dict)
async def get_export_stats():
    """Get export statistics."""
    exporter = get_exporter()
    return exporter.get_export_stats()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    trust_dist = _trust_machine.get_state_distribution()
    coverage = _scanner.get_coverage_report()

    return {
        "status": "healthy",
        "trust_states": trust_dist,
        "scan_coverage": coverage["coverage_percent"],
        "uptime_ms": 0.0,
    }


@router.post("/verify/qr", response_model=dict)
async def verify_qr_blind(asset_data: dict):
    """Verify asset with QR blind calculation."""
    from backend.modules.knowledge_governance.scanner import KnowledgeAsset

    asset = KnowledgeAsset(**asset_data)
    verifier = QRBlindVerifier()
    detection = verifier.detect_fabrication(asset)

    return {
        "asset_id": asset.asset_id,
        "verdict": detection["verdict"],
        "confidence": detection["confidence"],
        "issues": detection["issues"],
    }
