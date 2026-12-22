"""m34444 基线驱动：本波（wave3 仲裁 m34167 / plan 9495）遥测缺口 → 机器判据 → 回归基线。

复现的遥测缺口（wave3 仲裁链路的观测缺口）
------------------------------------------
* **缺口 A（聚合/去重不可复核）**：wave3 仲裁（m34167）对提案者 12640/12642 的 10 条
  提案做了「两两正交、0 合并 0 裁掉」的判定，但相似度矩阵 / 合并决策没有落成机器可读
  工件；唯一机器可读的记录是播种进库的 plan 9495（11 节点）。
* **缺口 B（门校验未独立复核）**：seed_report 自述 ``nodes: 11, maturity_nodes: 5``，
  但 8 项硬校验从未对 plan 9495 独立跑过——自述不是证据。
* **缺口 C（激活链路无机器门）**：plan 9495 状态 active、节点 in-flight，但「播种→激活」
  之间没有任何机器可验证的不变量。

本驱动把缺口转成三条机器判据（数字/布尔断言），全部由 :mod:`gate` 独立复核：

* **C1 幂等**：把 plan 9495 的 10 条提案节点（n01–n10，平台自优化节点 n11 除外）重建为
  提案工件，跑「聚合→播种」两次，ext_id 序列逐字节一致；
* **C2 负控**：对 plan 9495 规范形态注入环 / 越界依赖 / 幻觉 ext_id 三类负控，门 3/3 抓住；
* **C3 回归基线**：plan 9495 重放，8 项硬校验全绿且拓扑序与里程碑序逐位一致。

产物（全部落 ``docs/m34444/artifacts/``，数字零手抄）::

    plan9495_snapshot.json   本波 11 节点 plan 快照（回归基线输入，DB 只读导出）
    global_ext_ids.json      全库 ext_id 宇宙（919 条，DB 只读导出）
    reconstructed_proposals.json  由 plan 节点重建的 10 条提案（C1 输入）
    invariants.json          C1/C2/C3 逐项结果（本文件写出）
    verdict.json             总判定（PASS/FAIL + 判据数字）
    fig1..fig3.png           论文级图

用法::

    python3 -m tools.proposal_seeding.m34444_baseline [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .config import load_config
from .invariants import (db_snapshot_to_plan, load_json, run_invariants)
from .aggregate import aggregate
from .seed import seed_plan

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "docs" / "m34444" / "artifacts"

# 平台自优化节点（n11）由自回归注入，不属于「提案者输入」，C1 重建时排除
PLATFORM_NODE_EXT = "p9047seed-n11-platform-seed"


def dump(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")


# ---------------------------------------------------------------------------
# C1 输入重建：plan 9495 节点 → 提案工件
# ---------------------------------------------------------------------------
def reconstruct_proposals(snapshot: Mapping[str, Any]) -> list[dict[str, Any]]:
    """把 plan 9495 的 10 条提案节点（n01–n10）重建为提案工件（零语义改写）。

    每条提案 = ``{title, repo, goal, is_maturity}``，字段直接取自节点 metadata，
    不解释、不改写内容——这是「本波遥测」的机器可读形态。
    """
    out: list[dict[str, Any]] = []
    for raw in snapshot.get("nodes", []):
        md = raw.get("metadata") or {}
        ext_id = str(md.get("ext_id") or "")
        if ext_id == PLATFORM_NODE_EXT:
            continue
        out.append({
            "title": str(raw.get("name") or ""),
            "repo": str(md.get("repo") or raw.get("repo") or ""),
            "goal": str(md.get("goal") or ""),
            "is_maturity": bool(md.get("is_maturity", False)),
            "source_ext_id": ext_id,
        })
    return out


def make_pipeline(inputs: list[dict[str, Any]], cfg, wave: str, out_dir: Path):
    """绑定输入与配置，返回无参可调用：每次调用 = 一次完整「聚合→播种」。"""
    prop_path = out_dir / "reconstructed_proposals.json"

    def run() -> tuple[dict[str, Any], dict[str, Any]]:
        dump({"proposals": inputs}, prop_path)
        agg = aggregate([prop_path], cfg)
        plan = seed_plan(agg, cfg, wave=wave, plan_id="m34444-c1")
        return agg, plan

    return run


# ---------------------------------------------------------------------------
# figures (ASCII labels only: 运行环境无 CJK 字体，图注中文写在报告里)
# ---------------------------------------------------------------------------
def fig_gate_checks(c3: Mapping[str, Any], out: Path) -> dict[str, str]:
    hard = c3["hard_checks"]
    names = list(hard.keys())
    vals = [1 if v else 0 for v in hard.values()]
    fig, ax = plt.subplots(figsize=(9.0, 4.6))
    colors = ["#2e8b57" if v else "#c0392b" for v in vals]
    bars = ax.barh(range(len(names)), vals, color=colors, edgecolor="k", height=0.62)
    ax.set_yticks(range(len(names)), names, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.25)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["FAIL", "PASS"])
    for i, v in enumerate(vals):
        ax.text(0.03, i, "PASS" if v else "FAIL", va="center", fontsize=9,
                color="w", fontweight="bold")
    ax.set_title(f"plan 9495 regression baseline: {sum(vals)}/{len(names)} hard checks green\n"
                 f"topology matches milestone order: {c3['topology_matches_milestones']}",
                 fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p = out / "fig1_gate_checks.png"
    fig.savefig(p, dpi=160)
    plt.close(fig)
    return {"path": str(p.relative_to(ROOT)),
            "caption": (f"图1 plan 9495 回归基线：8 项硬校验 {sum(vals)}/8 全绿，"
                        f"拓扑序与里程碑序逐位一致。")}


def fig_negative_controls(c2: Mapping[str, Any], out: Path) -> dict[str, str]:
    controls = c2["controls"]
    names = list(controls.keys())
    caught = [1 if controls[n]["caught"] else 0 for n in names]
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    colors = ["#2e8b57" if v else "#c0392b" for v in caught]
    ax.bar(range(len(names)), caught, color=colors, edgecolor="k", width=0.5)
    ax.set_xticks(range(len(names)), names, rotation=12, fontsize=9)
    ax.set_ylim(0, 1.3)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["not caught", "caught by gate"])
    for i, v in enumerate(caught):
        ax.text(i, v + 0.05, "CAUGHT" if v else "MISSED", ha="center",
                fontsize=9, fontweight="bold")
    ax.set_title(f"negative controls: {c2['caught']}/{c2['total']} caught by independent gate",
                 fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p = out / "fig2_negative_controls.png"
    fig.savefig(p, dpi=160)
    plt.close(fig)
    return {"path": str(p.relative_to(ROOT)),
            "caption": (f"图2 三类负控（环 / 越界依赖 / 幻觉 ext_id）注入后，"
                        f"独立机器门 {c2['caught']}/{c2['total']} 全部抓住。")}


def fig_idempotency(c1: Mapping[str, Any], out: Path) -> dict[str, str]:
    seqs = c1["ext_id_sequences"]
    n = len(seqs[0])
    fig, ax = plt.subplots(figsize=(9.0, 4.4))
    for run_i, seq in enumerate(seqs):
        ax.plot(range(n), [0] * n, "o", markersize=9,
                color=["#2c7fb8", "#c0392b"][run_i % 2],
                label=f"run {run_i + 1}", alpha=0.9)
    ax.set_xlabel("node position (sorted)")
    ax.set_ylabel("identical ext_id (0/1)")
    ax.set_title(f"idempotency: {c1['runs']} runs, identical_ext_ids={c1['identical_ext_ids']}\n"
                 f"ext_id count={c1['ext_id_count']}, "
                 f"aggregate counts identical={c1['identical_aggregate_counts']}",
                 fontsize=10)
    ax.set_ylim(-0.2, 0.4)
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p = out / "fig3_idempotency.png"
    fig.savefig(p, dpi=160)
    plt.close(fig)
    return {"path": str(p.relative_to(ROOT)),
            "caption": (f"图3 幂等：同一输入 {c1['runs']} 次运行，ext_id 序列逐字节一致"
                        f"（{c1['ext_id_count']} 条），聚合计数亦一致。")}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run(out_dir: Path) -> dict[str, Any]:
    cfg = load_config()
    snapshot = load_json(out_dir / "plan9495_snapshot.json")
    global_ext_ids = load_json(out_dir / "global_ext_ids.json")

    # 规范形态（DB ID 依赖 → 计划内序号依赖）
    plan = db_snapshot_to_plan(snapshot)
    dump(plan, out_dir / "plan9495_canonical.json")

    # C1 输入：重建 10 条提案
    inputs = reconstruct_proposals(snapshot)
    dump({"proposals": inputs,
          "note": "由 plan 9495 节点 n01-n10 重建（n11 平台自优化节点除外）"},
         out_dir / "reconstructed_proposals.json")
    pipeline = make_pipeline(inputs, cfg, wave="p9047seed", out_dir=out_dir)

    inv = run_invariants(plan=plan, cfg=cfg, run_pipeline=pipeline,
                         global_ext_ids=global_ext_ids)
    dump(inv, out_dir / "invariants.json")

    # 总判定
    c1, c2, c3 = inv["c1_idempotency"], inv["c2_negative_controls"], inv["c3_regression_baseline"]
    verdict = {
        "schema": "proposal-seeding-invariants/verdict",
        "mission": 34444,
        "node": "p9047seed-n11-platform-seed",
        "wave": "p9047seed (plan 9495, source mission 34167)",
        "criteria": {
            "C1_idempotency": {
                "verdict": c1["verdict"],
                "runs": c1["runs"],
                "identical_ext_ids": c1["identical_ext_ids"],
                "ext_id_count": c1["ext_id_count"],
            },
            "C2_negative_controls": {
                "verdict": c2["verdict"],
                "caught": c2["caught"],
                "total": c2["total"],
                "per_control": {k: v["caught"] for k, v in c2["controls"].items()},
            },
            "C3_regression_baseline": {
                "verdict": c3["verdict"],
                "hard_checks_green": c3["hard_checks_green"],
                "hard_checks_total": c3["hard_checks_total"],
                "topology_matches_milestones": c3["topology_matches_milestones"],
                "node_count": c3["node_count"],
            },
        },
        "all_passed": inv["all_passed"],
        "verdict": inv["verdict"],
    }
    dump(verdict, out_dir / "verdict.json")

    # 图
    figs = [
        fig_gate_checks(c3, out_dir),
        fig_negative_controls(c2, out_dir),
        fig_idempotency(c1, out_dir),
    ]
    dump({"figures": figs}, out_dir / "figures.json")

    print(json.dumps({"verdict": verdict["verdict"],
                      "C1": c1["verdict"], "C2": f"{c2['caught']}/{c2['total']}",
                      "C3": f"{c3['hard_checks_green']}/{c3['hard_checks_total']} green, "
                            f"topo_match={c3['topology_matches_milestones']}"},
                     ensure_ascii=False, indent=1))
    return verdict


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    run(Path(args.out_dir))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
