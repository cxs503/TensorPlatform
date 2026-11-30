"""Evidence-density scheduler API — dynamic weight allocation from evidence density.

Flag-gated: the router is mounted only when ``TP_EVIDENCE_DENSITY_SCHEDULER=1``
(default off).  The mechanism lands additively; the live dispatch path is
untouched until the platform freeze is lifted (see
``docs/evidence_density_scheduler_mechanism.md``).

Schema (migration ``104_evidence_density_scheduler.sql``):
  evidence_density_config        — versioned weight-config registry
  evidence_density_schedule_log  — append-only schedule log (self-optimisation audit)

Red-team checks:
  - a weight config must be a valid distribution (component weights sum to 1)
  - a schedule is deterministic: same pool + same config → same order
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import require_auth
from database.config import get_db
from services import evidence_density_scheduler as eds

router = APIRouter(prefix="/tensor/evidence-density", tags=["证据密度调度"])


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _active_config(db: Session) -> tuple[dict[str, float], dict[str, Any]]:
    row = db.execute(
        text("""
            SELECT version, config, signature, note, created_at
            FROM evidence_density_config WHERE active
            ORDER BY version DESC LIMIT 1
        """)
    ).mappings().first()
    if not row:
        return dict(eds.DEFAULT_CONFIG), {
            "version": 0,
            "signature": eds.config_signature(eds.DEFAULT_CONFIG),
            "note": "built-in default (no registry row yet)",
            "created_at": None,
        }
    cfg = row["config"] if isinstance(row["config"], dict) else json.loads(row["config"])
    return eds.validate_config(cfg), {
        "version": row["version"],
        "signature": row["signature"],
        "note": row["note"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


# ─────────────────────────────── config ──────────────────────────────────

class ConfigBody(BaseModel):
    config: dict[str, float] = Field(description="weight config (base/gamma/component weights)")
    note: str = Field(default="", max_length=500)


@router.get("/config", dependencies=[Depends(require_auth)])
def get_config(db: Session = Depends(get_db)):
    cfg, meta = _active_config(db)
    return {"config": cfg, "meta": meta, "defaults": dict(eds.DEFAULT_CONFIG),
            "tolerance": eds.W_TOL}


@router.put("/config", dependencies=[Depends(require_auth)])
def put_config(body: ConfigBody, db: Session = Depends(get_db), user: dict = Depends(require_auth)):
    try:
        cfg = eds.validate_config(body.config)
    except eds.ConfigError as exc:
        raise HTTPException(422, str(exc))
    version = db.execute(
        text("SELECT COALESCE(max(version), 0) + 1 FROM evidence_density_config")
    ).scalar()
    db.execute(text("UPDATE evidence_density_config SET active = FALSE WHERE active"))
    db.execute(
        text("""
            INSERT INTO evidence_density_config
                (version, config, signature, active, note, created_by)
            VALUES (:v, CAST(:config AS jsonb), :sig, TRUE, :note, :uid)
        """),
        {"v": version, "config": _dumps(cfg), "sig": eds.config_signature(cfg),
         "note": body.note, "uid": user.get("id")},
    )
    db.commit()
    return {"version": version, "config": cfg, "signature": eds.config_signature(cfg),
            "note": body.note, "active": True}


# ─────────────────────────────── schedule ────────────────────────────────

class TaskProfile(BaseModel):
    task_id: str = Field(description="task identifier")
    evidence: dict[str, Any] = Field(
        default_factory=dict,
        description="evidence profile: count/quality/coverage/need",
    )


class ScheduleBody(BaseModel):
    tasks: list[TaskProfile] = Field(min_length=1, description="task pool to schedule")
    config: dict[str, float] | None = Field(default=None, description="optional weight config")


@router.post("/schedule", dependencies=[Depends(require_auth)])
def compute_schedule(body: ScheduleBody, db: Session = Depends(get_db)):
    """Pure schedule computation: density → dynamic weight → priority order."""
    try:
        result = eds.allocate_weights(
            [{"task_id": t.task_id, "evidence": t.evidence} for t in body.tasks],
            config=body.config,
        )
    except eds.DensityError as exc:
        raise HTTPException(422, str(exc))
    # append-only audit: every computed schedule is logged (self-optimisation trace)
    db.execute(
        text("""
            INSERT INTO evidence_density_schedule_log
                (config_version, signature, pool_size, schedule)
            VALUES (:v, :sig, :n, CAST(:schedule AS jsonb))
        """),
        {"v": 0, "sig": result["signature"], "n": result["pool_size"],
         "schedule": _dumps(result["schedule"])},
    )
    db.commit()
    return result


class PoolScheduleBody(BaseModel):
    mission_ids: list[int] = Field(min_length=1, description="mission ids to build evidence profiles for")
    config: dict[str, float] | None = Field(default=None, description="optional weight config")


@router.post("/pool-schedule", dependencies=[Depends(require_auth)])
def pool_schedule(
    body: PoolScheduleBody,
    db: Session = Depends(get_db),
):
    """DB-backed pool schedule: build evidence profiles from real evidence tables.

    For each mission the evidence ``count`` is the number of published reports
    plus provenance records; ``quality``/``coverage``/``need`` are configurable
    defaults (the pure mechanism is the source of truth — this endpoint only
    demonstrates how it plugs into live data).
    """
    if not body.mission_ids:
        raise HTTPException(422, "mission_ids must be non-empty")
    tasks: list[dict[str, Any]] = []
    for mid in body.mission_ids:
        report_count = db.execute(
            text("SELECT count(*) FROM tensor_reports WHERE mission_id = :mid"),
            {"mid": mid},
        ).scalar() or 0
        prov_count = db.execute(
            text("SELECT count(*) FROM evidence_provenance WHERE mission_id = :mid"),
            {"mid": mid},
        ).scalar() or 0
        tasks.append({
            "task_id": f"m{mid}",
            "evidence": {
                "count": int(report_count) + int(prov_count),
                "quality": "REAL" if report_count else "MOCK",
                "coverage": 0.5,
                "need": 1,
            },
        })
    try:
        result = eds.allocate_weights(tasks, config=body.config)
    except eds.DensityError as exc:
        raise HTTPException(422, str(exc))
    db.execute(
        text("""
            INSERT INTO evidence_density_schedule_log
                (config_version, signature, pool_size, schedule)
            VALUES (:v, :sig, :n, CAST(:schedule AS jsonb))
        """),
        {"v": 0, "sig": result["signature"], "n": result["pool_size"],
         "schedule": _dumps(result["schedule"])},
    )
    db.commit()
    return result


# ────────────────────────────── self / Q1 ────────────────────────────────

@router.get("/self-declaration", dependencies=[Depends(require_auth)])
def self_declaration():
    """The mechanism declares itself S3 (建设) through the shared code path."""
    return eds.self_declare("evidence-density-scheduler")
