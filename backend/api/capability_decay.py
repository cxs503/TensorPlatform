"""Capability decay monitoring API (m34605 / P9013W3-N02).

Endpoints (mounted at ``/api/v1``):

- ``GET  /tensor/capabilities/decay/dashboard``  — real-time counts by
  evidence level x lifecycle status, alerts, repair task queue
- ``POST /tensor/capabilities/decay/scan``       — run one detection pass
- ``POST /tensor/capabilities/decay/revalidate`` — revalidate one capability
- ``POST /tensor/capabilities/decay/cycle``      — scan -> revalidate -> dashboard
- ``GET  /tensor/capabilities/decay/events``     — append-only audit trail

The engine instance is process-global and lazily created; its store dir
defaults to ``<repo>/artifacts/capability_decay`` and can be overridden with
the ``TENSOR_DECAY_STORE_DIR`` environment variable (tests point it at tmp).
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from api.deps import require_auth

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tensor/capabilities/decay", tags=["能力腐朽监控"])

_REPO_ROOT = Path(__file__).resolve().parents[2]
_engine = None
_engine_lock = threading.Lock()


def _default_store_dir() -> Path:
    env = os.environ.get("TENSOR_DECAY_STORE_DIR")
    return Path(env) if env else _REPO_ROOT / "artifacts" / "capability_decay"


def get_engine():
    """Process-global DecayEngine (lazy, thread-safe)."""
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                from services.capability_decay import DecayEngine

                _engine = DecayEngine(_default_store_dir())
    return _engine


def reset_engine_for_tests() -> None:
    """Test hook: drop the cached engine (next call rebuilds from env)."""
    global _engine
    with _engine_lock:
        _engine = None


class RevalidateBody(BaseModel):
    capability_id: str


@router.get("/dashboard", dependencies=[Depends(require_auth)])
def decay_dashboard() -> Dict[str, Any]:
    return get_engine().dashboard()


@router.post("/scan", dependencies=[Depends(require_auth)])
def decay_scan() -> Dict[str, Any]:
    events = get_engine().scan()
    return {"events": [e.to_dict() for e in events], "count": len(events)}


@router.post("/revalidate", dependencies=[Depends(require_auth)])
def decay_revalidate(body: RevalidateBody) -> Dict[str, Any]:
    result = get_engine().revalidate(body.capability_id)
    return result.to_dict()


@router.post("/cycle", dependencies=[Depends(require_auth)])
def decay_cycle() -> Dict[str, Any]:
    return get_engine().run_cycle()


@router.get("/events", dependencies=[Depends(require_auth)])
def decay_events(limit: int = Query(200, ge=1, le=5000)) -> Dict[str, Any]:
    return {"events": get_engine().events(limit=limit)}
