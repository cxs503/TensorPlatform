"""Tensor console: dev missions — autonomous agent development tasks.

Protocol (agent = host daemon authenticated as a real platform user):
  POST /tensor/missions                   -> queue a mission (session + plan event)
  POST /tensor/missions/claim             -> atomic claim ({claimed:false} when idle)
  POST /tensor/missions/{id}/start        -> claimed -> running
  POST /tensor/missions/{id}/heartbeat    -> 15s liveness + progress; stop order
  POST /tensor/missions/{id}/complete     -> terminal, or awaiting_acceptance
                                             (+ pending dev_acceptance approval row)
  POST /tensor/missions/{id}/stop         -> owner stop-payment (terminal 'stopped')
  POST /tensor/missions/{id}/reclaim      -> daemon-restart recovery for own claim
Stale claims (heartbeat > 240s) are reaped inside claim and, when enabled,
by the resident mission supervisor even when the queue is idle. Acceptance is
decided by ADMIN through the shared approval queue (kind=dev_acceptance).
"""
from __future__ import annotations

import json
import logging
import os
import re
import uuid
from typing import Any

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import require_auth, require_role
from services.budget_accounting import (
    as_mapping,
    budget_used_for_row,
    dumps as _budget_dumps,
    record_budget_used,
)
from services.factory_profile import get_factory_profile, validate_projects, validate_base_ref, require_factory_agent
from api.domain.tensor_common import append_event, insert_event_row, next_event_seq, resolved_org
from database.config import get_db
from services.criteria_computability import gate_reject_mission, check_computability
from services.breakthrough_admission import (
    admission_decision,
    exemption_guard,
    requires_admission,
)
from services.mission_reports import archive_mission_report
from services.mission_acceptance import (
    AcceptanceCriteriaError,
    acceptance_criteria_sha256,
    canonicalize_acceptance_criteria,
    verify_frozen_acceptance_criteria,
)
from services.mission_attempts import attempt_history, latest_attempt
from services.resident_binding import resident_binding
from services.criteria_computability import check_exchange_binding
from services.mission_supervision import reap_stale_missions


# 2026-11-03 事故：后端停摆（04:48）→ 复活（04:50:41）后首个 claim 的 lazy-reap
# 把停摆期心跳静默的 22 张健康在飞单批量收割成 agent_lost（m49 同型复发）。
# 修法：进程启动 _CLAIM_REAP_BOOT_GRACE 内 :reap_ready=false，跳过收割——
# 停摆期的静默不是 agent 的错；真死 daemon 由宽限后的首个 claim 检出
# （只延后误报，不放过真死）。
_CLAIM_REAP_BOOT_AT = datetime.now(timezone.utc)
_CLAIM_REAP_BOOT_GRACE = timedelta(seconds=300)


def write_mission_supervision_event(db, session_id: int, payload: dict) -> None:
    """Adapt lease supervision to the existing single session-event writer.

    append_event's legacy collision retry can roll back the caller's entire
    transaction. Settlement instead locks the sequence and propagates failure,
    so the mission, session, lifecycle record and event commit together.
    """
    db.execute(text("SELECT pg_advisory_xact_lock(:sid)"), {"sid": session_id})
    insert_event_row(db, session_id, next_event_seq(db, session_id), "decision", payload)


router = APIRouter(prefix="/tensor/missions", tags=["开发任务"])

DEFAULT_BUDGET = {"max_tool_calls": 600, "max_wall_seconds": 86400, "max_tokens": 50_000_000}  # 2026-11-18 owner 令资源全放开
# G-A 单一契约源（docs/architecture/migration_disposition_2026-11.md §3）：
# 词表从 backend/contracts/mission_status_vocab.v1.json 派生，与 086+095 的 DB CHECK
# 终态由 backend/tests/test_status_contracts.py 对拍锁定。
from api.domain.status_contracts import mission_status_contract as _msc

MISSION_STATUSES = tuple(_msc()["statuses"])
TERMINAL = tuple(_msc()["terminal"])


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return value.isoformat()


def _mission_row(r: Any) -> dict[str, Any]:
    return {
        "id": r["id"],
        "goal": r["goal"],
        "repo": r["repo"],
        "base_ref": r["base_ref"],
        "co_repos": list(r["co_repos"] or []) if r.get("co_repos") is not None else None,
        "parent_mission_id": r.get("parent_mission_id"),
        "budget": r["budget"] or {},
        "runner": r["runner"],
        "origin": r["origin"],
        "model": r.get("model"),
        "agent_session_id": str(r["agent_session_id"]) if r.get("agent_session_id") else None,
        "worker_role": r.get("worker_role"),
        "report_id": r.get("report_id"),
        "report_owed": bool(r.get("report_owed")),
        "campaign_id": r.get("campaign_id"),
        "campaign_phase": r.get("campaign_phase"),
        "status": r["status"],
        "claimed_by": r["claimed_by"],
        "session_id": r["session_id"],
        "result": r["result"] or {},
        # FP15-BUDGET-ACCOUNTING: 预算记账必须 API 可见，否则终局裁决不可复核
        "budget_used": r.get("budget_used") or {},
        "fail_stage": r.get("fail_stage"),
        "created_by": r["created_by"],
        "created_at": _iso(r["created_at"]) if r.get("created_at") else None,
        "heartbeat_at": _iso(r["heartbeat_at"]) if r.get("heartbeat_at") else None,
        "finished_at": _iso(r["finished_at"]) if r.get("finished_at") else None,
        "task_key": r.get("task_key"),
        "acceptance_criteria": r.get("acceptance_criteria") or [],
        "acceptance_criteria_sha256": r.get("acceptance_criteria_sha256"),
        "acceptance_criteria_frozen_at": _iso(r.get("acceptance_criteria_frozen_at")),
        "acceptance_criteria_version": r.get("acceptance_criteria_version") or 1,
        "acceptance_criteria_freeze_source": r.get("acceptance_criteria_freeze_source") or "legacy_unfrozen",
        "acceptance_criteria_integrity": (
            "verified" if r.get("acceptance_criteria_frozen_at") is not None
            and verify_frozen_acceptance_criteria(
                r.get("acceptance_criteria") or [], r.get("acceptance_criteria_sha256")
            ) else "inconclusive"
        ),
        "acceptance_criteria_status": (
            "declared" if r.get("acceptance_criteria")
            and r.get("acceptance_criteria_freeze_source") == "mission_created"
            and r.get("acceptance_criteria_frozen_at") is not None
            and verify_frozen_acceptance_criteria(
                r.get("acceptance_criteria") or [], r.get("acceptance_criteria_sha256")
            )
            else "legacy_frozen_at_start" if r.get("acceptance_criteria")
            and r.get("acceptance_criteria_freeze_source") == "legacy_start"
            and r.get("acceptance_criteria_frozen_at") is not None
            and verify_frozen_acceptance_criteria(
                r.get("acceptance_criteria") or [], r.get("acceptance_criteria_sha256")
            )
            else "not_declared" if not r.get("acceptance_criteria")
            else "legacy_unverified"
        ),
    }


def _load_mission(db: Session, mission_id: int, user: dict | None = None, *, lock: bool = False) -> Any:
    row = db.execute(
        text("""
            SELECT id, organization_id, goal, repo, base_ref, co_repos,
                   parent_mission_id, budget, runner, origin, task_key,
                   model, agent_session_id, worker_role, campaign_id, campaign_phase, status, claim_token, claimed_by, session_id, result,
                   budget_used, fail_stage, created_by, created_at, heartbeat_at,
                   finished_at, report_id, report_owed, acceptance_criteria, acceptance_criteria_sha256,
                   acceptance_criteria_frozen_at, acceptance_criteria_version,
                   acceptance_criteria_freeze_source
            FROM tensor_dev_missions WHERE id = :mid
        """ + (" FOR UPDATE" if lock else "")),
        {"mid": mission_id},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="mission not found")
    if user is not None and int(row["organization_id"]) != resolved_org(None, user, db):
        raise HTTPException(status_code=404, detail="mission not found")
    return row


# ───────────────────────── create / list / detail ─────────────────────────

class MissionCreate(BaseModel):
    # 4000 上限对常驻记忆 mission 天生太紧（goal 本体 + 注入的身份/工作记忆/
    # 事实账本尾部三件套合计 ~4-5k，2026-10-19 m50 派发实测 422）。DB 列为
    # text，上限是纯校验层约束——放到 12k，注入量仍由 dispatch_helper 行数
    # 上界（40/200/5 行）有界。
    goal: str = Field(min_length=10, max_length=12000)
    repo: str = Field(min_length=2, max_length=120)
    base_ref: str = Field(default="main", min_length=1, max_length=120)
    # cross-project composition: extra repos the mission's worktree set covers
    co_repos: list[str] | None = None
    budget: dict[str, Any] = Field(default_factory=dict)
    runner: str = Field(default="openhands", pattern="^(openhands|native)$")
    origin: str = Field(default="owner", pattern="^(owner|agent)$")
    model: str | None = Field(default=None, min_length=2, max_length=64)
    organization_id: int | None = Field(default=None, ge=1)
    worker_role: str | None = Field(default=None, pattern="^(platform|data|models|applications|infrastructure|verifier|strategy)$")
    # LOCAL PATCH: 允许常驻 agent 领取"未指派"的任务（网页/接口直接建的 mission 没带 session）
    claim_unassigned: bool = False
    agent_session_id: uuid.UUID | None = None
    task_key: str | None = Field(default=None, min_length=2, max_length=120, pattern="^[a-zA-Z0-9_.:-]+$")
    # ── 攻关准入门（IN59-A1）：难度≥3 或 research 类任务进编码环前三要素齐备 ──
    # 三要素：problem_definition（问题树≥3）/ baseline（现状+差距）/ acceptance_criteria（可机检）
    # 普通工程单可显式声明豁免（exemption_declared）；科研任务不得借它绕门。
    difficulty: int | None = Field(default=None, ge=1, le=5)
    task_class: str | None = Field(default=None, pattern="^(research|engineering)$")
    problem_tree: list[str] | None = None
    baseline_summary: str | None = Field(default=None, max_length=4000)
    baseline_gap: str | None = Field(default=None, max_length=4000)
    acceptance_criteria: list[dict[str, Any]] | None = None
    exemption_declared: bool = False


@router.get("/resident-routing", dependencies=[Depends(require_role("ADMIN", "MANAGER", "ENGINEER"))])
def resident_routing():
    if not get_factory_profile():
        raise HTTPException(403, "resident routing requires a factory profile")
    return {"schema": "tensor.resident-routing/1"}


def _resident_pair(db, org, criteria, sid, role, model, base_ref, co_repos):
    try:
        pair = resident_binding(criteria)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not pair:
        return None
    if not get_factory_profile():
        raise HTTPException(403, "resident routing requires a factory profile")
    if (pair["executor"] != dict(agent_session_id=str(sid), worker_role=role, model=model)
            or not re.fullmatch("[0-9a-f]{40}", base_ref) or co_repos):
        raise HTTPException(422, "resident executor or pinned source mismatch")
    residents = db.execute(text("""
        SELECT r.user_id, r.agent_session_id, r.model, r.role
        FROM factory_resident_workers r
        JOIN users u ON u.id = r.user_id AND u.organization_id = r.organization_id
        WHERE r.enabled AND r.organization_id = :org AND upper(u.role) = 'AGENT'
          AND u.is_active = 1 AND r.agent_session_id IN (:executor, :verifier)
        ORDER BY r.agent_session_id FOR UPDATE OF r
    """), {"org": org, **{k: v["agent_session_id"] for k, v in pair.items()}}).mappings().all()
    registered = {str(r["agent_session_id"]): (r["role"], r["model"]) for r in residents}
    if (len({r["user_id"] for r in residents}) != 2 or
            any(registered.get(v["agent_session_id"]) != (v["worker_role"], v["model"])
                for v in pair.values())):
        raise HTTPException(422, "two independent active registered residents required")
    return pair


