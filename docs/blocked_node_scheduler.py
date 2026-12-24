#!/usr/bin/env python3
"""blocked_node_scheduler —— blocked 节点自愈调度接线。

职责：按周期触发 tools/blocked_node_triage.py 对 INFRA_RETRYABLE 类 blocked 节点
做小批 --apply（--max-batch 5 起步），SUBSTANTIVE_FAIL 类留人工/仲裁出口。

调度接线方案（三选一，本实现采用方案 C：standalone 可调用模块）
--------------------------------------------------------------------------
方案 A（推荐生产）：systemd timer + 本脚本
  - 安装 /etc/systemd/system/blocked-node-scheduler.timer
  - 每 30 分钟触发一次，每次最多复活 5 个节点
  - 日志输出到 journal

方案 B：crontab
  - crontab -e 添加：*/30 * * * * /path/to/blocked_node_scheduler.py --apply --max-batch 5 >> /var/log/blocked_node_scheduler.log 2>&1

方案 C（本实现）：standalone 可调用模块，供任何调度器（Airflow/Celery/自定义）导入

本模块**不修改** tools/blocked_node_triage.py，仅通过子进程调用 + 独立 plan_reactivation
步骤完成调度接线闭环。

事件契约（block_resolved）：
  from=blocked / to=pending / cause=infra_retry / revival=N
  其中 N = 本次是第几次复活（metadata.infra_revivals 递增）

plan_reactivation 事件契约（plan_updated）：
  from=completed / to=active / cause=blocked_triage_revival
  附带 node_count = 该 plan 当前 pending 节点数
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── 路径配置 ────────────────────────────────────────────────────────────────
_WORK_DIR = Path(__file__).resolve().parent.parent
TOOL_PATH = _WORK_DIR / "tools" / "blocked_node_triage.py"
ARTIFACTS_DIR = _WORK_DIR / "artifacts" / "scheduler_runs"

# 允许的事件类型（来自 campaign_events_event_type_check 约束）
ALLOWED_EVENT_TYPES = frozenset([
    "block_resolved", "mission_completed", "mission_dispatched",
    "node_status_change", "plan_updated", "snapshot_taken",
])

# 确保 tools 模块可导入
if str(_WORK_DIR) not in sys.path:
    sys.path.insert(0, str(_WORK_DIR))


def _run_triage(
    *,
    apply: bool = False,
    max_batch: int = 5,
    max_revivals: int = 3,
    db: str = "tensorplatform",
    host: str = "127.0.0.1",
    user: str = "foundation",
    json_out: Optional[str] = None,
) -> Dict[str, Any]:
    """调用 blocked_node_triage.py 子进程，返回结果 JSON。

    注意：本模块不修改 triage 工具，因此不支持 --reactivate-plan 参数。
    plan_reactivation 作为独立步骤执行。
    """
    cmd = [
        sys.executable, str(TOOL_PATH),
        "--db", db,
        "--host", host,
        "--user", user,
        "--max-batch", str(max_batch),
        "--max-revivals", str(max_revivals),
        "--format", "json",
    ]
    if apply:
        cmd.append("--apply")
    if json_out:
        cmd.extend(["--json-out", json_out])

    env = os.environ.copy()
    env["TP_PG_DB"] = db
    env["TP_PG_HOST"] = host
    env["TP_PG_USER"] = user

    result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
    if result.returncode not in (0, 3):
        raise RuntimeError(f"triage failed (rc={result.returncode}): {result.stderr[:500]}")

    output = json.loads(result.stdout)
    if json_out:
        with open(json_out, "r") as f:
            output = json.load(f)
    return output


def _reactivate_completed_plans(
    plan_ids: List[int],
    db: str = "tensorplatform",
    host: str = "127.0.0.1",
    user: str = "foundation",
) -> Dict[str, Any]:
    """独立 plan_reactivation：把 completed plan 翻回 active。

    这是 m34826 发现的调度接线缺口修复（Option A）：
    复活节点后，若其所属 plan 为 completed，则同事务翻回 active，
    使 dispatcher 能消费这些 pending 节点。

    使用 plan_updated 事件类型（在 campaign_events_event_type_check 约束内）。
    通过 PsqlTransport.execute 执行以确保权限正确。
    """
    if not plan_ids:
        return {"reactivated": 0, "plan_ids": []}

    # 去重
    plan_ids = sorted(set(plan_ids))

    # 构建 SQL：批量 reactivate
    sql = "BEGIN;\n"
    for pid in plan_ids:
        sql += (
            f"WITH upd AS (\n"
            f"  UPDATE campaign_plans\n"
            f"     SET status = 'active', updated_at = now()\n"
            f"   WHERE id = {pid} AND status = 'completed'\n"
            f"  RETURNING id\n"
            f")\n"
            f"INSERT INTO campaign_events (organization_id, plan_id, event_type, detail)\n"
            f"SELECT p.organization_id, upd.id, 'plan_updated',\n"
            f"       jsonb_build_object('from', 'completed', 'to', 'active', "
            f"'cause', 'blocked_triage_revival', 'node_count', "
            f"(SELECT count(*) FROM campaign_nodes WHERE plan_id = upd.id AND status = 'pending'))\n"
            f"  FROM upd\n"
            f"  JOIN campaign_plans p ON p.id = upd.id AND p.organization_id IS NOT NULL;\n"
        )
    sql += "COMMIT;\n"

    # 使用 PsqlTransport 执行以确保权限正确
    from tools.blocked_node_triage import PsqlTransport
    transport = PsqlTransport(db=db, host=host, user=user)
    try:
        result = transport.execute(sql)
        return {"reactivated": len(plan_ids), "plan_ids": plan_ids}
    except Exception as e:
        raise RuntimeError(f"plan_reactivation failed: {e}")


def run_cycle(
    *,
    apply: bool = False,
    max_batch: int = 5,
    max_revivals: int = 3,
    reactivate_plan: bool = False,
    db: str = "tensorplatform",
    host: str = "127.0.0.1",
    user: str = "foundation",
    cycle_id: Optional[str] = None,
) -> Dict[str, Any]:
    """执行一次调度周期。

    流程：
    1. dry-run 分诊（获取 blocked 快照与决策）
    2. 若 apply=True：执行 triage --apply
    3. 若 reactivate_plan=True：对复活节点所属 completed plan 执行 plan_reactivation
    4. 记录结果到 artifacts/

    返回：完整周期结果字典（可机检）。
    """
    cycle_id = cycle_id or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    result: Dict[str, Any] = {
        "cycle_id": cycle_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "apply" if apply else "dry-run",
        "max_batch": max_batch,
        "max_revivals": max_revivals,
        "reactivate_plan": reactivate_plan,
    }

    # Step 1: dry-run 分诊（获取 blocked 计数）
    triage_result = _run_triage(
        apply=False, max_batch=max_batch, max_revivals=max_revivals,
        db=db, host=host, user=user,
    )
    result["blocked_before"] = triage_result.get("blocked_before", 0)
    result["by_class"] = triage_result.get("by_class", {})
    result["by_decision"] = triage_result.get("by_decision", {})
    result["coverage_ok"] = triage_result.get("coverage_ok", False)

    # Step 2: apply（若启用）
    if apply and triage_result.get("selected_count", 0) > 0:
        json_out = str(ARTIFACTS_DIR / f"triage_{cycle_id}.json")
        triage_result = _run_triage(
            apply=True, max_batch=max_batch, max_revivals=max_revivals,
            db=db, host=host, user=user,
            json_out=json_out,
        )
        result["requeued"] = triage_result.get("requeued", 0)
        result["blocked_after"] = triage_result.get("blocked_after", 0)

        # Step 3: 独立 plan_reactivation（若启用）
        if reactivate_plan:
            selected = triage_result.get("decisions", [])
            requeue_nodes = [d for d in selected if d.get("decision") == "requeue"]
            plan_ids = [d["plan_id"] for d in requeue_nodes if d.get("plan_id")]
            if plan_ids:
                react_result = _reactivate_completed_plans(
                    plan_ids, db=db, host=host, user=user,
                )
                result["plans_reactivated"] = react_result["reactivated"]
                result["reactivated_plan_ids"] = react_result["plan_ids"]

        # 保存 apply 结果
        with open(str(ARTIFACTS_DIR / f"apply_{cycle_id}.json"), "w") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    else:
        result["requeued"] = 0
        result["blocked_after"] = result["blocked_before"]

    # Step 4: 保存周期结果
    with open(str(ARTIFACTS_DIR / f"cycle_{cycle_id}.json"), "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return result


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="blocked_node_scheduler.py",
        description="blocked 节点自愈调度接线：按周期触发 triage 对 INFRA_RETRYABLE "
                    "类 blocked 节点做小批 --apply（--max-batch 5 起步）。",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--apply", action="store_true",
                   help="执行写库（默认 dry-run）")
    p.add_argument("--max-batch", type=int, default=5,
                   help="单次运行最多解封多少个节点（硬上限）")
    p.add_argument("--max-revivals", type=int, default=3,
                   help="每节点复活预算上限")
    p.add_argument("--reactivate-plan", action="store_true", default=False,
                   help="复活节点时，独立步骤把所属 completed plan 翻回 active")
    p.add_argument("--db", default=os.environ.get("TP_PG_DB", "tensorplatform"), help="数据库名")
    p.add_argument("--host", default=os.environ.get("TP_PG_HOST", "127.0.0.1"), help="PG 主机")
    p.add_argument("--user", default=os.environ.get("TP_PG_USER", "foundation"), help="PG 用户")
    p.add_argument("--cycle-id", default="", help="周期 ID（默认自动生成）")
    p.add_argument("--json-out", default="", help="结果 JSON 输出路径（默认 artifacts/scheduler_runs/）")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = run_cycle(
            apply=args.apply,
            max_batch=args.max_batch,
            max_revivals=args.max_revivals,
            reactivate_plan=args.reactivate_plan,
            db=args.db,
            host=args.host,
            user=args.user,
            cycle_id=args.cycle_id or None,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
