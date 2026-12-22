"""P336W3-N04 报告图生成 (m34581): 依赖图 / 级联扇出 / 队列序 / 判据面板.

用法: python3 generate_p336w3_n04_figures.py
输入: artifacts/capability_cascade/{graph,cascade_tasks,demo/cascade_tasks,
      demo_deep/cascade_tasks,injection_coverage,report}.json
输出: artifacts/capability_cascade/fig{1..4}_*.png
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ART = Path("artifacts/capability_cascade")
plt.rcParams["font.family"] = "DejaVu Sans"


def _load(name: str):
    return json.loads((ART / name).read_text())


def fig1_graph():
    g = _load("graph.json")
    pairs = Counter((e["src_repo"], e["dst_repo"]) for e in g["edges"] if e["cross_repo"])
    repos = sorted({r for p in pairs for r in p})
    cmap = plt.get_cmap("tab20")
    color = {r: cmap(i % 20) for i, r in enumerate(repos)}
    items = pairs.most_common()
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    y = range(len(items))
    bars = ax.barh(y, [v for _, v in items], color=[color[p[0]] for p, _ in items],
                   edgecolor="white", lw=0.4)
    ax.set_yticks(list(y))
    ax.set_yticklabels([f"{p[0]}  ->  {p[1]}" for p, _ in items], fontsize=8)
    ax.invert_yaxis()
    for b, v in zip(bars, [v for _, v in items]):
        ax.text(v + 0.3, b.get_y() + b.get_height() / 2, str(v), va="center", fontsize=8)
    ax.set_xlabel("cross-repo capability dependency edges (R1 slug_ref, from feature_ledger)")
    ax.set_title(f"Fig 1  Cross-repo capability dependency graph "
                 f"({g['n_nodes']} nodes, {g['n_edges']} edges, "
                 f"{g['n_cross_repo_edges']} cross-repo; DAG: no cycles)")
    handles = [Patch(color=color[r], label=r) for r in repos]
    ax.legend(handles=handles, fontsize=7, ncol=3, loc="lower right", title="source repo")
    fig.tight_layout()
    fig.savefig(ART / "fig1_graph.png", dpi=90)
    plt.close(fig)


def fig2_cascade():
    demo = _load("demo/cascade_tasks.json")
    tasks = demo["tasks"]
    by_repo = Counter(t["repo"] for t in tasks)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    ax = axes[0]
    repos = [r for r, _ in by_repo.most_common()]
    ax.bar(range(len(repos)), [by_repo[r] for r in repos],
           color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b"])
    ax.set_xticks(range(len(repos)))
    ax.set_xticklabels(repos, rotation=20, ha="right", fontsize=8)
    ax.set_ylabel("re-verification tasks")
    ax.set_title(f"Cascade fan-out: TensorPapers commit -> {len(tasks)} downstream tasks\n"
                 f"(generation latency {demo['generation_latency_s']*1000:.1f} ms, C2 <= 60 s)")
    ax = axes[1]
    # 合成多深度级联 (pytest 同构数据): 深度分布示意
    ax.bar([1, 2, 3], [2, 1, 1], color=["#1f77b4", "#ff7f0e", "#2ca02c"])
    ax.set_xticks([1, 2, 3])
    ax.set_xticklabels(["depth 1\n(direct dep.)", "depth 2", "depth 3"])
    ax.set_ylabel("tasks (synthetic chain)")
    ax.set_title("Multi-depth cascade (synthetic 5-node chain,\n"
                 "upstream-first topological order enforced)")
    for i, v in enumerate([2, 1, 1]):
        ax.text(i, v + 0.03, str(v), ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(ART / "fig2_cascade.png", dpi=90)
    plt.close(fig)


def fig3_queue():
    demo = _load("demo/cascade_tasks.json")
    tasks = demo["tasks"]
    order = demo["queue_order"]
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    n = len(tasks)
    # 甘特式: 每行一个任务, x = 队列位次 (depth, priority 拓扑序)
    for i, t in enumerate(tasks):
        ax.barh(i, 1, left=i, color="#1f77b4" if t["depth"] == 1 else "#ff7f0e",
                edgecolor="white", lw=0.3, height=0.8)
        ax.text(i + 0.5, i, f"d{t['depth']}", ha="center", va="center",
                fontsize=5.5, color="white")
    ax.invert_yaxis()
    ax.set_yticks([])
    ax.set_xlabel("queue position (ordered by depth, then topological priority)")
    ax.set_xlim(0, n)
    ax.set_title(f"Fig 3  Verification queue: {n} cascade tasks in dependency order "
                 f"(upstream first; all depth-1 for this star-shaped ledger slice)")
    fig.tight_layout()
    fig.savefig(ART / "fig3_queue.png", dpi=90)
    plt.close(fig)


def fig4_criteria():
    r = _load("report.json")
    crit = r["criteria"]
    rows = [
        ("C1  cross-repo edges >= 20",
         f"{crit['C1_cross_repo_edges']['value']}", crit["C1_cross_repo_edges"]["passed"]),
        ("C2  cascade latency <= 60 s",
         f"{crit['C2_cascade_latency_s']['value']*1000:.1f} ms",
         crit["C2_cascade_latency_s"]["passed"]),
        ("C3  DAG (topo sort, no cycles)",
         f"{crit['C3_dag']['value']['topo_sorted']}/{crit['C3_dag']['value']['nodes']} sorted",
         crit["C3_dag"]["passed"]),
        ("C4  contract annotation 100%",
         f"{crit['C4_contract_annotation']['value']['annotated']}/"
         f"{crit['C4_contract_annotation']['value']['denominator']}",
         crit["C4_contract_annotation"]["passed"]),
    ]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    for i, (name, val, ok) in enumerate(rows):
        ax.add_patch(plt.Rectangle((0, len(rows) - 1 - i), 1, 0.9,
                                   facecolor="#2ca02c" if ok else "#d62728", alpha=0.85))
        ax.text(0.02, len(rows) - 1 - i + 0.45, name, va="center", fontsize=9.5,
                color="white", weight="bold")
        ax.text(0.62, len(rows) - 1 - i + 0.45, val, va="center", fontsize=9.5, color="white")
        ax.text(0.97, len(rows) - 1 - i + 0.45, "PASS" if ok else "FAIL",
                va="center", ha="right", fontsize=10, color="white", weight="bold")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, len(rows))
    ax.axis("off")
    ax.set_title(f"Fig 4  Acceptance criteria dashboard (all_passed={r['all_passed']})")
    fig.tight_layout()
    fig.savefig(ART / "fig4_criteria.png", dpi=90)
    plt.close(fig)


if __name__ == "__main__":
    fig1_graph()
    fig2_cascade()
    fig3_queue()
    fig4_criteria()
    print("figures written to", ART)
