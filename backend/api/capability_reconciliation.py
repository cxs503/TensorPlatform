"""
Capability Reconciliation API — 能力台账自动对账与降级触发器
=============================================================
端点:
- POST /tensor/capability/reconcile/report   对账单份报告
- POST /tensor/capability/reconcile/batch    批量对账
- GET  /tensor/capability/reconcile/status   对账状态（OVERCLAIM 计数）
- GET  /tensor/capability/reconcile/log      对账日志（JSONL 读取）
- POST /tensor/capability/reconcile/reset    重置计数（测试用）

用法
----
::

    import requests

    # 对账单份报告
    resp = requests.post(
        "http://localhost:8001/tensor/capability/reconcile/report",
        json={"capability_id": "propeller.open_water", "markdown": "MOCK evidence found"},
    )

    # 查看对账状态
    resp = requests.get("http://localhost:8001/tensor/capability/reconcile/status")
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.deps import require_auth, require_role
from database.config import get_db
from services.capability_reconciler import (
    Reconciler,
    ReconciliationResult,
    reconcile_report,
    reconcile_all_reports,
)

router = APIRouter(prefix="/tensor/capability/reconcile", tags=["能力对账"])
logger = logging.getLogger(__name__)


# ── 请求/响应模型 ─────────────────────────────────────────────────────


class ReportReconcileRequest(BaseModel):
    """单份报告对账请求。"""
    capability_id: str = Field(..., description="能力 ID")
    markdown: str = Field(default="", description="报告 markdown 内容")
    summary: str = Field(default="", description="报告摘要")
    scenario_key: str | None = Field(default=None, description="场景键")
    created_at: str | None = Field(default=None, description="报告创建时间")
    evidence: list[dict[str, Any]] | None = Field(default=None, description="证据列表")
    asserted_level: str | None = Field(default=None, description="直接声明的证据等级")


class BatchReconcileRequest(BaseModel):
    """批量对账请求。"""
    reports: list[dict[str, Any]] = Field(..., description="报告列表")


class StatusResponse(BaseModel):
    """对账状态响应。"""
    overclaim_counts: dict[str, int]
    total_capabilities: int
    timestamp: str


class LogEntryResponse(BaseModel):
    """对账日志条目响应。"""
    entries: list[dict[str, Any]]
    total: int
    limit: int
    offset: int


class ResetResponse(BaseModel):
    """重置响应。"""
    reset: bool
    message: str


# ── 端点实现 ──────────────────────────────────────────────────────────


@router.post("/report", response_model=dict[str, Any])
def reconcile_single_report(
    request: ReportReconcileRequest,
    user: dict = Depends(require_auth),
):
    """
    POST /tensor/capability/reconcile/report

    对单份报告进行对账。
    """
    report_data = {
        "capability_id": request.capability_id,
        "markdown": request.markdown,
        "summary": request.summary,
        "scenario_key": request.scenario_key,
        "created_at": request.created_at,
        "evidence": request.evidence,
        "asserted_level": request.asserted_level,
    }

    try:
        result = reconcile_report(report_data)
        return {
            "status": "ok",
            "result": result.to_dict(),
            "downgrade_ticket": None,  # 单份报告不触发工单
        }
    except Exception as e:
        logger.error(f"Reconciliation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", response_model=dict[str, Any])
def reconcile_batch(
    request: BatchReconcileRequest,
    user: dict = Depends(require_auth),
):
    """
    POST /tensor/capability/reconcile/batch

    批量对账多份报告。
    """
    try:
        results = reconcile_all_reports(request.reports)
        return {
            "status": "ok",
            "results": [r.to_dict() for r in results],
            "total": len(results),
        }
    except Exception as e:
        logger.error(f"Batch reconciliation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status", response_model=StatusResponse)
def get_reconcile_status(
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """
    GET /tensor/capability/reconcile/status

    获取当前对账状态（OVERCLAIM 计数）。
    """
    reconciler = Reconciler()
    counts = reconciler.get_overclaim_counts()
    return StatusResponse(
        overclaim_counts=counts,
        total_capabilities=len(counts),
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


@router.get("/log", response_model=LogEntryResponse)
def get_reconciliation_log(
    limit: int = Query(default=100, ge=1, le=1000, description="返回条数限制"),
    offset: int = Query(default=0, ge=0, description="偏移量"),
    capability_id: str | None = Query(default=None, description="按能力 ID 过滤"),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """
    GET /tensor/capability/reconcile/log

    查询对账日志（JSONL 读取）。
    """
    log_path = Path("artifacts/capability_ledger/reconciliation_log.jsonl")

    if not log_path.exists():
        return LogEntryResponse(
            entries=[],
            total=0,
            limit=limit,
            offset=offset,
        )

    try:
        lines = log_path.read_text(encoding="utf-8").strip().split("\n")
        entries = []
        for line in lines:
            if line.strip():
                entry = json.loads(line)
                if capability_id is None or entry.get("capability_id") == capability_id:
                    entries.append(entry)

        total = len(entries)
        entries = entries[offset : offset + limit]

        return LogEntryResponse(
            entries=entries,
            total=total,
            limit=limit,
            offset=offset,
        )
    except Exception as e:
        logger.error(f"Error reading reconciliation log: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reset", response_model=ResetResponse)
def reset_reconcile_counts(
    db: Session = Depends(get_db),
    user: dict = Depends(require_role("ADMIN")),
):
    """
    POST /tensor/capability/reconcile/reset

    重置对账计数（测试用，ADMIN 权限）。
    """
    reconciler = Reconciler()
    reconciler.reset_overclaim_counts()
    return ResetResponse(
        reset=True,
        message="Reconciliation counts reset",
    )


# ── 导入 Session ──────────────────────────────────────────────────────
from sqlalchemy.orm import Session
from datetime import datetime