@router.post("", dependencies=[Depends(require_role("ADMIN", "MANAGER", "ENGINEER"))])
def create_mission(
    body: MissionCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    org_id = resolved_org(body.organization_id, user, db)
    try:
        frozen_criteria = canonicalize_acceptance_criteria(body.acceptance_criteria)
        criteria_digest = acceptance_criteria_sha256(frozen_criteria)
    except AcceptanceCriteriaError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # v2 11-16 owner 令（预注册冻结空转定谳：八单全冻 sha256("[]") 空数组）：判据
    # 声明→冻结（现行为不变）；未声明→存 NULL + freeze_source='not_declared'，
    # 诚实呈现「未声明≠冻结空」。digest 仍按规范形计算，幂等重试比对不受影响。
    _criteria_declared = bool(frozen_criteria)
    validate_projects(body.repo, body.co_repos)
    validate_base_ref(body.base_ref)
    _create_repos = [body.repo.strip()] + [r.strip() for r in (body.co_repos or [])]
    for r in _create_repos:
        if r not in (get_factory_profile().project_names if get_factory_profile() else REPO_WHITELIST):
            raise HTTPException(422, f"repo 不在白名单: {r}")
        if not _repo_resolvable(r):
            raise HTTPException(422, f"repo 无法解析到本地 git 仓（worker 将无法建树）: {r}")
    if len(body.goal.strip()) < 10:
        raise HTTPException(422, "goal must contain at least 10 non-padding characters")
    # ── 判据可算性静态门（m34575）：四元组缺项即拒 ──
    _gate_result = gate_reject_mission(body.goal.strip())
    if _gate_result:
        raise HTTPException(
            status_code=422,
            detail={
                "rejected": True,
                "reason": _gate_result["reason"],
                "missing_fields": _gate_result["missing_fields"],
                "tuple": _gate_result["tuple"],
            },
        )
    # ── 攻关准入门（IN59-A1）：难度≥3 或 research 类任务进编码环前三要素齐备 ──
    # 门必须可失败：三要素不全的攻关任务必须被拒（红队负例）。
    # 普通工程单可显式声明豁免；科研任务不得借工程单豁免绕门。
    if body.difficulty is not None or body.task_class is not None:
        _diff = body.difficulty if body.difficulty is not None else 1
        _cls = body.task_class if body.task_class is not None else "engineering"
        _guard = exemption_guard(
            task_class=_cls,
            exemption_declared=body.exemption_declared,
            difficulty=_diff,
        )
        if not _guard["ok"]:
            raise HTTPException(
                status_code=422,
                detail={"admitted": False, "status": "rejected",
                        "missing": ["exemption_abuse"], "reason": _guard["reason"]},
            )
        _decision = admission_decision(
            difficulty=_diff,
            task_class=_cls,
            problem_tree=body.problem_tree or [],
            baseline_summary=body.baseline_summary or "",
            baseline_gap=body.baseline_gap or "",
            acceptance_criteria=frozen_criteria,
            exemption_declared=body.exemption_declared,
        )
        if not _decision["admitted"]:
            # 门必须可失败：三要素不全 → 422 并列缺件清单。
            raise HTTPException(
                status_code=422,
                detail={"admitted": False, "status": _decision["status"],
                        "missing": _decision["missing"],
                        "missing_elements": _decision["missing"],
                        "reason": _decision["reason"]},
            )
    _resident_pair(db, org_id, frozen_criteria, body.agent_session_id, body.worker_role,
                   body.model, body.base_ref, body.co_repos)
    if body.agent_session_id:
        resident = db.execute(text("SELECT role,model FROM factory_resident_workers WHERE agent_session_id=:sid AND organization_id=:org AND enabled FOR UPDATE"),
                              {"sid": str(body.agent_session_id), "org": org_id}).mappings().first()
        if not resident:
            raise HTTPException(404, "agent session not found or disabled")
        if body.worker_role and body.worker_role != resident["role"]:
            raise HTTPException(422, "role differs from agent session")
        body.worker_role = resident["role"]
        if body.model and body.model != resident["model"]:
            raise HTTPException(422, "model differs from agent session")
        body.model = resident["model"]
    if body.task_key:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, :org))"),
                   {"key": body.task_key, "org": org_id})
        existing = db.execute(text("SELECT id,session_id,status,budget,goal,repo,worker_role,agent_session_id,model,base_ref,acceptance_criteria_sha256 FROM tensor_dev_missions WHERE organization_id=:org AND task_key=:key"),
                              {"org": org_id, "key": body.task_key}).mappings().first()
        if existing:
            existing_criteria_digest = existing["acceptance_criteria_sha256"]
            if existing_criteria_digest is None and not frozen_criteria:
                # Pre-migration idempotent missions have the default empty list
                # but no digest; preserve their legacy row without rewriting it.
                existing_criteria_digest = criteria_digest
            if (existing["goal"], existing["repo"], existing["worker_role"], str(existing["agent_session_id"]), existing["model"], existing["base_ref"], existing_criteria_digest) != (body.goal.strip(), body.repo.strip(), body.worker_role, str(body.agent_session_id), body.model, body.base_ref, criteria_digest):
                raise HTTPException(409, "task_key already identifies a different task")
            return {"id": existing["id"], "session_id": existing["session_id"],
                    "status": existing["status"], "budget": existing["budget"], "idempotent": True}

    try:
        check_exchange_binding(body.goal.strip(), body.task_key, frozen_criteria)
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise HTTPException(422, "invalid exchange goal or criteria binding") from exc

    # ── 锚定单落表双件门（v2 11-16 owner 令）：同锚族先行 succeeded 单欠
    # tensor_reports 报告行 → 拒发新单（先补件再派）。只对锚定单生效——selfstart
    # 舰队 report 欠账为常态（36h 实测 1811 单走欠账清单线），不在本门 scope。
    if body.task_key:
        _debt = db.execute(text("""
            SELECT m.id, m.task_key FROM tensor_dev_missions m
            JOIN feature_ledger fl
              ON (m.task_key = fl.slug OR m.task_key LIKE fl.slug || '-%')
            WHERE m.organization_id = :org AND m.status = 'succeeded'
              AND NOT EXISTS (SELECT 1 FROM tensor_reports tr WHERE tr.mission_id = m.id)
              AND m.finished_at > now() - interval '7 days'
              AND (fl.slug = :key OR :key LIKE fl.slug || '-%')
              AND m.task_key IS DISTINCT FROM :key
            ORDER BY m.id LIMIT 20
        """), {"org": org_id, "key": body.task_key}).mappings().all()
        if _debt:
            raise HTTPException(status_code=422, detail={
                "report_debt": [{"mission_id": r["id"], "task_key": r["task_key"]} for r in _debt],
                "reason": "锚定单落表双件纪律：同锚族先行 succeeded 单未落 tensor_reports 报告行，先补件再派新单",
            })
    budget = dict(DEFAULT_BUDGET)
    for key, lo, hi in (("max_tool_calls", 1, 2000),
                        ("max_wall_seconds", 60, 86400),
                        ("max_tokens", 1000, 50_000_000)):
        if key in body.budget:
            try:
                budget[key] = max(lo, min(hi, int(body.budget[key])))
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail=f"budget.{key} must be an integer")

    mission_id = db.execute(
        text("""
            INSERT INTO tensor_dev_missions
                (organization_id, goal, repo, base_ref, co_repos, budget, runner,
                 origin, model, created_by, worker_role, task_key, agent_session_id,
                 acceptance_criteria, acceptance_criteria_sha256, acceptance_criteria_frozen_at,
                 acceptance_criteria_freeze_source)
            VALUES (:org, :goal, :repo, :ref, :corepos, CAST(:budget AS jsonb),
                    :runner, :origin, :model, :uid, :worker_role, :task_key, :agent_session_id,
                    CAST(:criteria AS jsonb), CAST(:criteria_sha256 AS CHAR(64)),
                    CASE WHEN CAST(:criteria_sha256 AS text) IS NULL THEN NULL ELSE now() END,
                    :freeze_source)
            RETURNING id
        """),
        {"org": org_id, "goal": body.goal.strip(), "repo": body.repo.strip(),
         "ref": body.base_ref, "corepos": body.co_repos, "budget": _dumps(budget),
         "runner": body.runner,
         "origin": body.origin, "model": body.model, "uid": user.get("id"),
         "worker_role": body.worker_role, "task_key": body.task_key,
         "agent_session_id": str(body.agent_session_id) if body.agent_session_id else None,
         "criteria": _dumps(frozen_criteria) if _criteria_declared else None,
         "criteria_sha256": criteria_digest if _criteria_declared else None,
         "freeze_source": "mission_created" if _criteria_declared else "not_declared"},
    ).scalar()

    session_id = db.execute(
        text("""
            INSERT INTO tensor_agent_sessions
                (organization_id, agent_name, status, budget, started_by)
            VALUES (:org, 'tensor-agent', 'active', CAST(:budget AS jsonb), :uid)
            RETURNING id
        """),
        {"org": org_id, "budget": _dumps(budget), "uid": user.get("id")},
    ).scalar()
    db.execute(
        text("UPDATE tensor_dev_missions SET session_id = :sid WHERE id = :mid"),
        {"sid": session_id, "mid": mission_id},
    )
    append_event(db, session_id, "plan", {
        "mission_id": mission_id,
        "goal": body.goal.strip(),
        "repo": body.repo.strip(),
        "base_ref": body.base_ref,
        "co_repos": body.co_repos or [],
        "budget": budget,
        "runner": body.runner,
        "origin": body.origin,
        "model": body.model,
        "created_by": user.get("username"),
        "acceptance_criteria": frozen_criteria,
        "acceptance_criteria_sha256": criteria_digest,
        "acceptance_criteria_frozen_at": "mission_created",
    })
    db.commit()
    return {"id": mission_id, "session_id": session_id, "status": "queued", "budget": budget}


# ───────────────────────── agent dispatch (orchestration) ─────────────────────────
# The tensor_agent platform account is VIEWER and cannot POST /tensor/missions.
# Instead, a *running* orchestrator mission authenticates with its own claim
# token and dispatches sub-missions here; the envelope below (repo whitelist,
# tree depth, budget caps, fan-out and daily limits) is enforced server-side,
# so no privilege escalation is needed anywhere.

REPO_WHITELIST = (
    "TensorLBM", "TensorPhysics", "TensorDEM", "TensorFEM", "TensorFVM",
    "TensorPlatform",
    "TensorSPH", "TensorDG", "TensorCAD", "TensorBEM", "TensorPapers",
    # owner 2026-11-01 裁定：船舶业务留本地私有仓（不上 GitHub），经共性平台派发落此仓
    "ship-performance-platform",
    # owner 2026-11-09 知识质量试验令（TP#779 预检/#790 试点）
    "TensorKnowledge",
    # owner 2026-11-11 令：TensorBench/TensorData 入生态派发（第三犯治本：白名单进 main 防部署同步抹除）
    "TensorBench", "TensorData",
    # owner 2026-11-13 令：冰区航行示范项目 TensorIce 独立仓入生态派发
    "TensorIce",
    # owner 2026-11-16 GPT 盘点采纳·P0 产品生产线令：两厂入生态派发（AppFactory 克隆已在生态，ProductFactory 已补克隆）
    "TensorAppFactory", "TensorProductFactory",
)

# ── 仓可解析性门（fail-fast）：worker 侧 tp_worker.prepare_worktree 的同款解析，
# 防止 dispatch 放行 worker 无法建树的仓名（2026-11-01 ship-performance-platform 12 连败根因）。
# TODO: 单一真源——迁移到 services/repo_registry.py 供两侧共用。
_REPO_ALIASES = {
    "ship-platform": "/srv/tensor/ship-workspace/ship-performance-platform",
    "ship-performance-platform": "/srv/tensor/ship-workspace/ship-performance-platform",
}

def _repo_resolvable(name: str) -> bool:
    import os
    profile = get_factory_profile()
    if profile:
        project = profile.projects.get(name)
        if project is None:
            return False
        path = project["path"]
    else:
        path = _REPO_ALIASES.get(name, f"/srv/tensor/workspace/{name}")
    # Worktrees use a .git file, ordinary checkouts a directory.
    return os.path.exists(os.path.join(path, ".git"))

DISPATCH_MAX_CHILDREN = 8          # per orchestrator mission
DISPATCH_DAILY_CAP = 24            # agent-originated missions per 24h (global)
DISPATCH_BUDGET_CAPS = {"max_tool_calls": 2000, "max_wall_seconds": 172800, "max_tokens": 200_000_000}  # 2026-11-18 owner 令资源全放开


class MissionDispatch(BaseModel):
    agent_session_id: uuid.UUID | None = None
    parent_id: int = Field(ge=1)
    claim_token: str = Field(min_length=8)
    goal: str = Field(min_length=10, max_length=4000)
    repo: str = Field(min_length=2, max_length=120)
    base_ref: str = Field(default="main", min_length=1, max_length=120)
    co_repos: list[str] | None = None
    # role names resolve to models through tools/agent/roles.json on the
    # agent side; a raw relay model id may also be pinned directly
    role: str | None = Field(default=None, min_length=2, max_length=40)
    model: str | None = Field(default=None, min_length=2, max_length=64)
    budget: dict[str, Any] = Field(default_factory=dict)
    acceptance_criteria: list[dict[str, Any]] = Field(default_factory=list)


