"""播种管线不变量层回归测试（m34444 / p9047seed-n11，零领域语义夹具）。

覆盖三条机器判据 + 适配层 + 边界：
* C1 幂等：同输入两次运行 ext_id 序列逐字节一致；
* C2 负控：环 / 越界依赖 / 幻觉 ext_id 三类注入 3/3 被门抓住；
* C3 回归基线：8 项硬校验全绿 + 拓扑序与里程碑序逐位一致；
* 适配层：DB 快照（ID 依赖）→ 门规范形态（序号依赖）确定性 + 越界依赖不被静默丢弃。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.proposal_seeding.aggregate import aggregate
from tools.proposal_seeding.config import load_config
from tools.proposal_seeding.gate import check_plan
from tools.proposal_seeding.invariants import (
    HARD_CHECK_NAMES,
    check_idempotency,
    check_negative_controls,
    check_regression_baseline,
    db_snapshot_to_plan,
    inject_cycle,
    inject_dep_outside_plan,
    inject_hallucinated_ext_id,
    milestone_order,
    run_invariants,
    topological_order_matches_milestones,
)
from tools.proposal_seeding.seed import seed_plan

REPO_A = "TensorPlatform"
REPO_B = "TensorLBM"


def _distinct(i: int) -> str:
    import hashlib
    body = " ".join(hashlib.sha256(f"inv-{i}-{k}".encode()).hexdigest()[:10]
                    for k in range(24))
    return f"capability variant {i} widget subassembly " + body


def _prop(title: str, goal: str, *, repo: str = REPO_A, maturity: bool = False) -> dict:
    return {"title": title, "repo": repo, "goal": goal, "is_maturity": maturity}


def _write(tmp_path: Path, name: str, props: list[dict]) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps({"proposals": props}, ensure_ascii=False), encoding="utf-8")
    return p


def _pipeline(tmp_path: Path, cfg, wave: str = "pInvw1"):
    files = [_write(tmp_path, f"prop-{i + 1}.json",
                    [_prop(f"capability {i} widget", _distinct(i),
                           maturity=(i < 2))]) for i in range(6)]

    def run():
        agg = aggregate(files, cfg)
        plan = seed_plan(agg, cfg, wave=wave, plan_id="inv")
        return agg, plan

    return run


def _db_snapshot(n: int = 6, *, milestones: int = 3, maturity: int = 2,
                 repo: str = REPO_A) -> dict:
    """合成 DB 快照：节点依赖用**节点 ID**（1000 基），里程碑用 milestone_id。

    依赖构造与真实 plan 9495 同构：按「里程碑展开序」串联（每个节点依赖展开序里
    的前一个节点），因此合法 plan 的 Kahn 拓扑序 == 里程碑展开序（C3 判据的前提）。
    """
    blocks = [i % milestones for i in range(n)]
    # 里程碑展开序：M0 的节点、M1 的节点、M2 的节点（各里程碑内按 index 升序）
    expanded: list[int] = []
    for b in range(milestones):
        expanded.extend(i + 1 for i in range(n) if blocks[i] == b)
    pos = {idx: k for k, idx in enumerate(expanded)}
    nodes = []
    for i in range(n):
        idx = i + 1
        prev = expanded[pos[idx] - 1] if pos[idx] > 0 else None
        nodes.append({
            "id": 1000 + idx,
            "milestone_id": 5000 + blocks[i],
            "name": f"node {idx}" + (" 成熟化" if i < maturity else ""),
            "dependencies": ([1000 + prev] if prev else []),
            "metadata": {
                "ext_id": f"pInvw1-n{idx:02d}-node",
                "repo": repo,
                "is_maturity": i < maturity,
                "goal": f"goal of node {idx}",
                "acceptance_criteria": ["C1 x"],
            },
        })
    mids = sorted({5000 + b for b in blocks})
    milestones = [{"id": mid, "name": f"M{k + 1}"} for k, mid in enumerate(mids)]
    return {"plan": {"id": 999, "name": "pInvw1", "title": "synthetic",
                     "metadata": {"seed_report": {"nodes": n}}},
            "nodes": nodes, "milestones": milestones}


@pytest.fixture()
def cfg():
    return load_config()


# ---------------------------------------------------------------------------
# 适配层：DB 快照 → 门规范形态
# ---------------------------------------------------------------------------
def test_db_snapshot_to_plan_maps_ids_to_indices(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    assert len(plan["nodes"]) == 6
    # 里程碑展开序 [1,4,2,5,3,6]：节点 4 依赖节点 1（ID 1001）→ 序号 1
    assert plan["nodes"][3]["dependencies"] == [1]
    assert plan["nodes"][0]["dependencies"] == []
    # 里程碑 0 基
    assert {m["index"] for m in plan["milestones"]} == {0, 1, 2}
    # 里程碑 node_indices 与节点归属一致
    for m in plan["milestones"]:
        assert m["node_indices"] == [x["index"] for x in plan["nodes"]
                                     if x["milestone"] == m["index"]]


def test_db_snapshot_adapter_is_deterministic(cfg):
    snap = _db_snapshot(6)
    p1 = db_snapshot_to_plan(snap)
    p2 = db_snapshot_to_plan(snap)
    assert json.dumps(p1, sort_keys=True, ensure_ascii=False) == \
        json.dumps(p2, sort_keys=True, ensure_ascii=False)


def test_db_snapshot_out_of_plan_dep_is_preserved_not_dropped(cfg):
    snap = _db_snapshot(6)
    snap["nodes"][2]["dependencies"] = [9999]  # 计划外 ID
    plan = db_snapshot_to_plan(snap)
    # 越界依赖必须原样保留（9999 不在计划内 → 门必须抓住，而不是适配层静默丢弃）
    assert plan["nodes"][2]["dependencies"] == [9999]
    gate = check_plan(plan, cfg)
    assert "deps_within_plan" in gate["failed"]


# ---------------------------------------------------------------------------
# C1 幂等
# ---------------------------------------------------------------------------
def test_c1_idempotency_ext_id_sequence_byte_identical(cfg, tmp_path):
    run = _pipeline(tmp_path, cfg)
    res = check_idempotency(run, runs=2)
    assert res["identical_ext_ids"] is True
    assert res["verdict"] == "PASS"
    assert res["ext_id_count"] == 6
    # 逐字节：两次序列完全相同且无重复
    assert res["ext_id_sequences"][0] == res["ext_id_sequences"][1]
    assert len(set(res["ext_id_sequences"][0])) == 6


def test_c1_idempotency_three_runs_still_identical(cfg, tmp_path):
    run = _pipeline(tmp_path, cfg)
    res = check_idempotency(run, runs=3)
    assert res["identical_ext_ids"] is True
    assert res["identical_aggregate_counts"] is True


def test_c1_requires_at_least_two_runs(cfg, tmp_path):
    run = _pipeline(tmp_path, cfg)
    with pytest.raises(ValueError):
        check_idempotency(run, runs=1)


# ---------------------------------------------------------------------------
# C2 负控
# ---------------------------------------------------------------------------
def test_c2_all_three_negative_controls_caught(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    res = check_negative_controls(plan, cfg, global_ext_ids=["some-other-ext-id"])
    assert res["caught"] == 3
    assert res["total"] == 3
    assert res["verdict"] == "PASS"
    for name in ("cycle", "dep_outside_plan", "hallucinated_ext_id"):
        assert res["controls"][name]["caught"] is True, name


def test_c2_cycle_injection_creates_real_cycle(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    p, inj = inject_cycle(plan)
    gate = check_plan(p, cfg)
    assert "dag_acyclic" in gate["failed"]
    cyc = [c for c in gate["checks"] if c["name"] == "dag_acyclic"][0]
    assert cyc["cycle"]  # 成环节点非空


def test_c2_dep_outside_plan_injection_caught_with_exact_record(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    p, _ = inject_dep_outside_plan(plan)
    gate = check_plan(p, cfg)
    rec = [c for c in gate["checks"] if c["name"] == "deps_within_plan"][0]
    assert rec["outside"] and rec["outside"][0]["dep"] == 99


def test_c2_hallucinated_ext_id_global_collision_caught(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    taken = "some-other-ext-id"
    p, inj = inject_hallucinated_ext_id(plan, [taken])
    assert inj["injection"]["kind"] == "global_collision"
    gate = check_plan(p, cfg, global_ext_ids=[taken])
    assert "ext_id_unique_global" in gate["failed"]


def test_c2_hallucinated_ext_id_falls_back_to_intra_duplicate(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    p, inj = inject_hallucinated_ext_id(plan, [])  # 全库宇宙为空
    assert inj["injection"]["kind"] == "intra_duplicate"
    gate = check_plan(p, cfg)
    assert "ext_id_unique_intra" in gate["failed"]


def test_c2_negative_controls_do_not_mutate_original_plan(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    before = json.dumps(plan, sort_keys=True, ensure_ascii=False)
    check_negative_controls(plan, cfg, global_ext_ids=["x"])
    after = json.dumps(plan, sort_keys=True, ensure_ascii=False)
    assert before == after  # 注入必须发生在深拷贝上，原 plan 不被污染


# ---------------------------------------------------------------------------
# C3 回归基线
# ---------------------------------------------------------------------------
def test_c3_regression_baseline_all_green_and_topo_matches(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    res = check_regression_baseline(plan, cfg,
                                    exclude_ext_ids=[n["ext_id"] for n in plan["nodes"]])
    assert res["hard_checks_green"] == len(HARD_CHECK_NAMES) == 8
    assert res["topology_matches_milestones"] is True
    assert res["verdict"] == "PASS"
    assert res["gate_failed"] == []


def test_c3_topological_order_matches_milestone_order_explicitly(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    topo = topological_order_matches_milestones(plan)
    assert topo["matches"] is True
    assert topo["topological_order"] == topo["milestone_order"]
    assert topo["cycle_nodes"] == []


def test_c3_detects_topology_divergence_when_chain_broken(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    # 破坏串联：节点 2 改依赖节点 1（原依赖节点 4）→ 制造并行，Kahn 序与里程碑展开序分歧
    plan["nodes"][1]["dependencies"] = [1]
    topo = topological_order_matches_milestones(plan)
    assert topo["matches"] is False
    assert topo["first_divergence"] is not None
    # 里程碑展开序 [1,4,2,5,3,6]，Kahn 序 [1,2,4,5,3,6]，首个分歧位 = 1
    assert topo["first_divergence"] == 1


def test_c3_maturity_count_fail_is_reported(cfg):
    plan = db_snapshot_to_plan(_db_snapshot(6, maturity=1))
    res = check_regression_baseline(plan, cfg,
                                    exclude_ext_ids=[n["ext_id"] for n in plan["nodes"]])
    assert res["hard_checks_green"] < 8
    assert res["verdict"] == "FAIL"
    assert res["hard_checks"]["maturity_count"] is False


# ---------------------------------------------------------------------------
# 一键全链
# ---------------------------------------------------------------------------
def test_run_invariants_end_to_end_on_synthetic_wave(cfg, tmp_path):
    plan = db_snapshot_to_plan(_db_snapshot(6))
    run = _pipeline(tmp_path, cfg)
    inv = run_invariants(plan=plan, cfg=cfg, run_pipeline=run,
                         global_ext_ids=["external-ext-id"])
    assert inv["all_passed"] is True
    assert inv["verdict"] == "PASS"
    assert inv["c1_idempotency"]["verdict"] == "PASS"
    assert inv["c2_negative_controls"]["caught"] == 3
    assert inv["c3_regression_baseline"]["hard_checks_green"] == 8
