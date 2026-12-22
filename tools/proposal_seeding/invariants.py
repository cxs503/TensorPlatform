"""播种管线不变量层（m34444 / p9047seed-n11）：把「提案→仲裁→播种→激活」链路的
观测缺口转成机器可执行的门，使链路在无人值守下自持运行。

为什么需要这一层
----------------
wave3 仲裁（m34167）的聚合/去重/门校验是**人工**完成的：中间产物（聚合矩阵、门逐项
结果）没有落成机器可读工件，唯一机器可读的记录是播种进库的 plan 9495（11 节点）。
这就是「遥测缺口」——链路跑完了，但没有任何机器判据能回答：

* 同一输入再跑一遍，ext_id 序列是否逐字节一致（幂等）？
* 门真的能抓住手工注入的环 / 越界依赖 / 幻觉 ext_id 吗（负控）？
* 本波 11 节点 plan 的 8 项硬校验是否全绿、拓扑序是否与里程碑序一致（回归基线）？

本模块把这三个问题落成**代码断言**（数字或布尔），全部由 :mod:`gate` 独立复核
（门不是播种器的自我声明），结果写 JSON 工件供下一波同口径复测——未改善即 honest FAIL。

零领域语义纪律：本模块只认识 ``plan / node / ext_id / milestone / repo``；
物理域词、域判据一律经输入工件（DB 快照 JSON）注入，代码内无字面量域词。

三条机器判据（与任务书 C1/C2/C3 一一对应）
------------------------------------------
* :func:`check_idempotency`   —— C1：同一输入两次运行，ext_id 序列逐字节一致；
* :func:`check_negative_controls` —— C2：注入环 / 越界依赖 / 幻觉 ext_id 三类负控，
  3/3 被门抓住；
* :func:`check_regression_baseline` —— C3：本波 11 节点 plan 重放，8 项硬校验全绿
  且拓扑序与里程碑序一致。
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .config import SeedingConfig
from .gate import check_plan, topological_order
from .model import PlanNode, digest

SCHEMA = "proposal-seeding-invariants/1.0"

# 8 项硬校验的规范名（与 gate.check_plan 的 checks[].name 一一对应）
HARD_CHECK_NAMES = (
    "node_count_range",
    "ext_id_unique_intra",
    "ext_id_unique_global",
    "repo_whitelist",
    "dag_acyclic",
    "deps_within_plan",
    "milestone_coverage",
    "maturity_count",
)

# 三类负控的规范名（C2）
NEGATIVE_CONTROL_NAMES = ("cycle", "dep_outside_plan", "hallucinated_ext_id")


# ---------------------------------------------------------------------------
# DB 快照 → 门规范形态
# ---------------------------------------------------------------------------
def db_snapshot_to_plan(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    """把战役库 plan 快照（节点依赖用**节点 ID**）转成机器门的规范形态
    （节点依赖用**计划内 1 基序号**）。

    快照口径（``/tensor/campaigns/plans/<id>`` + ``/nodes`` + ``/milestones``）::

        {"plan": {...}, "nodes": [{id, milestone_id, name, dependencies:[id,...],
                                   metadata:{ext_id, repo, is_maturity, goal, ...}}],
         "milestones": [{id, name, ...}]}

    转换规则（全部确定性，同一快照两次转换逐字节一致）：
    * ``index`` = 节点在快照中的位置（1 基）；
    * ``milestone`` = 节点 milestone_id 在里程碑列表中的位置（0 基）；
    * ``dependencies`` = 依赖节点 ID → 计划内序号；引用了计划外 ID 的依赖**原样保留**
      （越界依赖必须能被门抓住，而不是在适配层被静默丢弃）。
    """
    raw_nodes = list(snapshot.get("nodes", []))
    raw_milestones = list(snapshot.get("milestones", []))
    id_to_index = {int(n["id"]): i + 1 for i, n in enumerate(raw_nodes)}
    id_to_milestone = {int(m["id"]): i for i, m in enumerate(raw_milestones)}

    nodes: list[dict[str, Any]] = []
    for i, raw in enumerate(raw_nodes):
        md = raw.get("metadata") or {}
        deps = [int(d) for d in raw.get("dependencies", [])]
        nodes.append({
            "index": i + 1,
            "ext_id": str(md.get("ext_id") or f"node-{i + 1}"),
            "name": str(raw.get("name") or ""),
            "repo": str(md.get("repo") or raw.get("repo") or ""),
            "milestone": id_to_milestone.get(int(raw.get("milestone_id", -1)), 0),
            "goal": str(md.get("goal") or ""),
            "dependencies": [id_to_index.get(d, d) for d in deps],
            "is_maturity": bool(md.get("is_maturity", False)),
            "metadata": {
                "node_id": int(raw["id"]),
                "ext_id": str(md.get("ext_id") or ""),
                "repo": str(md.get("repo") or ""),
                "is_maturity": bool(md.get("is_maturity", False)),
                "criteria": list(md.get("acceptance_criteria") or []),
            },
        })

    milestones = [{
        "index": i,
        "name": str(raw_milestones[i].get("name") or f"M{i + 1}"),
        "node_indices": [n["index"] for n in nodes
                         if n["milestone"] == i],
    } for i in range(len(raw_milestones))]

    plan = dict(snapshot.get("plan") or {})
    return {
        "schema": "proposal-seeding-plan/1.0",
        "plan_id": str(plan.get("id") or plan.get("plan_id") or ""),
        "wave": str(plan.get("name") or ""),
        "name": str(plan.get("title") or plan.get("name") or ""),
        "milestones": milestones,
        "nodes": nodes,
        "overflow": [],
        "meta": {
            "origin": "db-snapshot",
            "source_plan_id": str(plan.get("id") or ""),
            "seed_report": plan.get("metadata", {}).get("seed_report", {}),
        },
    }


def milestone_order(plan: Mapping[str, Any]) -> list[int]:
    """里程碑序：按里程碑 index 升序展开节点序号（回归基线的「期望拓扑序」口径）。"""
    order: list[int] = []
    for m in sorted(plan.get("milestones", []), key=lambda x: int(x.get("index", 0))):
        order.extend(int(i) for i in m.get("node_indices", []))
    return order


def topological_order_matches_milestones(plan: Mapping[str, Any]) -> dict[str, Any]:
    """C3 的拓扑序判据：Kahn 拓扑序必须与里程碑序**逐位一致**。

    播种器的构造性保证是「里程碑内串联 + 依赖只指向更早节点」，因此合法 plan 的
    拓扑序唯一且等于里程碑展开序；手工改 plan 若破坏该性质，这里会给出首个分歧位。
    """
    nodes = [PlanNode.from_dict(n) for n in plan.get("nodes", [])]
    order, cycle = topological_order(nodes)
    expected = milestone_order(plan)
    first_divergence = None
    if len(order) != len(expected):
        first_divergence = 0
    else:
        for pos, (a, b) in enumerate(zip(order, expected)):
            if a != b:
                first_divergence = pos
                break
    return {
        "topological_order": order,
        "milestone_order": expected,
        "cycle_nodes": cycle,
        "matches": (not cycle and order == expected),
        "first_divergence": first_divergence,
    }


# ---------------------------------------------------------------------------
# C1 幂等
# ---------------------------------------------------------------------------
def check_idempotency(run_pipeline, *, runs: int = 2) -> dict[str, Any]:
    """C1：同一输入 ``runs`` 次运行，ext_id 序列逐字节一致。

    ``run_pipeline`` 是无参可调用（每次调用 = 一次完整「聚合→播种」），由调用方
    绑定输入与配置——本函数只负责重复执行与逐字节比对，不解释输入内容。
    """
    if runs < 2:
        raise ValueError("幂等判据至少需要 2 次运行")
    sequences: list[list[str]] = []
    aggregate_digests: list[str] = []
    for _ in range(runs):
        agg, plan = run_pipeline()
        sequences.append([str(n["ext_id"]) for n in plan.get("nodes", [])])
        aggregate_digests.append(digest(agg.get("counts", {})))
    identical = all(s == sequences[0] for s in sequences[1:])
    return {
        "schema": SCHEMA + "/idempotency",
        "runs": runs,
        "ext_id_sequences": sequences,
        "identical_ext_ids": identical,
        "identical_aggregate_counts": all(d == aggregate_digests[0]
                                          for d in aggregate_digests[1:]),
        "ext_id_count": len(sequences[0]),
        "verdict": "PASS" if identical else "FAIL",
    }


# ---------------------------------------------------------------------------
# C2 负控
# ---------------------------------------------------------------------------
def _clone(plan: Mapping[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(dict(plan))


def inject_cycle(plan: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """负控 1：在首尾节点之间加一条反向依赖制造环（1 → N → 1）。"""
    p = _clone(plan)
    nodes = p["nodes"]
    if len(nodes) < 2:
        raise ValueError("负控 cycle 需要 ≥2 个节点")
    first, last = nodes[0], nodes[-1]
    if first["index"] not in last["dependencies"]:
        last["dependencies"].append(first["index"])
    if last["index"] not in first["dependencies"]:
        first["dependencies"].append(last["index"])
    return p, {"injection": {"first": first["index"], "last": last["index"],
                             "edges": [[last["index"], first["index"]],
                                       [first["index"], last["index"]]]}}


def inject_dep_outside_plan(plan: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """负控 2：给中间节点加一条指向计划外序号 99 的依赖（越界依赖）。"""
    p = _clone(plan)
    nodes = p["nodes"]
    if not nodes:
        raise ValueError("负控 dep_outside_plan 需要 ≥1 个节点")
    target = nodes[len(nodes) // 2]
    target["dependencies"].append(99)
    return p, {"injection": {"node": target["index"], "dep": 99}}


def inject_hallucinated_ext_id(plan: Mapping[str, Any],
                               global_ext_ids: Sequence[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """负控 3：把某节点 ext_id 改成全库既有 ext_id（幻觉 ext_id，制造全局碰撞）。

    若全库宇宙为空则退化为计划内重复（同样必须被门抓住）。
    """
    p = _clone(plan)
    nodes = p["nodes"]
    if not nodes:
        raise ValueError("负控 hallucinated_ext_id 需要 ≥1 个节点")
    universe = [e for e in global_ext_ids if e and e not in {n["ext_id"] for n in nodes}]
    if universe:
        nodes[0]["ext_id"] = str(universe[0])
        kind = "global_collision"
    else:
        nodes[0]["ext_id"] = nodes[-1]["ext_id"]
        kind = "intra_duplicate"
    return p, {"injection": {"node": nodes[0]["index"], "ext_id": nodes[0]["ext_id"],
                             "kind": kind}}


def check_negative_controls(plan: Mapping[str, Any], cfg: SeedingConfig,
                            *, global_ext_ids: Sequence[str] = ()) -> dict[str, Any]:
    """C2：三类负控注入后，门必须 3/3 抓住（独立复核，不信任播种器自我声明）。

    判据（布尔）：
    * ``cycle``               → ``dag_acyclic`` 失败且成环节点非空；
    * ``dep_outside_plan``    → ``deps_within_plan`` 失败且越界记录含 (node, 99)；
    * ``hallucinated_ext_id`` → ``ext_id_unique_global`` 或 ``ext_id_unique_intra`` 失败。
    """
    results: dict[str, Any] = {}

    p1, inj1 = inject_cycle(plan)
    g1 = check_plan(p1, cfg, global_ext_ids=global_ext_ids)
    cyc = [c for c in g1["checks"] if c["name"] == "dag_acyclic"][0]
    results["cycle"] = {
        "injection": inj1["injection"],
        "caught": ("dag_acyclic" in g1["failed"]) and bool(cyc.get("cycle")),
        "gate_failed": g1["failed"],
        "cycle_nodes": cyc.get("cycle"),
    }

    p2, inj2 = inject_dep_outside_plan(plan)
    g2 = check_plan(p2, cfg, global_ext_ids=global_ext_ids)
    dep = [c for c in g2["checks"] if c["name"] == "deps_within_plan"][0]
    outside = dep.get("outside") or []
    results["dep_outside_plan"] = {
        "injection": inj2["injection"],
        "caught": ("deps_within_plan" in g2["failed"])
                  and any(o.get("dep") == 99 for o in outside),
        "gate_failed": g2["failed"],
        "outside": outside,
    }

    p3, inj3 = inject_hallucinated_ext_id(plan, global_ext_ids)
    g3 = check_plan(p3, cfg, global_ext_ids=global_ext_ids)
    results["hallucinated_ext_id"] = {
        "injection": inj3["injection"],
        "caught": ("ext_id_unique_global" in g3["failed"]
                   or "ext_id_unique_intra" in g3["failed"]),
        "gate_failed": g3["failed"],
    }

    caught = sum(1 for r in results.values() if r["caught"])
    return {
        "schema": SCHEMA + "/negative_controls",
        "controls": results,
        "caught": caught,
        "total": len(NEGATIVE_CONTROL_NAMES),
        "verdict": "PASS" if caught == len(NEGATIVE_CONTROL_NAMES) else "FAIL",
    }


# ---------------------------------------------------------------------------
# C3 回归基线
# ---------------------------------------------------------------------------
def check_regression_baseline(plan: Mapping[str, Any], cfg: SeedingConfig,
                              *, global_ext_ids: Sequence[str] = (),
                              exclude_ext_ids: Sequence[str] = ()) -> dict[str, Any]:
    """C3：本波 plan 重放——8 项硬校验全绿 + 拓扑序与里程碑序一致。

    ``exclude_ext_ids`` 用于「原地重播种」场景：排除本计划自身既有 ext_id，
    避免把基线 plan 自己当成全局碰撞。
    """
    gate = check_plan(plan, cfg, global_ext_ids=global_ext_ids,
                      exclude_ext_ids=exclude_ext_ids)
    topo = topological_order_matches_milestones(plan)
    checks = {c["name"]: c for c in gate["checks"]}
    hard = {name: bool(checks.get(name, {}).get("ok")) for name in HARD_CHECK_NAMES}
    all_green = all(hard.values()) and gate["all_passed"]
    return {
        "schema": SCHEMA + "/regression_baseline",
        "plan_id": str(plan.get("plan_id")),
        "node_count": len(plan.get("nodes", [])),
        "hard_checks": hard,
        "hard_checks_green": sum(1 for v in hard.values() if v),
        "hard_checks_total": len(HARD_CHECK_NAMES),
        "gate_failed": gate["failed"],
        "topological_order": topo["topological_order"],
        "milestone_order": topo["milestone_order"],
        "topology_matches_milestones": topo["matches"],
        "topology_first_divergence": topo["first_divergence"],
        "verdict": "PASS" if (all_green and topo["matches"]) else "FAIL",
    }


# ---------------------------------------------------------------------------
# 一键全链（供 driver / CI 调用）
# ---------------------------------------------------------------------------
def run_invariants(*, plan: Mapping[str, Any], cfg: SeedingConfig,
                   run_pipeline,
                   global_ext_ids: Sequence[str] = ()) -> dict[str, Any]:
    """C1+C2+C3 一次跑齐，返回可落盘的 JSON 结构（数字零手抄的源头）。"""
    c1 = check_idempotency(run_pipeline)
    c2 = check_negative_controls(plan, cfg, global_ext_ids=global_ext_ids)
    c3 = check_regression_baseline(
        plan, cfg, global_ext_ids=global_ext_ids,
        exclude_ext_ids=[n["ext_id"] for n in plan.get("nodes", [])])
    all_pass = c1["verdict"] == "PASS" and c2["verdict"] == "PASS" \
        and c3["verdict"] == "PASS"
    return {
        "schema": SCHEMA,
        "c1_idempotency": c1,
        "c2_negative_controls": c2,
        "c3_regression_baseline": c3,
        "all_passed": all_pass,
        "verdict": "PASS" if all_pass else "FAIL",
    }


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