@router.post("/dispatch", dependencies=[Depends(require_auth)])
def dispatch_mission(
    body: MissionDispatch,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    parent = _authorize_agent(db, body.parent_id, body.claim_token, user)
    if parent["status"] != "running":
        raise HTTPException(status_code=409,
                            detail=f"parent mission is {parent['status']}, not running")

    prow = db.execute(
        text("SELECT parent_mission_id, agent_session_id, worker_role, model, base_ref, co_repos "
             "FROM tensor_dev_missions WHERE id = :mid"),
        {"mid": body.parent_id},
    ).mappings().first()
    if prow["parent_mission_id"] is not None:
        raise HTTPException(status_code=422,
                            detail="sub-missions cannot dispatch (tree depth is capped at 2)")

    validate_projects(body.repo, body.co_repos)
    validate_base_ref(body.base_ref)
    repos = [body.repo.strip()] + [r.strip() for r in (body.co_repos or [])]
    for r in repos:
        if r not in (get_factory_profile().project_names if get_factory_profile() else REPO_WHITELIST):
            raise HTTPException(422, f"repo 不在白名单: {r}")
        if not _repo_resolvable(r):
            raise HTTPException(422, f"repo 无法解析到本地 git 仓（worker 将无法建树）: {r}")
    if len(set(repos)) != len(repos):
        raise HTTPException(status_code=422, detail="repo list contains duplicates")
    try:
        child_criteria = canonicalize_acceptance_criteria(body.acceptance_criteria)
        child_criteria_digest = acceptance_criteria_sha256(child_criteria)
    except AcceptanceCriteriaError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not body.model:
        # children must be model-pinned: a NULL-model child would wait on the
        # default daemon, which may be busy running this very orchestrator
        raise HTTPException(status_code=422, detail="dispatch requires an explicit model (role resolves to one)")

    if any("resident_binding" in c for c in child_criteria):
        raise HTTPException(422, "only the mission creator may assign a resident pair")
    pair = _resident_pair(db, parent["organization_id"], parent["acceptance_criteria"],
                          prow["agent_session_id"], prow["worker_role"], prow["model"],
                          prow["base_ref"], prow["co_repos"])
    if pair:
        if (parent["acceptance_criteria_freeze_source"] != "mission_created"
                or not verify_frozen_acceptance_criteria(parent["acceptance_criteria"],
                                                         parent["acceptance_criteria_sha256"])):
            raise HTTPException(409, "resident assignment not frozen at creation")
        if (pair["verifier"] != dict(agent_session_id=str(body.agent_session_id),
                                     worker_role=body.role, model=body.model)
                or body.repo != parent["repo"] or body.base_ref != prow["base_ref"]
                or body.co_repos or not child_criteria):
            raise HTTPException(422, "verifier, pinned source and criteria required")
    elif body.agent_session_id:
        raise HTTPException(422, "no resident pair authorized at creation")

    budget = dict(DISPATCH_BUDGET_CAPS)
    for key in DISPATCH_BUDGET_CAPS:
        if key in body.budget:
            try:
                budget[key] = max(1, min(DISPATCH_BUDGET_CAPS[key], int(body.budget[key])))
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail=f"budget.{key} must be an integer")

    children = db.execute(
        text("SELECT count(*) FROM tensor_dev_missions WHERE parent_mission_id = :p"),
        {"p": body.parent_id},
    ).scalar()
    if pair and children:
        raise HTTPException(409, "resident verifier already dispatched")
    if children >= DISPATCH_MAX_CHILDREN:
        raise HTTPException(status_code=422,
                            detail=f"parent already has {children} children (max {DISPATCH_MAX_CHILDREN})")
    day_count = db.execute(
        text("""
            SELECT count(*) FROM tensor_dev_missions
            WHERE organization_id = :org AND origin = 'agent' AND created_at > now() - interval '24 hours'
        """),
        {"org": resolved_org(None, user, db)},
    ).scalar()
    if day_count >= DISPATCH_DAILY_CAP:
        raise HTTPException(status_code=429,
                            detail=f"agent dispatch daily cap reached ({DISPATCH_DAILY_CAP}/24h)")

    # inherit the orchestrator's org so owner sees the whole tree in one list
    org_id = db.execute(
        text("SELECT organization_id FROM tensor_dev_missions WHERE id = :mid"),
        {"mid": body.parent_id},
    ).scalar()
    mission_id = db.execute(
        text("""
            INSERT INTO tensor_dev_missions
                (organization_id, goal, repo, base_ref, co_repos, budget, runner,
                 origin, model, parent_mission_id, created_by, worker_role, agent_session_id, acceptance_criteria,
                 acceptance_criteria_sha256, acceptance_criteria_frozen_at,
                 acceptance_criteria_freeze_source)
            VALUES (:org, :goal, :repo, :ref, :corepos, CAST(:budget AS jsonb),
                    :runner, 'agent', :model, :parent, :uid, :worker_role, :agent_session_id, CAST(:criteria AS jsonb),
                    :criteria_sha256,
                    CASE WHEN CAST(:criteria_sha256 AS text) IS NULL THEN NULL ELSE now() END,
                    :freeze_source)
            RETURNING id
        """),
        {"org": org_id, "runner": parent["runner"], "goal": body.goal.strip(), "repo": body.repo.strip(),
         "ref": body.base_ref, "corepos": body.co_repos or None,
         "budget": _dumps(budget), "model": body.model, "parent": body.parent_id,
         "uid": user.get("id"),
         "worker_role": body.role if pair else None,
         "agent_session_id": str(body.agent_session_id) if pair else None,
         "criteria": _dumps(child_criteria) if child_criteria else None,
         "criteria_sha256": child_criteria_digest if child_criteria else None,
         "freeze_source": "mission_created" if child_criteria else "not_declared"},
    ).scalar()
    session_id = db.execute(
        text("""
            INSERT INTO tensor_agent_sessions
                (organization_id, agent_name, status, budget, started_by)
            VALUES (:org, 'tensor-agent', 'active', CAST(:budget AS jsonb), :uid)
            RETURNING id
        """),
        {"org": org_id, "budget": _dumps(budget), "uid": user.get("id")},
    ).scalar()
    db.execute(
        text("UPDATE tensor_dev_missions SET session_id = :sid WHERE id = :mid"),
        {"sid": session_id, "mid": mission_id},
    )
    append_event(db, parent["session_id"], "note", {
        "subtype": "sub_mission_dispatched", "child_id": mission_id,
        "repo": body.repo.strip(), "co_repos": body.co_repos or [],
        "role": body.role, "model": body.model, "goal": body.goal.strip()[:200],
    })
    append_event(db, session_id, "plan", {
        "mission_id": mission_id, "parent_mission_id": body.parent_id,
        "goal": body.goal.strip(), "repo": body.repo.strip(),
        "base_ref": body.base_ref, "co_repos": body.co_repos or [],
        "budget": budget, "runner": parent["runner"], "origin": "agent",
        "model": body.model, "dispatched_by": parent["claimed_by"],
        "acceptance_criteria": child_criteria,
        "acceptance_criteria_sha256": child_criteria_digest,
        "acceptance_criteria_frozen_at": "mission_created",
    })
    db.commit()
    return {"id": mission_id, "session_id": session_id, "parent_id": body.parent_id,
            "status": "queued", "budget": budget, "role": body.role}


@router.get("/{mission_id}/children", dependencies=[Depends(require_auth)])
def list_children(
    mission_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    _load_mission(db, mission_id, user)
    rows = db.execute(
        text("""
            SELECT id, goal, repo, co_repos, parent_mission_id, model, origin,
                   status, claimed_by, created_at, finished_at
            FROM tensor_dev_missions WHERE parent_mission_id = :mid ORDER BY id
        """),
        {"mid": mission_id},
    ).mappings().all()
    return {"parent_id": mission_id, "items": [{
        "id": r["id"], "goal": r["goal"], "repo": r["repo"],
        "co_repos": list(r["co_repos"] or []), "model": r["model"],
        "origin": r["origin"], "status": r["status"], "claimed_by": r["claimed_by"],
        "created_at": _iso(r["created_at"]), "finished_at": _iso(r["finished_at"]),
    } for r in rows]}


@router.get("", dependencies=[Depends(require_auth)])
def list_missions(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    task_key: str | None = None,
    task_key_like: str | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    org_id = resolved_org(None, user, db)
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    filters = "organization_id = :org"
    params: dict[str, Any] = {"org": org_id}
    if status:
        if status not in MISSION_STATUSES:
            raise HTTPException(status_code=422, detail=f"status must be one of {MISSION_STATUSES}")
        filters += " AND status = :st"
        params["st"] = status
    if task_key is not None:
        filters += " AND task_key = :tk"
        params["tk"] = task_key
    if task_key_like is not None:
        filters += " AND task_key LIKE :tkl"
        params["tkl"] = f"%{task_key_like}%"
    total = db.execute(
        text(f"SELECT COUNT(*) FROM tensor_dev_missions WHERE {filters}"), params
    ).scalar()
    rows = db.execute(
        text(f"""
            SELECT id, goal, repo, base_ref, co_repos, parent_mission_id, budget,
                   runner, origin, model, agent_session_id, worker_role, campaign_id, campaign_phase, status,
                   claimed_by, session_id, result, budget_used, fail_stage,
                   created_by, created_at, heartbeat_at, finished_at, report_id, report_owed, task_key,
                   acceptance_criteria, acceptance_criteria_sha256,
                   acceptance_criteria_frozen_at, acceptance_criteria_version,
                   acceptance_criteria_freeze_source
            FROM tensor_dev_missions WHERE {filters}
            ORDER BY id DESC LIMIT :limit OFFSET :offset
        """),
        {**params, "limit": limit, "offset": offset},
    ).mappings().all()
    return {"items": [_mission_row(r) for r in rows], "total": total}




@router.get("/task-key-conflicts", dependencies=[Depends(require_auth)])
def task_key_conflicts(
    hours: int = 24,
    repo: str | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Return task_keys that appear >= 2 times within the last N hours.

    Empty/NULL task_key missions are excluded. Organization isolation is enforced.
    Works with both PostgreSQL and SQLite.
    """
    org_id = resolved_org(None, user, db)
    hours = max(1, min(hours, 720))  # cap at 30 days

    base_filters = "organization_id = :org AND task_key IS NOT NULL AND task_key != ''"
    params: dict[str, Any] = {"org": org_id, "hours": hours}

    if repo:
        base_filters += " AND repo = :repo"
        params["repo"] = repo

    # Detect dialect for portable SQL
    dialect_name = db.get_bind().dialect.name

    if dialect_name == "sqlite":
        # SQLite: use GROUP_CONCAT and datetime arithmetic
        time_filter = "created_at >= datetime('now', '-' || :hours || ' hours')"
        agg_expr = "GROUP_CONCAT(id) AS mission_ids, GROUP_CONCAT(status) AS statuses"
    else:
        # PostgreSQL
        time_filter = "created_at >= NOW() - (:hours || ' hours')::INTERVAL"
        agg_expr = "ARRAY_AGG(id ORDER BY id) AS mission_ids, ARRAY_AGG(status ORDER BY id) AS statuses"

    conflict_rows = db.execute(
        text(f"""
            SELECT task_key, repo, COUNT(*) AS cnt,
                   {agg_expr}
            FROM tensor_dev_missions
            WHERE {base_filters}
              AND {time_filter}
            GROUP BY task_key, repo
            HAVING COUNT(*) >= 2
            ORDER BY cnt DESC, task_key
        """),
        params,
    ).mappings().all()

    def _parse_ids(val):
        if val is None:
            return []
        if isinstance(val, list):
            return [int(x) for x in val]
        # SQLite GROUP_CONCAT returns comma-separated string
        return [int(x.strip()) for x in str(val).split(",") if x.strip()]

    def _parse_statuses(val):
        if val is None:
            return []
        if isinstance(val, list):
            return list(val)
        return [x.strip() for x in str(val).split(",") if x.strip()]

    return {
        "hours": hours,
        "repo": repo,
        "conflicts": [
            {
                "task_key": r["task_key"],
                "repo": r["repo"],
                "count": int(r["cnt"]),
                "mission_ids": _parse_ids(r["mission_ids"]),
                "statuses": _parse_statuses(r["statuses"]),
            }
            for r in conflict_rows
        ],
    }


@router.get("/mvd-checkpoint/stats", dependencies=[Depends(require_auth)])
def mvd_checkpoint_stats(user: dict = Depends(require_auth)):
    """Aggregate shadow statistics of the 70% MVD closure checkpoint."""
    from api.domain.mvd_checkpoint import compute_checkpoint_stats, get_checkpoint_log

    return {
        "mode": os.environ.get(MVD_CHECKPOINT_ENV, "shadow").strip().lower(),
        "stats": compute_checkpoint_stats(),
        "recent": get_checkpoint_log(limit=20),
    }


# ── 锚点查重门（M-R17-01）：调度前**只读**预检 ─────────────────────────────
# 背景：窗口 200 单里 28 个独立重复锚点组白烧席位（artifacts/r17/）。
# 本端点只回答「这个锚点此刻再派一单是否撞车」，**不写库、不改状态、不阻断
# 任何派单路径**（本轮 advisory only，告警面）。判定内核是纯函数
# tools/mission_governance/anchor_dedup_gate.py；锚点一律取自 mission 数据
# （goal 里的 【锚点=X】 标签或 anchor 字段），本文件不含任何域名/算例名词。
_ANCHOR_GATE_CACHE: Any = None


def _anchor_gate_module() -> Any:
    """惰性加载查重内核：不用 ``import tools.*``（服务进程 sys.path 里未必有
    仓库根，与 api/capability_semantics.py 同款按路径加载）。"""
    global _ANCHOR_GATE_CACHE
    if _ANCHOR_GATE_CACHE is None:
        import importlib.util
        from pathlib import Path as _Path

        path = (_Path(__file__).resolve().parents[2]
                / "tools" / "mission_governance" / "anchor_dedup_gate.py")
        spec = importlib.util.spec_from_file_location("anchor_dedup_gate", path)
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        _ANCHOR_GATE_CACHE = mod
    return _ANCHOR_GATE_CACHE


def anchor_precheck_query(db: Session, org_id: int, anchor: str, *, hours: int,
                          now: datetime | None = None,
                          candidate: dict[str, Any] | None = None) -> dict[str, Any]:
    """取同锚点候选单并过查重门。只读：仅 SELECT，无任何写库/状态变更。

    候选池两次 SELECT（简单可移植，不依赖 PG/SQLite 的时间算术方言差异）：

    1. **在飞**：``status NOT IN 终态集``，不限时间——卡住的在飞单应被回收而
       不是被再派一份；
    2. **近期终态**：``status IN 终态集`` 且 ``finished_at/created_at >= cutoff``，
       由 SQL 粗筛、gate 再用 ``window_hours`` 精裁。

    粗预筛（锚点在 goal 文本里）必须**宽松**：``LOWER(goal) LIKE LOWER(...)``
    解决大小写（goal 里的锚点一般是大写，调用方常传小写），第二条 pattern 把
    ``-`` 换成单字符通配 ``_`` 以覆盖各种破折号变体（— – ‑ …）。真正的可比性
    由 gate 的归一化后逐条比对决定；粗筛只负责别把候选行漏掉（漏一行=假放行）。
    已知边界：goal 里写成全角字母数字的锚点 SQL 粗筛抓不到——归一化在 Python
    侧生效，但行本身进不了候选池，故调用方应传规范形态（见 docs §5 局限）。
    """
    gate_mod = _anchor_gate_module()
    now = now or datetime.now(timezone.utc)
    hours = max(1, min(int(hours or 24), int(gate_mod.MAX_WINDOW_HOURS)))
    cutoff = now - timedelta(hours=hours)

    # 派生单（返修/交差审计/重开/管到底，或有父单）先于冲突计数判定：
    # exempt 时无需查候选池，也就不会把「父单在飞」误报成冲突。
    if candidate is not None and gate_mod.is_derived(candidate):
        return gate_mod.gate(anchor, (), (), now=now, window_hours=hours,
                             candidate=candidate)

    # LIKE 元字符转义：锚点里出现 % _ \ 时不能当通配符
    escaped = (anchor.replace("\\", "\\\\")
                     .replace("%", "\\%")
                     .replace("_", "\\_"))
    pattern = f"%{escaped}%"
    # 破折号变体：'-' → 单字符通配 '_'，覆盖 — – ‑ 等写法
    skeleton = f"%{escaped.replace('-', '_')}%"
    terminal_list = ", ".join(f"'{s}'" for s in TERMINAL)
    cols = "id, status, goal, parent_mission_id, created_at, finished_at"
    params = {"org": org_id, "pat": pattern, "skel": skeleton, "cutoff": cutoff}

    in_flight = db.execute(
        text(f"""
            SELECT {cols}
            FROM tensor_dev_missions
            WHERE organization_id = :org
              AND (LOWER(goal) LIKE LOWER(:pat) ESCAPE '\\'
                   OR LOWER(goal) LIKE LOWER(:skel) ESCAPE '\\')
              AND status NOT IN ({terminal_list})
            ORDER BY id DESC
            LIMIT 2000
        """),
        params,
    ).mappings().all()

    recent_terminal = db.execute(
        text(f"""
            SELECT {cols}
            FROM tensor_dev_missions
            WHERE organization_id = :org
              AND (LOWER(goal) LIKE LOWER(:pat) ESCAPE '\\'
                   OR LOWER(goal) LIKE LOWER(:skel) ESCAPE '\\')
              AND status IN ({terminal_list})
              AND (finished_at >= :cutoff OR created_at >= :cutoff)
            ORDER BY id DESC
            LIMIT 2000
        """),
        params,
    ).mappings().all()

    return gate_mod.gate(
        anchor,
        in_flight=[dict(r) for r in in_flight],
        recent_terminal=[dict(r) for r in recent_terminal],
        now=now,
        window_hours=hours,
        candidate=candidate,
    )


@router.get("/anchor-precheck", dependencies=[Depends(require_auth)])
def anchor_precheck(
    anchor: str,
    window_hours: int = 24,
    parent_mission_id: int | None = None,
    candidate_goal: str | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """锚点查重预检（只读）：{decision: allow|exempt|reject, conflicts, reason}。

    - ``decision=reject`` 表示同锚点已在飞 / 窗口内已交付——**只是告警**，
      派单路径不因此被阻断（本轮 advisory only）；
    - ``decision=exempt`` 表示待派单本身是派生单（返修/交差审计/重开/管到底，
      或有父单），天然与父单同锚点，豁免查重；
    - 传 ``parent_mission_id`` / ``candidate_goal`` 可让派生判定生效。

    不写库、不改状态、不派单；返回体带 ``readonly: true`` 与 ``as_of``。
    """
    org_id = resolved_org(None, user, db)
    candidate = None
    if parent_mission_id is not None or candidate_goal:
        candidate = {"parent_mission_id": parent_mission_id, "goal": candidate_goal}
    result = dict(anchor_precheck_query(db, org_id, anchor, hours=window_hours,
                                        candidate=candidate))
    result["organization_id"] = org_id
    result["readonly"] = True
    return result


@router.get("/{mission_id}", dependencies=[Depends(require_auth)])
def get_mission(
    mission_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    row = _load_mission(db, mission_id, user)
    org_id = resolved_org(None, user, db)
    from api.tenant_access import is_admin

    if int(row["organization_id"]) != int(org_id) and not is_admin(user):
        raise HTTPException(status_code=404, detail="mission not found")
    out = _mission_row(row)
    out["execution_attempt"] = latest_attempt(db, mission_id, int(row["organization_id"]))
    if row["session_id"]:
        session = db.execute(
            text("""
                SELECT id, agent_name, status, created_at, closed_at,
                       (SELECT count(*) FROM tensor_agent_session_events e
                        WHERE e.session_id = s.id) AS event_count
                FROM tensor_agent_sessions s WHERE s.id = :sid
            """),
            {"sid": row["session_id"]},
        ).mappings().first()
        out["session"] = {
            "id": session["id"], "agent_name": session["agent_name"],
            "status": session["status"], "event_count": session["event_count"],
            "created_at": session["created_at"].isoformat(),
            "closed_at": _iso(session["closed_at"]),
        } if session else None
    approval = db.execute(
        text("""
            SELECT id, kind, status, reason, evidence, decided_by, decided_at,
                   decision_note, created_at
            FROM tensor_approval_requests WHERE mission_id = :mid
            ORDER BY id DESC LIMIT 1
        """),
        {"mid": mission_id},
    ).mappings().first()
    out["approval"] = {
        "id": approval["id"], "kind": approval["kind"], "status": approval["status"],
        "reason": approval["reason"], "evidence": approval["evidence"] or {},
        "decided_at": _iso(approval["decided_at"]), "decision_note": approval["decision_note"],
        "created_at": approval["created_at"].isoformat(),
    } if approval else None
    return out


@router.get("/{mission_id}/attempts", dependencies=[Depends(require_auth)])
def get_mission_attempts(
    mission_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    before_attempt: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Inspect execution intervals without exposing the worker claim token."""
    mission = _load_mission(db, mission_id, user)
    return {
        "mission_id": mission_id, "mission_status": mission["status"],
        **attempt_history(db, mission_id, int(mission["organization_id"]),
                          limit=limit, before_attempt=before_attempt),
    }


# ───────────────────────── agent protocol ─────────────────────────

class MissionClaim(BaseModel):
    agent_id: str = Field(min_length=1, max_length=120)
    hostname: str | None = Field(default=None, max_length=200)
    version: str | None = Field(default=None, max_length=40)
    runner: str | None = Field(default=None, pattern="^(openhands|native)$")
    # model-pinned daemons claim only their own missions; the designated
    # default daemon additionally picks up legacy NULL-model missions
    model: str | None = Field(default=None, min_length=2, max_length=64)
    claim_null_model: bool = False
    mission_id: int | None = Field(default=None, ge=1)
    agent_session_id: uuid.UUID | None = None
    worker_role: str | None = Field(default=None, pattern="^(platform|data|models|applications|infrastructure|verifier|strategy)$")
    # LOCAL PATCH: 允许常驻 agent 领取"未指派"(agent_session_id IS NULL) 的任务
    claim_unassigned: bool = False


@router.post("/claim", dependencies=[Depends(require_auth)])
def claim_mission(
    body: MissionClaim,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
    request: Request = None,
):
    require_factory_agent(user)
    org_id = resolved_org(None, user, db)
    if body.agent_session_id:
        registered = db.execute(text("SELECT role,model FROM factory_resident_workers WHERE agent_session_id=:sid AND user_id=:uid AND organization_id=:org AND enabled FOR UPDATE"),
                                {"sid": str(body.agent_session_id), "uid": user["id"], "org": org_id}).mappings().first()
        if not registered:
            raise HTTPException(403, "agent session is not bound to this principal")
        if body.model != registered["model"] or body.worker_role != registered["role"]:
            # 结构化 409：注册表与进程呈递的 model/role 漂移时，这条车道其实已经
            # 没有可工作的认领者。2026-11-07 事故（IN27 adoption_stall）：漂移
            # 一直被当成普通 409 静默吞掉，被钉在该 model 上的单 10 小时无人认领
            # 而指标只能看到「队列变老」。机器可读的 code 让监护面一眼定位。
            raise HTTPException(409, {
                "code": "session_config_drift",
                "detail": "session configuration changed; refresh before claiming",
                "registered_model": registered["model"],
                "registered_role": registered["role"],
                "presented_model": body.model,
                "presented_role": body.worker_role,
                "remedy": "restart the resident with --model/--role matching its registration, "
                          "or re-register the session under the presented model",
            })
        active = db.execute(text("SELECT id FROM tensor_dev_missions WHERE agent_session_id=:sid AND status IN ('claimed','running') AND heartbeat_at > now()-interval '240 seconds'"), {"sid": str(body.agent_session_id)}).scalar()
        if active:
            return {"claimed": False, "busy": True}
    elif body.worker_role:
        raise HTTPException(403, "resident role claims require an agent session")
    # lazy reap: claims whose heartbeat went silent > 240s. 90s 实测误杀：
    # 后端自身停摆（2026-10-19 m49 事件，一个 claim 挂 170s）期间心跳落不了
    # 地，恢复后第一个 claim 把健康的在飞 mission 收割成 agent_lost。真死
    # daemon 4 分钟内也能检出，换 240s 只延后误报、不放过真死。
    reap_ready = datetime.now(timezone.utc) - _CLAIM_REAP_BOOT_AT >= _CLAIM_REAP_BOOT_GRACE
    supervisor = getattr(request.app.state, "mission_supervision", None) if request is not None else None
    if supervisor is not None:
        reap_ready = reap_ready and supervisor.reaping_ready()
    reaped = reap_stale_missions(
        db, organization_id=org_id, event_writer=write_mission_supervision_event,
    ) if reap_ready else []

    # dashed canonical form: the UUID column normalizes on store, so the
    # returned token must round-trip byte-identically (plain .hex would not)
    token = str(uuid.uuid4())
    # runner-scoped claim: coexisting daemons each pull only their own class;
    # model pinning routes each queued mission to its per-model daemon
    runner_filter = "AND runner = :runner" if body.runner else ""
    mission_filter = "AND id = :claim_mission_id" if body.mission_id else ""
    if body.agent_session_id and body.claim_unassigned:
        session_filter = "AND (agent_session_id = :agent_session_id OR agent_session_id IS NULL)"
    else:
        session_filter = "AND agent_session_id = :agent_session_id" if body.agent_session_id else "AND agent_session_id IS NULL"
    role_filter = "AND worker_role = :worker_role" if body.worker_role else "AND worker_role IS NULL"
    if body.model and body.claim_null_model:
        model_filter = "AND (model = :claim_model OR model IS NULL)"
    elif body.model:
        model_filter = "AND model = :claim_model"
    else:
        model_filter = ""
    row = db.execute(
        text(f"""
            UPDATE tensor_dev_missions
            SET status = 'claimed', claim_token = :tok, claimed_by = :agent,
                claimed_user_id = :uid,
                model = COALESCE(model, :claim_model),
                heartbeat_at = now()
            WHERE id = (
                SELECT id FROM tensor_dev_missions
                WHERE organization_id = :org AND status = 'queued' AND suspended_at IS NULL {runner_filter} {model_filter} {mission_filter} {role_filter} {session_filter}
                  AND NOT EXISTS (
                    SELECT 1 FROM jsonb_array_elements_text(COALESCE(tensor_dev_missions.result->'dependency_ids','[]'::jsonb)) dep_id
                    LEFT JOIN tensor_dev_missions prerequisite ON prerequisite.id=CAST(dep_id.value AS bigint)
                    WHERE prerequisite.id IS NULL OR prerequisite.status IN ('queued','claimed','running')
                  )
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING id, goal, repo, base_ref, co_repos, budget, runner, origin,
                      model, session_id, organization_id, worker_role, task_key, agent_session_id,
                      campaign_id, campaign_phase, acceptance_criteria,
                      acceptance_criteria_sha256, acceptance_criteria_frozen_at,
                      acceptance_criteria_freeze_source, acceptance_criteria_version
        """),
        {"tok": token, "agent": body.agent_id, "uid": user["id"], "org": org_id, "runner": body.runner,
         "claim_model": body.model, "claim_mission_id": body.mission_id, "worker_role": body.worker_role, "agent_session_id": str(body.agent_session_id) if body.agent_session_id else None},
    ).mappings().first()
    # Read while the claim's mission-row lock is held. A later reclaim must not
    # pair its public attempt identifier with this response's older token.
    execution_attempt = latest_attempt(db, int(row["id"]), org_id) if row else None
    db.commit()

    if not row:
        return {"claimed": False, "reaped": [int(r["id"]) for r in reaped]}

    if row["session_id"]:
        append_event(db, row["session_id"], "note",
                     {"subtype": "mission_claimed", "agent": body.agent_id,
                      "hostname": body.hostname, "version": body.version})
    criteria = row["acceptance_criteria"] or []
    criteria_frozen = row["acceptance_criteria_frozen_at"] is not None
    criteria_integrity = (
        "verified" if criteria_frozen and verify_frozen_acceptance_criteria(
            criteria, row["acceptance_criteria_sha256"]
        ) else "inconclusive"
    )
    if criteria_frozen and criteria_integrity != "verified":
        raise HTTPException(status_code=409, detail="frozen acceptance criteria fingerprint mismatch")
    db.commit()
    return {
        "claimed": True,
        "mission": {
            "id": row["id"],
            "goal": row["goal"],
            "repo": row["repo"],
            "base_ref": row["base_ref"],
            "co_repos": list(row["co_repos"] or []) if row["co_repos"] is not None else [],
            "budget": row["budget"] or {},
            "runner": row["runner"],
            "origin": row["origin"],
            "model": row["model"],
            "agent_session_id": str(row["agent_session_id"]) if row["agent_session_id"] else None,
            "worker_role": row["worker_role"],
            "task_key": row["task_key"],
            "campaign_id": row["campaign_id"],
            "campaign_phase": row["campaign_phase"],
            "acceptance_criteria": criteria,
            "acceptance_criteria_sha256": row["acceptance_criteria_sha256"],
            "acceptance_criteria_frozen_at": _iso(row["acceptance_criteria_frozen_at"]),
            "acceptance_criteria_version": row["acceptance_criteria_version"] or 1,
            "acceptance_criteria_freeze_source": row["acceptance_criteria_freeze_source"],
            "acceptance_criteria_integrity": criteria_integrity,
            "acceptance_criteria_status": (
                "declared" if criteria and row["acceptance_criteria_freeze_source"] == "mission_created"
                and criteria_integrity == "verified"
                else "legacy_frozen_at_start" if criteria
                and row["acceptance_criteria_freeze_source"] == "legacy_start"
                and criteria_integrity == "verified"
                else "not_declared" if not criteria else "legacy_unverified"
            ),
            "claim_token": token,
            "attempt_id": execution_attempt["attempt_id"] if execution_attempt else None,
            "attempt_number": execution_attempt["attempt_number"] if execution_attempt else None,
        },
        "session_id": row["session_id"],
        "reaped": [int(r["id"]) for r in reaped],
    }


def _authorize_agent(db: Session, mission_id: int, claim_token: str, user: dict) -> Any:
    require_factory_agent(user)
    row = db.execute(
        text("""
            SELECT id, status, claim_token, claimed_by, claimed_user_id,
                   organization_id, session_id, runner, budget, created_at,
                   result, budget_used, fail_stage, goal, repo,
                   acceptance_criteria, acceptance_criteria_sha256,
                   acceptance_criteria_frozen_at, acceptance_criteria_version,
                   acceptance_criteria_freeze_source
            FROM tensor_dev_missions WHERE id = :mid FOR UPDATE
        """),
        {"mid": mission_id},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="mission not found")
    if int(row["organization_id"]) != resolved_org(None, user, db):
        raise HTTPException(status_code=404, detail="mission not found")
    if row["claimed_user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="claim belongs to another principal")
    # UUID columns come back as uuid.UUID objects — compare as canonical strings
    if not row["claim_token"] or str(row["claim_token"]) != claim_token:
        raise HTTPException(status_code=403, detail="invalid claim token")
    return row



# ── 70% budget MVD closure checkpoint (p92w2b-n08) ────────────────────────
# Contract: agents may report ``{"tool_calls": int, "wall_seconds": float}`` in
# the heartbeat ``progress`` payload. Missing fields fall back to wall time
# elapsed since creation, so the checkpoint fires even for silent agents.
# Modes: TP_MVD_CHECKPOINT=off|shadow (default shadow). Shadow = attach the
# closure instruction to the heartbeat response and record it in an in-memory
# log; it never blocks and never writes to the database.
MVD_CHECKPOINT_ENV = "TP_MVD_CHECKPOINT"
MVD_CLOSURE_INSTRUCTION = (
    "MVD_CLOSURE_CHECKPOINT: 70% of the mission budget is consumed. Before "
    "using the remaining budget, make the delivery self-describing so it can "
    "be graded from artifact facts: (1) list every artefact you touched in "
    "result.changed_files; (2) put at least one machine-checkable verification "
    "statement in result.checks (test counts, PASS/FAIL list, exit code, hash "
    "or a/b criterion count) - 'not run yet' must be stated explicitly as such; "
    "(3) attach the claim/report artifact (report id, headline or evidence "
    "bundle). Anything not finished by then must be declared as partial rather "
    "than claimed complete."
)


def _mvd_heartbeat_checkpoint(row: Any, progress: dict[str, Any]) -> dict[str, Any] | None:
    """Evaluate the 70% MVD checkpoint for a heartbeat; returns None when off."""
    mode = os.environ.get(MVD_CHECKPOINT_ENV, "shadow").strip().lower()
    if mode == "off":
        return None
    from api.domain.mvd_checkpoint import (
        evaluate_mvd_checkpoint,
        log_checkpoint,
    )

    budget = row.get("budget") or {}
    max_tool_calls = int(budget.get("max_tool_calls") or 0)
    max_wall_seconds = float(budget.get("max_wall_seconds") or 0)
    tool_calls = int(progress.get("tool_calls") or 0)
    wall_seconds = float(progress.get("wall_seconds") or 0.0)
    if wall_seconds <= 0 and row.get("created_at") is not None:
        wall_seconds = max(
            0.0,
            (datetime.now(timezone.utc) - row["created_at"].replace(
                tzinfo=row["created_at"].tzinfo or timezone.utc)).total_seconds(),
        )
    # The result payload is not read here (heartbeat runs before completion);
    # the checkpoint therefore grades the declared progress facts only.
    res = evaluate_mvd_checkpoint(
        {"changed_files": progress.get("changed_files"),
         "checks": progress.get("checks"),
         "headline": progress.get("headline"),
         "report_id": progress.get("report_id")} if progress else {},
        tool_calls, max_tool_calls, wall_seconds, max_wall_seconds,
        shadow_mode=(mode != "enforce"),
    )
    log_checkpoint(int(row["id"]), res)
    out = res.to_dict()
    out["mode"] = mode
    if res.triggered and not res.passed:
        out["closure_instruction"] = MVD_CLOSURE_INSTRUCTION
    return out


# ── 最小记忆回路（FEAT-AGENT-HARNESS 第2轮）：真实流量上的四环接线 ──────────
# ①写入/③命中/④下游影响 = 完结钩子；②注入 = 开工钩子。
# 纪律：与 eval_triggers / tensorbench 终态钩子同款——**完全旁路**，失败只告警，
# 绝不改变状态机、返回体语义或事务结果（判据：钩子抛错时接口行为与未接线完全一致）。
# 开关 CONTEXT_MEMORY_LOOP=0 一键关断（对照组用），默认开。
def _memory_loop_enabled() -> bool:
    return os.environ.get("CONTEXT_MEMORY_LOOP", "1").strip().lower() not in ("0", "false", "off")


def _deliverable_text(db: Session, mission_id: int, summary: dict[str, Any],
                      report_id: int | None) -> str:
    """环③归因文本 = 完结摘要 + 已发布报告正文（机械判命中的输入，程序取用零手抄）。"""
    parts = [json.dumps(summary or {}, ensure_ascii=False)]
    if report_id:
        try:
            r = db.execute(
                text("SELECT title, summary, markdown FROM tensor_reports WHERE id = :rid"),
                {"rid": report_id},
            ).fetchone()
            if r is not None:
                parts.extend(str(x or "") for x in r)
        except Exception as _exc:  # pragma: no cover - 报告表缺列/缺表时降级
            logging.getLogger(__name__).warning("memory loop report text skipped: %s", _exc)
    return "\n".join(parts)


def _memory_loop_start(mission_id: int, goal: str, repo: str, consumer: str) -> dict:
    """②注入钩子：出包 + 落账 + 记录本次注入条目（返回块供 runner 拼首条消息）。"""
    if not _memory_loop_enabled():
        return {"degraded": "LOOP_OFF"}
    try:
        from tools.context_package.loop import on_mission_start
        return on_mission_start(mission_id, goal, repo, consumer=consumer)
    except Exception as _exc:  # pragma: no cover - 部署面兜底
        logging.getLogger(__name__).warning("memory loop inject skipped: %s", _exc)
        return {"degraded": f"HOOK_ERROR:{type(_exc).__name__}"}


def _memory_loop_complete(db: Session, mission_id: int, status: str, goal: str, repo: str,
                          summary: dict[str, Any], report_id: int | None,
                          branch: str | None) -> dict:
    """①写入（失败单蒸馏教训）/ ③命中 + ④下游影响（成功单归因）钩子。"""
    if not _memory_loop_enabled():
        return {"degraded": "LOOP_OFF"}
    try:
        from tools.context_package.loop import on_mission_complete
        text = _deliverable_text(db, mission_id, summary, report_id) if status == "succeeded" else ""
        return on_mission_complete(
            mission_id, status=status, goal=goal, repo=repo, deliverable_text=text,
            used_in_step=(summary or {}).get("used_in_step")
            or f"mission#{mission_id} 完结交付（report_id={report_id}, branch={branch or '-'}）",
            citation_ref=f"tensor_dev_missions#{mission_id}"
            + (f"/tensor_reports#{report_id}" if report_id else ""),
        )
    except Exception as _exc:  # pragma: no cover - 部署面兜底
        logging.getLogger(__name__).warning("memory loop complete hook skipped: %s", _exc)
        return {"degraded": f"HOOK_ERROR:{type(_exc).__name__}"}


class StartRequest(BaseModel):
    claim_token: str = Field(min_length=8)


@router.post("/{mission_id}/start", dependencies=[Depends(require_auth)])
def start_mission(
    mission_id: int,
    body: StartRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Atomically transition a claimed mission to running.

    Uses a single UPDATE ... RETURNING to combine authorization (claim_token
    check) and status transition into one atomic operation.  This prevents
    the classic TOCTOU race where two concurrent starts both read status='claimed'
    and both succeed.

    See: TP-SCHEDULER-RACE (m35740)
    """
    # ── atomic claim_token check + status transition ──────────────────────
    row = db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET status = 'running', heartbeat_at = now()
            WHERE id = :mid
              AND status = 'claimed'
              AND claim_token = :tok
            RETURNING id, goal, repo, base_ref, co_repos, budget, runner, origin,
                      model, session_id, organization_id, worker_role, task_key,
                      agent_session_id, campaign_id, campaign_phase,
                      acceptance_criteria, acceptance_criteria_sha256,
                      acceptance_criteria_frozen_at, acceptance_criteria_freeze_source,
                      acceptance_criteria_version, claimed_by
        """),
        {"mid": mission_id, "tok": body.claim_token},
    ).mappings().first()

    if not row:
        # Row not found, or status != 'claimed', or claim_token mismatch
        # Try to read the current status for a better error message
        current = db.execute(
            text("SELECT status FROM tensor_dev_missions WHERE id = :mid"),
            {"mid": mission_id},
        ).mappings().first()
        if current is None:
            raise HTTPException(status_code=404, detail="mission not found")
        if current["status"] != "claimed":
            raise HTTPException(status_code=409, detail=f"cannot start from status {current['status']}")
        raise HTTPException(status_code=403, detail="invalid claim token")

    # ── acceptance criteria handling ──────────────────────────────────────
    criteria = row.get("acceptance_criteria") or []
    digest = row.get("acceptance_criteria_sha256")
    frozen_at = row.get("acceptance_criteria_frozen_at")
    if frozen_at is not None:
        if not verify_frozen_acceptance_criteria(criteria, digest):
            raise HTTPException(status_code=409, detail="frozen acceptance criteria fingerprint mismatch")
    else:
        # Legacy rows predate immutable acceptance snapshots. Freeze the stored
        # value now, but do not pretend it was declared before work started.
        try:
            criteria = canonicalize_acceptance_criteria(criteria)
            digest = acceptance_criteria_sha256(criteria)
        except AcceptanceCriteriaError as exc:
            raise HTTPException(status_code=409, detail=f"legacy acceptance criteria invalid: {exc}") from exc
        frozen_at = db.execute(
            text("""
                UPDATE tensor_dev_missions
                SET acceptance_criteria = CAST(:criteria AS jsonb),
                    acceptance_criteria_sha256 = :digest,
                    acceptance_criteria_frozen_at = now(),
                    acceptance_criteria_freeze_source = 'legacy_start'
                WHERE id = :mid
                RETURNING acceptance_criteria_frozen_at
            """),
            {"criteria": _dumps(criteria), "digest": digest, "mid": mission_id},
        ).scalar() or datetime.now(timezone.utc)

    if row["session_id"]:
        append_event(db, row["session_id"], "note", {
            "subtype": "mission_started",
            "acceptance_criteria_sha256": digest,
            "acceptance_criteria_count": len(criteria),
            "acceptance_criteria_freeze_source": (
                row.get("acceptance_criteria_freeze_source")
                if row.get("acceptance_criteria_frozen_at") is not None else "legacy_start"
            ),
        })
    db.commit()
    # ②注入环（fail-open）：干货包在开工时落账并随响应回传；runner 支持则拼入首条消息。
    loop_info = _memory_loop_start(mission_id, row.get("goal") or "", row.get("repo") or "",
                                   str(row.get("claimed_by") or ""))
    resp = {
        "id": mission_id, "status": "running", "memory_loop": loop_info,
        "acceptance_criteria": criteria,
        "acceptance_criteria_sha256": digest,
        "acceptance_criteria_frozen_at": _iso(frozen_at),
        "acceptance_criteria_freeze_source": (
            row.get("acceptance_criteria_freeze_source")
            if row.get("acceptance_criteria_frozen_at") is not None else "legacy_start"
        ),
        "acceptance_criteria_status": (
            "declared" if criteria and row.get("acceptance_criteria_frozen_at") is not None
            and row.get("acceptance_criteria_freeze_source") == "mission_created"
            else "legacy_frozen_at_start" if criteria else "not_declared"
        ),
    }
    if loop_info.get("block"):
        resp["context_block"] = loop_info.pop("block")
    return resp


class HeartbeatRequest(BaseModel):
    claim_token: str = Field(min_length=8)
    progress: dict[str, Any] = Field(default_factory=dict)


@router.post("/{mission_id}/heartbeat", dependencies=[Depends(require_auth)])
def heartbeat_mission(
    mission_id: int,
    body: HeartbeatRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    row = _authorize_agent(db, mission_id, body.claim_token, user)
    db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET heartbeat_at = now(),
                result = CASE
                    WHEN CAST(:prog AS jsonb) = 'null'::jsonb THEN result
                    ELSE jsonb_set(result, '{progress}', CAST(:prog AS jsonb))
                END
            WHERE id = :mid
        """),
        {"mid": mission_id, "prog": _dumps(body.progress or None)},
    )
    db.commit()
    response = {"id": mission_id, "status": row["status"],
                "action": "continue" if row["status"] in ("claimed", "running") else "stop"}
    checkpoint = _mvd_heartbeat_checkpoint(row, body.progress or {})
    if checkpoint is not None:
        response["mvd_checkpoint"] = checkpoint
    return response


class CompleteRequest(BaseModel):
    claim_token: str = Field(min_length=8)
    status: str = Field(pattern="^(succeeded|failed)$")
    acceptance: bool = False
    summary: dict[str, Any] = Field(default_factory=dict)
    branch: str | None = Field(default=None, max_length=200)
    head_commit: str | None = Field(default=None, max_length=64)
    checks: dict[str, Any] = Field(default_factory=dict)
    report_id: int | None = Field(default=None, ge=1)  # Report gate: link to published report
    # Lifecycle: fail_stage is mandatory for failed missions (095)
    fail_stage: str | None = Field(default=None, max_length=60,
        description="Stage where failure occurred: tool_loop/build/test/acceptance/agent_lost")
    # FP15-BUDGET-ACCOUNTING: 可选自报用量。缺省时服务端从 result/heartbeat
    # 事实回算（见 services/budget_accounting.py 的出处优先级）。
    usage: dict[str, Any] | None = Field(
        default=None,
        description="Agent-declared usage {tool_calls, tokens, wall_seconds}; persisted to budget_used")


_SHA_RE = re.compile(r"^[0-9a-f]{40,64}$")


def _server_quality_audit(body: CompleteRequest) -> dict[str, Any]:
    """Recompute what the *server* can verify about the agent's quality gate.

    Before PR-4 the agent self-reported ``summary.quality_gate`` and a missing
    key silently bypassed every check in ``complete`` (audit R-B: the happy
    path of tp_worker omits the key). This audit is deliberately honest about
    its own limits: artifact *existence* is only checked when a server-side
    evidence root is configured (``TP_EVIDENCE_ROOT``); without a root the
    entry is reported ``exists=None`` — unverifiable, never passed.
    """
    gate = body.summary.get("quality_gate")
    audit: dict[str, Any] = {
        # key presence is about the *key*, even when its value has a wrong type
        "key_present": "quality_gate" in body.summary,
        "gate_valid": isinstance(gate, dict) and type(gate.get("passed")) is bool,
    }
    if isinstance(gate, dict):
        artifacts = gate.get("artifacts")
        if isinstance(artifacts, list) and artifacts:
            checked = []
            for item in artifacts:
                path = item if isinstance(item, str) else (
                    item.get("path") if isinstance(item, dict) else ""
                )
                safe = bool(
                    isinstance(path, str) and path
                    and not os.path.isabs(path)
                    and ".." not in path.split("/")
                )
                exists: bool | None = None
                root = os.environ.get("TP_EVIDENCE_ROOT")
                if safe and root:
                    exists = os.path.isfile(os.path.join(root, path))
                checked.append({"path": path, "safe": safe, "exists": exists})
            audit["artifacts"] = checked
            audit["artifacts_ok"] = all(c["safe"] and c["exists"] is True for c in checked)
    if body.branch:
        audit["head_commit_sha_like"] = bool(
            body.head_commit and bool(_SHA_RE.match(body.head_commit))
        )
    return audit


def _quality_gate_admission(audit: dict[str, Any], *, acceptance: bool, enforce: bool) -> tuple[bool, str | None]:
    """Admission policy over the server-side audit. Gate must be able to fail:
    with ``TP_QUALITY_GATE_ENFORCE=1`` each gap below is a hard 422; in the
    default warn-mode the same gap is recorded in the approval evidence as
    ``server_quality_audit.gate_missing_warning`` for the decider to see."""
    if not acceptance:
        return True, None
    if not audit.get("key_present"):
        return not enforce, ("quality gate result missing: summary.quality_gate "
                             "is required to request acceptance")
    if not audit.get("gate_valid"):
        return not enforce, "invalid quality gate result"
    if audit.get("artifacts_ok") is False:
        return not enforce, "declared artifacts missing, unsafe, or unverifiable"
    return True, None


@router.post("/{mission_id}/complete", dependencies=[Depends(require_auth)])
def complete_mission(
    mission_id: int,
    body: CompleteRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    row = _authorize_agent(db, mission_id, body.claim_token, user)
    if row["status"] in TERMINAL or row["status"] == "awaiting_acceptance":
        raise HTTPException(status_code=409, detail=f"mission already {row['status']}")
    if row["status"] != "running":
        raise HTTPException(status_code=409, detail="mission must be running before completion")
    if body.status == "succeeded" and not body.acceptance:
        raise HTTPException(status_code=422, detail="successful work must request acceptance")
    # FP15-BUDGET-ACCOUNTING：终态/待验收都落预算记账。result 先与本次 summary
    # 合并再推导，保证落库后 ``budget_used.tool_calls == result.tool_calls``
    # 可被外部 SQL 对拍（验收判据）。记账 fail-open：任何异常只告警，不拦终态。
    try:
        _budget_result = {**dict(as_mapping(row.get("result"))), **(body.summary or {})}
        budget_used = budget_used_for_row(
            {"result": _budget_result, "created_at": row.get("created_at")},
            declared=body.usage,
        )
    except Exception as _exc:  # pragma: no cover - 记账绝不阻断终态
        logging.getLogger(__name__).warning("budget accounting degraded: %s", _exc)
        budget_used = {"tool_calls": 0, "tokens": 0, "wall_seconds": 0,
                       "source": "unavailable", "degraded": f"{type(_exc).__name__}"}
    if body.acceptance and body.status != "succeeded":
        raise HTTPException(status_code=422, detail="failed work cannot request successful acceptance")
    gate=body.summary.get('quality_gate')
    # PR-4: server-side recomputation of the agent's quality gate claim.
    # Warn-mode by default (gap recorded in the approval evidence for the
    # decider); TP_QUALITY_GATE_ENFORCE=1 turns each gap into a hard 422.
    server_audit = _server_quality_audit(body)
    if body.acceptance and not server_audit.get("key_present"):
        server_audit["gate_missing_warning"] = True
    _admit_ok, _admit_detail = _quality_gate_admission(
        server_audit, acceptance=body.acceptance,
        enforce=os.environ.get("TP_QUALITY_GATE_ENFORCE", "0") == "1")
    if not _admit_ok:
        raise HTTPException(status_code=422, detail=_admit_detail)
    if gate is not None:
        if not isinstance(gate,dict) or type(gate.get('passed')) is not bool:
            raise HTTPException(status_code=422, detail='invalid quality gate result')
        if body.status=='succeeded' and not gate['passed']:
            raise HTTPException(status_code=422, detail='failed quality gate cannot request successful acceptance')
    mission = _load_mission(db, mission_id, user)
    criteria = mission.get("acceptance_criteria") or []
    criteria_digest = mission.get("acceptance_criteria_sha256")
    criteria_frozen = mission.get("acceptance_criteria_frozen_at") is not None
    criteria_integrity = (
        "verified" if criteria_frozen and verify_frozen_acceptance_criteria(criteria, criteria_digest)
        else "inconclusive"
    )
    if criteria_frozen and criteria_integrity != "verified":
        raise HTTPException(status_code=409, detail="frozen acceptance criteria fingerprint mismatch")
    evidence = {
        "branch": body.branch,
        "head_commit": body.head_commit,
        "summary": body.summary,
        "checks": body.checks,
        "finished_status": body.status,
        "server_quality_audit": server_audit,
        "acceptance_criteria": criteria,
        "acceptance_criteria_sha256": criteria_digest,
        "acceptance_criteria_frozen_at": _iso(mission.get("acceptance_criteria_frozen_at")),
        "acceptance_criteria_version": mission.get("acceptance_criteria_version") or 1,
        "acceptance_criteria_freeze_source": mission.get("acceptance_criteria_freeze_source") or "legacy_unfrozen",
        "acceptance_criteria_integrity": criteria_integrity,
        "acceptance_criteria_status": (
            "declared" if criteria and criteria_integrity == "verified"
            and mission.get("acceptance_criteria_freeze_source") == "mission_created"
            else "legacy_frozen_at_start" if criteria and criteria_integrity == "verified"
            else "not_declared" if not criteria else "legacy_unfrozen"
        ),
    }

    # Archive in the same transaction, before acknowledging a finished delivery.
    # Reuses the existing catalog and preserves the original report where available.
    body.report_id = archive_mission_report(
        db, mission, summary=body.summary, checks=body.checks,
        outcome='awaiting_acceptance' if body.acceptance else body.status,
        report_id=body.report_id, author_id=user['id'])

    approval_id = None
    if body.acceptance:
        existing = db.execute(
            text("""
                SELECT id FROM tensor_approval_requests
                WHERE mission_id = :mid AND kind = 'dev_acceptance' AND status = 'pending'
            """),
            {"mid": mission_id},
        ).scalar()
        if not existing:
            # LOCAL SQLITE COMPAT: upstream PG migration 086 drops NOT NULL on
            # scenario_id, but SQLite cannot ALTER a column constraint. Use a 0
            # sentinel there so the dev_acceptance row can be inserted without a
            # scenario; PostgreSQL keeps NULL (true upstream semantics).
            _sqlite = getattr(getattr(db, "bind", None), "dialect", None)
            _sqlite = bool(_sqlite is not None and _sqlite.name == "sqlite")
            approval_id = db.execute(
                text("""
                    INSERT INTO tensor_approval_requests
                        (organization_id, mission_id, scenario_id, kind, reason, evidence,
                         status, requested_by)
                    VALUES (:org, :mid, :scenario, 'dev_acceptance', :reason,
                            CAST(:evidence AS jsonb), 'pending', :reqby)
                    RETURNING id
                """),
                {"org": mission["organization_id"], "mid": mission_id,
                 "scenario": 0 if _sqlite else None,
                 "reason": (body.summary.get("headline") or mission["goal"])[:2000],
                 "evidence": _dumps(evidence), "reqby": row["claimed_by"] or user.get("username")},
            ).scalar()
        else:
            approval_id = existing
            db.execute(  # reclaim path: refresh the pending row with new evidence
                text("""
                    UPDATE tensor_approval_requests
                    SET evidence = CAST(:evidence AS jsonb), reason = :reason
                    WHERE id = :aid
                """),
                {"aid": existing,
                 "reason": (body.summary.get("headline") or mission["goal"])[:2000],
                 "evidence": _dumps(evidence)},
            )
        # Report gate: even awaiting_acceptance missions track report linkage
        db.execute(
            text("""
                UPDATE tensor_dev_missions
                SET status = 'awaiting_acceptance', claim_token = NULL,
                    result = result || CAST(:summary AS jsonb),
                    report_id = :report_id, report_owed = FALSE,
                    budget_used = CAST(:bu AS jsonb)
                WHERE id = :mid AND status = 'running'
            """),
            {"mid": mission_id,
             "summary": _dumps({**body.summary, "evidence": evidence}),
             "report_id": body.report_id,
             "bu": _budget_dumps(budget_used)},
        )
        if row["session_id"]:
            append_event(db, row["session_id"], "approval_requested", {
                "approval_id": approval_id, "kind": "dev_acceptance", "evidence": evidence,
            })
        db.commit()
        # 记忆回路终态钩子（提请验收=交付已成形：仍需归因，别等审批才记账）
        loop_res = _memory_loop_complete(db, mission_id, body.status, mission.get("goal") or "",
                                         mission.get("repo") or "", body.summary or {},
                                         body.report_id, body.branch)
        return {"id": mission_id, "status": "awaiting_acceptance",
                "approval_id": approval_id, "report_id": body.report_id, "memory_loop": loop_res}

    # Report gate: 成功无报告 或 失败无分支/证据 → 欠报告
    report_owed = body.report_id is None
    db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET status = :st, finished_at = now(), claim_token = NULL,
                result = result || CAST(:summary AS jsonb),
                report_id = :report_id,
                fail_stage = COALESCE(:fs, fail_stage),
                report_owed = :ro,
                budget_used = CAST(:bu AS jsonb),
                worktree_recyclable = TRUE
            WHERE id = :mid AND status = 'running'
        """),
        {"st": body.status, "mid": mission_id,
         "summary": _dumps({**body.summary, "evidence": evidence}),
         "ro": report_owed,
         "report_id": body.report_id,
         "fs": body.fail_stage,
         "bu": _budget_dumps(budget_used)},
    )
    if row["session_id"]:
        append_event(db, row["session_id"], "decision", {
            "status": body.status, "summary": body.summary,
            "branch": body.branch, "head_commit": body.head_commit,
        })
        session_status = "completed" if body.status == "succeeded" else "failed"
        db.execute(
            text("UPDATE tensor_agent_sessions SET status=:st, closed_at=now() WHERE id=:sid"),
            {"st": session_status, "sid": row["session_id"]},
        )
    # AOG SPEC §7.1：succeeded mission 完结即生成待评价记录（S×E 记录流入口）。
    # 表缺失/迁移未上时只告警，绝不阻断完结主流程（fail-open）。
    if body.status == "succeeded":
        try:
            from api.outcome_evaluations import ensure_pending_for_mission, ensure_schema
            ensure_schema(db)
            ensure_pending_for_mission(db, mission)
        except Exception as _exc:  # pragma: no cover - 部署面兜底
            logging.getLogger(__name__).warning("outcome_evaluations pending record skipped: %s", _exc)
    db.commit()
    # IN35-N07：终态事件驱动增量评价 + 积压排空（pending > 阈值时）。
    # 完全旁路：失败只告警，绝不改变完结主流程的返回体与状态机（判据 J4）。
    try:
        from tools.evaluation_ops import triggers as eval_triggers
        eval_triggers.ensure_tables(db)
        eval_triggers.on_mission_terminal(db, mission_id, status=body.status, commit=True,
                                         source="mission_finish_hook")
        if eval_triggers.should_drain(db)["trigger"]:
            eval_triggers.drain_backlog(db, commit=True, batch=100, limit=200,
                                        trigger_kind="threshold_hook")
    except Exception as _exc:  # pragma: no cover - 部署面兜底
        logging.getLogger(__name__).warning("eval timeliness hook skipped: %s", _exc)
    # tb-eval-loop ①：完结即触发 TensorBench 评价（挂 FEAT-TENSORBENCH 锚或声明级别≥4）。
    # 递交的是集群队列作业（node 留空由调度器指派）；失败只告警，绝不改任务终态。
    try:
        from tools.tensorbench_eval import store as tb_store
        tb_store.ensure_schema(db)
        tb_store.on_mission_terminal(db, mission_id, status=body.status)
    except Exception as _exc:  # pragma: no cover - 部署面兜底
        logging.getLogger(__name__).warning("tensorbench eval trigger skipped: %s", _exc)
    # 记忆回路终态钩子（①写入 / ③命中 / ④下游影响）：完全旁路，失败只告警。
    loop_res = _memory_loop_complete(db, mission_id, body.status, mission.get("goal") or "",
                                     mission.get("repo") or "", body.summary or {},
                                     body.report_id, body.branch)
    return {"id": mission_id, "status": body.status, "approval_id": None,
            "report_owed": report_owed, "report_id": body.report_id, "memory_loop": loop_res}


class StopRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


@router.post("/{mission_id}/stop",
             dependencies=[Depends(require_role("ADMIN", "MANAGER"))])
def stop_mission(
    mission_id: int,
    body: StopRequest | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    row = _load_mission(db, mission_id, user, lock=True)
    if row["status"] in TERMINAL:
        raise HTTPException(status_code=409, detail=f"mission already {row['status']}")
    # FP15-BUDGET-ACCOUNTING：owner 停止也是终态，同样落预算记账
    record_budget_used(db, mission_id, row=row)
    db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET status = 'stopped', finished_at = now()
            WHERE id = :mid AND status NOT IN ('succeeded', 'failed', 'stopped')
        """),
        {"mid": mission_id},
    )
    if row["session_id"]:
        append_event(db, row["session_id"], "decision", {
            "status": "stopped", "stop_condition": "owner_stopped",
            "reason": (body.reason if body else None) or "owner requested",
        })
        db.execute(
            text("UPDATE tensor_agent_sessions SET status='stopped', closed_at=now() WHERE id=:sid"),
            {"sid": row["session_id"]},
        )
    rid = archive_mission_report(db, row, outcome='stopped',
        summary={'stop_condition': (body.reason if body else None) or 'owner requested'})
    db.commit()
    return {"id": mission_id, "status": "stopped", "report_id": rid}


class ReclaimRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=120)


@router.post("/{mission_id}/reclaim", dependencies=[Depends(require_auth)])
def reclaim_mission(
    mission_id: int,
    body: ReclaimRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Daemon-restart recovery: the same agent re-arms its own claim."""
    require_factory_agent(user)
    mission = _load_mission(db, mission_id, user, lock=True)
    row = db.execute(
        text("""SELECT id, status, claimed_by, claimed_user_id, session_id,
                       acceptance_criteria, acceptance_criteria_sha256,
                       acceptance_criteria_frozen_at, acceptance_criteria_version,
                       acceptance_criteria_freeze_source
                FROM tensor_dev_missions WHERE id = :mid"""),
        {"mid": mission_id},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="mission not found")
    if row["status"] not in ("claimed", "running"):
        raise HTTPException(status_code=409, detail=f"cannot reclaim status {row['status']}")
    if row["claimed_by"] != body.agent_id or row["claimed_user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="claim belongs to another agent")
    criteria = row.get("acceptance_criteria") or []
    if row.get("acceptance_criteria_frozen_at") is not None and not verify_frozen_acceptance_criteria(
        criteria, row.get("acceptance_criteria_sha256")
    ):
        raise HTTPException(status_code=409, detail="frozen acceptance criteria fingerprint mismatch")
    token = str(uuid.uuid4())
    new_status = "running" if row["status"] == "awaiting_acceptance" else row["status"]
    db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET claim_token = :tok, heartbeat_at = now(), status = :st
            WHERE id = :mid AND status IN ('claimed', 'running')
        """),
        {"tok": token, "st": new_status, "mid": mission_id},
    )
    execution_attempt = latest_attempt(db, mission_id, int(mission["organization_id"]))
    if row["session_id"]:
        append_event(db, row["session_id"], "note",
                     {"subtype": "mission_reclaimed", "agent": body.agent_id})
    db.commit()
    return {
        "id": mission_id,
        "claim_token": token,
        "attempt_id": execution_attempt["attempt_id"] if execution_attempt else None,
        "attempt_number": execution_attempt["attempt_number"] if execution_attempt else None,
        "status": new_status,
        "acceptance_criteria": criteria,
        "acceptance_criteria_sha256": row.get("acceptance_criteria_sha256"),
        "acceptance_criteria_frozen_at": _iso(row.get("acceptance_criteria_frozen_at")),
        "acceptance_criteria_version": row.get("acceptance_criteria_version") or 1,
        "acceptance_criteria_freeze_source": row.get("acceptance_criteria_freeze_source") or "legacy_unfrozen",
        "acceptance_criteria_status": (
            "declared" if criteria and row.get("acceptance_criteria_freeze_source") == "mission_created"
            else "legacy_frozen_at_start" if criteria and row.get("acceptance_criteria_freeze_source") == "legacy_start"
            else "not_declared" if not criteria else "legacy_unfrozen"
        ),
    }


class RefillRequest(BaseModel):
    """换班不换人：给非 agent 过失终态（agent_lost/budget_exceeded）的 mission
    补预算重新排队。灵魂——native_messages 检查点、worktree、常驻记忆——在
    主机侧原样保留，daemon 重 claim 后原位续跑；goal 作为新班次开场重述。"""
    add_tool_calls: int = Field(default=0, ge=0, le=10000)
    add_wall_seconds: int = Field(default=0, ge=0, le=864000)
    add_tokens: int = Field(default=0, ge=0, le=10_000_000_000)
    model: str | None = Field(default=None, min_length=2, max_length=64)
    note: str | None = Field(default=None, max_length=500)


@router.post("/{mission_id}/refill",
             dependencies=[Depends(require_role("ADMIN", "MANAGER"))])
def refill_mission(
    mission_id: int,
    body: RefillRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    # 行锁（PR #22 初审第 2 点）：并发 refill 的第二个请求阻塞在 FOR UPDATE，
    # 等第一个提交后看到 queued → 409；UPDATE 再带状态条件双保险，杜绝
    # 重复加预算/覆盖审计
    row = db.execute(
        text("""
            SELECT id, organization_id, goal, repo, base_ref, co_repos,
                   parent_mission_id, budget, runner, origin,
                   model, agent_session_id, worker_role, campaign_id, campaign_phase, status, claim_token, claimed_by, session_id, result,
                   created_by, created_at, heartbeat_at, finished_at
            FROM tensor_dev_missions WHERE id = :mid
            FOR UPDATE
        """),
        {"mid": mission_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="mission 不存在")
    if int(row["organization_id"]) != resolved_org(None, user, db):
        raise HTTPException(status_code=404, detail="mission not found")
    if row["status"] not in TERMINAL:
        raise HTTPException(
            status_code=409,
            detail=f"mission 状态 {row['status']}——refill 只作用于终态")
    result = row["result"] or {}
    if isinstance(result, str):
        result = json.loads(result)
    stop = (result or {}).get("stop_condition")
    # infra 类终局可续班（m50 实证：LLM 端点抖动→agent_crash，检查点完好
    # 却无资格 refill）；honest FAIL 类（finished_without_acceptance/
    # owner_stopped）仍拒绝——那是 agent 自身结论，重派而非续班
    # 11-18 扩词（owner 批准）：worker 死因只落 evidence.checks.fail_stage
    # 不写 stop_condition——fail_stage 的 infra 词同权放行，免逐单 DB 归一；
    # no_progress 与 *+forced_finish 仍拒 = agent 自身终局。
    _ev = (result or {}).get("evidence")
    _ch = _ev.get("checks") if isinstance(_ev, dict) else {}
    fail_stage = ((_ch or {}).get("fail_stage")
                  or (result or {}).get("fail_stage"))
    if (stop not in ("agent_lost", "budget_exceeded", "agent_crash",
                     "gateway_unavailable")
            and fail_stage not in ("llm_error", "wall_exhausted",
                                   "budget_exhausted")):
        raise HTTPException(
            status_code=409,
            detail=f"stop_condition={stop!r} fail_stage={fail_stage!r} "
                   "非 infra 类终局（stop_condition: agent_lost/budget_exceeded/"
                   "agent_crash/gateway_unavailable；fail_stage: llm_error/"
                   "wall_exhausted/budget_exhausted）——agent 自身终局（如 "
                   "honest FAIL）请重新派发，不要 refill")
    if (body.add_tool_calls, body.add_wall_seconds, body.add_tokens,
            body.model) == (0, 0, 0, None):
        raise HTTPException(status_code=422, detail="refill 至少补一项预算或换 model")
    audit = _dumps({
        "refill": {
            "by": user.get("username") if isinstance(user, dict) else None,
            "note": body.note,
            "added": {"tool_calls": body.add_tool_calls,
                      "wall_seconds": body.add_wall_seconds,
                      "tokens": body.add_tokens},
            "model": body.model,
        },
    })
    updated = db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET status = 'queued', claim_token = NULL, claimed_by = NULL,
                finished_at = NULL, heartbeat_at = now(),
                model = COALESCE(:model, model),
                budget = budget || jsonb_build_object(
                    'max_tool_calls',
                        COALESCE((budget->>'max_tool_calls')::int, 0) + :tc,
                    'max_wall_seconds',
                        COALESCE((budget->>'max_wall_seconds')::int, 0) + :ws,
                    'max_tokens',
                        COALESCE((budget->>'max_tokens')::bigint, 0) + :tk),
                result = (result - 'stop_condition') || CAST(:audit AS jsonb)
            WHERE id = :mid AND status IN ('succeeded', 'failed', 'stopped')
            RETURNING status, model, budget
        """),
        {"mid": mission_id, "model": body.model, "tc": body.add_tool_calls,
         "ws": body.add_wall_seconds, "tk": body.add_tokens, "audit": audit},
    ).mappings().first()
    if updated is None:
        # 行锁下仍变不了状态=并发对手先落地：明确冲突，不重复记账
        db.rollback()
        raise HTTPException(
            status_code=409, detail="并发 refill：已被另一请求先行处理")
    if row["session_id"]:
        # 会话是灵魂的载体：随 refill 重开，事件流留续跑审计
        db.execute(
            text("UPDATE tensor_agent_sessions "
                 "SET status='active', closed_at=NULL WHERE id=:sid"),
            {"sid": row["session_id"]},
        )
        append_event(db, row["session_id"], "decision", {
            "status": "queued", "stop_condition": "refilled",
            "note": body.note, "by": user.get("username")
            if isinstance(user, dict) else None,
        })
    db.commit()
    return {"id": mission_id, "status": updated["status"],
            "model": updated["model"], "budget": updated["budget"]}


# ───────────────────────── provenance chain ─────────────────────────

@router.get("/{mission_id}/provenance", dependencies=[Depends(require_auth)])
def get_provenance(
    mission_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Return the full provenance chain for a mission:
    dispatch → worktree → branch → PR → report → reproduction.
    Each node has {present: bool, data: {...}} so the UI can render breaks.
    """
    row = _load_mission(db, mission_id, user)
    org_id = resolved_org(None, user, db)
    from api.tenant_access import is_admin
    if int(row["organization_id"]) != int(org_id) and not is_admin(user):
        raise HTTPException(status_code=404, detail="mission not found")

    result = row["result"] or {}
    evidence = result.get("evidence", {})
    branch_name = evidence.get("branch") or f"agent/m{mission_id}"
    head_commit = evidence.get("head_commit")

    # 1. Dispatch node
    dispatch = {
        "present": True,
        "data": {
            "mission_id": row["id"],
            "goal": row["goal"],
            "repo": row["repo"],
            "base_ref": row["base_ref"],
            "co_repos": list(row["co_repos"] or []),
            "runner": row["runner"],
            "origin": row["origin"],
            "model": row.get("model"),
            "worker_role": row.get("worker_role"),
            "parent_mission_id": row.get("parent_mission_id"),
            "status": row["status"],
            "created_at": _iso(row["created_at"]),
            "created_by": row["created_by"],
        }
    }

    # 2. Worktree node (from session / result)
    worktree_path = result.get("worktree") or result.get("work_dir")
    session_id = row["session_id"]
    worktree = {
        "present": bool(worktree_path or session_id),
        "data": {
            "path": worktree_path,
            "session_id": session_id,
        }
    }

    # 3. Branch node
    branch = {
        "present": True,  # branch always derivable
        "data": {
            "name": branch_name,
            "head_commit": head_commit,
            "base_ref": row["base_ref"],
            "repo": row["repo"],
        }
    }

    # 4. PR node (from result or checks)
    pr_url = result.get("pr_url") or result.get("pull_request_url")
    pr_number = result.get("pr_number") or result.get("pull_request_number")
    checks = evidence.get("checks", {})
    pr = {
        "present": bool(pr_url or pr_number),
        "data": {
            "url": pr_url,
            "number": pr_number,
            "checks": checks,
        }
    }

    # 5. Report node (linked by mission_id)
    report_rows = db.execute(
        text("""
            SELECT id, title, summary, scenario_key, stage, status, created_at
            FROM tensor_reports
            WHERE mission_id = :mid AND organization_id = :org
            ORDER BY created_at DESC
        """),
        {"mid": mission_id, "org": org_id},
    ).mappings().all()
    reports = {
        "present": len(report_rows) > 0,
        "data": [{
            "id": r["id"],
            "title": r["title"],
            "summary": r["summary"],
            "scenario_key": r["scenario_key"],
            "stage": r["stage"],
            "status": r["status"],
            "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
        } for r in report_rows]
    }

    # 6. Reproduction node (runs registered via executions)
    # Look for runs linked through executions that share the scenario
    # or through result.registered_run_ids
    run_ids = result.get("registered_run_ids", [])
    if not run_ids and session_id:
        # Check if any execution session registered runs
        exec_runs = db.execute(
            text("""
                SELECT registered_run_ids FROM tensor_executions
                WHERE organization_id = :org
                  AND registered_run_ids IS NOT NULL
                  AND jsonb_array_length(registered_run_ids) > 0
                ORDER BY id DESC LIMIT 5
            """),
            {"org": org_id},
        ).mappings().all()
        for er in exec_runs:
            run_ids.extend(er["registered_run_ids"] or [])

    runs = {
        "present": len(run_ids) > 0,
        "data": [{"run_id": rid} for rid in run_ids]
    }

    # Approval node
    approval_row = db.execute(
        text("""
            SELECT id, kind, status, reason, decided_by, decided_at, decision_note, created_at
            FROM tensor_approval_requests WHERE mission_id = :mid
            ORDER BY id DESC LIMIT 1
        """),
        {"mid": mission_id},
    ).mappings().first()
    approval = {
        "present": approval_row is not None,
        "data": {
            "id": approval_row["id"],
            "kind": approval_row["kind"],
            "status": approval_row["status"],
            "reason": approval_row["reason"],
            "decided_by": approval_row["decided_by"],
            "decided_at": _iso(approval_row["decided_at"]) if approval_row else None,
            "decision_note": approval_row["decision_note"] if approval_row else None,
            "created_at": approval_row["created_at"].isoformat() if approval_row and approval_row.get("created_at") else None,
        } if approval_row else None
    }

    # Children (sub-missions)
    child_rows = db.execute(
        text("""
            SELECT id, goal, repo, status, model, created_at, finished_at
            FROM tensor_dev_missions WHERE parent_mission_id = :mid ORDER BY id
        """),
        {"mid": mission_id},
    ).mappings().all()
    children = {
        "present": len(child_rows) > 0,
        "data": [{
            "id": c["id"],
            "goal": c["goal"],
            "repo": c["repo"],
            "status": c["status"],
            "model": c["model"],
            "created_at": _iso(c["created_at"]),
            "finished_at": _iso(c["finished_at"]),
        } for c in child_rows]
    }

    # Chain completeness: count how many of the 6 core nodes are present
    core_nodes = [dispatch, worktree, branch, pr, reports, runs]
    chain_score = sum(1 for n in core_nodes if n["present"])

    return {
        "mission_id": mission_id,
        "chain_score": chain_score,
        "chain_max": 6,
        "nodes": {
            "dispatch": dispatch,
            "worktree": worktree,
            "branch": branch,
            "pr": pr,
            "reports": reports,
            "runs": runs,
            "approval": approval,
            "children": children,
        }
    }

# ───────────────────────── capability delta ─────────────────────────
# SPEC §7: every accepted mission books exactly one capability delta row
# (written by the dev_acceptance approve hook in tensor_approvals). This
# read endpoint surfaces it for mission detail + the org capability view.

@router.get("/{mission_id}/capability-delta", dependencies=[Depends(require_auth)])
def get_capability_delta(
    mission_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    row = _load_mission(db, mission_id, user)
    org_id = resolved_org(None, user, db)
    from api.tenant_access import is_admin
    if int(row["organization_id"]) != int(org_id) and not is_admin(user):
        raise HTTPException(status_code=404, detail="mission not found")

    delta = db.execute(
        text("""
            SELECT id, mission_id, category, summary, reason, artifacts, evidence,
                   card_id, reviewer, created_at
            FROM tensor_capability_deltas WHERE mission_id = :mid
        """),
        {"mid": mission_id},
    ).mappings().first()
    if not delta:
        raise HTTPException(status_code=404, detail="capability delta not booked")
    return {
        "id": delta["id"],
        "mission_id": delta["mission_id"],
        "category": delta["category"],
        "summary": delta["summary"],
        "reason": delta["reason"],
        "artifacts": delta["artifacts"] if not isinstance(delta["artifacts"], str) else json.loads(delta["artifacts"]),
        "evidence": delta["evidence"] if not isinstance(delta["evidence"], str) else json.loads(delta["evidence"]),
        "card_id": delta["card_id"],
        "reviewer": delta["reviewer"],
        "created_at": delta["created_at"].isoformat() if hasattr(delta["created_at"], "isoformat") else delta["created_at"],
    }


# ───────────────────────── report owed queue ─────────────────────────
# Missions that completed with status='succeeded' but no report_id are
# marked report_owed=true. This queue surfaces them for the report_watch
# daemon to dispatch catch-up reports.

@router.get("/report-owed/queue", dependencies=[Depends(require_auth)])
def report_owed_queue(
    limit: int = 100,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """List missions with report_owed=true (succeeded but no report published)."""
    org_id = resolved_org(None, user, db)
    rows = db.execute(
        text("""
            SELECT id, goal, repo, status, finished_at, created_at,
                   result->>'headline' as headline,
                   EXTRACT(EPOCH FROM (now() - finished_at))/86400 as days_without_report
            FROM tensor_dev_missions
            WHERE organization_id = :org
              AND report_owed = TRUE
              AND status = 'succeeded'
            ORDER BY finished_at ASC
            LIMIT :limit
        """),
        {"org": org_id, "limit": min(max(limit, 1), 500)},
    ).mappings().all()
    items = [
        {
            "mission_id": r["id"],
            "goal": r["goal"],
            "repo": r["repo"],
            "headline": r["headline"],
            "finished_at": r["finished_at"].isoformat() if r["finished_at"] else None,
            "days_without_report": round(float(r["days_without_report"] or 0), 1),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


@router.get("/report-owed/count", dependencies=[Depends(require_auth)])
def report_owed_count(
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Return count of missions with report_owed=true for dashboard badge."""
    org_id = resolved_org(None, user, db)
    count = db.execute(
        text("""
            SELECT COUNT(*) as cnt
            FROM tensor_dev_missions
            WHERE organization_id = :org
              AND report_owed = TRUE
              AND status = 'succeeded'
        """),
        {"org": org_id},
    ).scalar()
    return {"report_owed_count": count}


@router.post("/{mission_id}/link-report", dependencies=[Depends(require_auth)])
def link_report_to_mission(
    mission_id: int,
    body: dict,
    db: Session = Depends(get_db),
    user: dict = Depends(require_auth),
):
    """Link a published report to a mission, clearing the report_owed flag."""
    report_id = body.get("report_id")
    if not report_id:
        raise HTTPException(status_code=422, detail="report_id is required")
    
    # Verify report exists and belongs to this mission
    report = db.execute(
        text("""
            SELECT id, mission_id FROM tensor_reports
            WHERE id = :rid AND organization_id = :org
        """),
        {"rid": report_id, "org": resolved_org(None, user, db)},
    ).mappings().first()
    if not report:
        raise HTTPException(status_code=404, detail="report not found")
    
    # Update mission to link report and clear report_owed
    db.execute(
        text("""
            UPDATE tensor_dev_missions
            SET report_id = :rid, report_owed = FALSE
            WHERE id = :mid AND organization_id = :org
        """),
        {"rid": report_id, "mid": mission_id, "org": resolved_org(None, user, db)},
    )
    db.commit()
    return {"mission_id": mission_id, "report_id": report_id, "report_owed": False}
