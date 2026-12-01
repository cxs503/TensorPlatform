"""Evidence DAG 渲染器 —— 输出可视化 PNG。

布局：三层（报告 / 能力 / 证据），边按种类着色。
零领域语义：只按节点种类与边种类渲染，不出现任何域词条。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from .model import (
    EDGE_ASSERTS, EDGE_CONFLICTS, EDGE_COVERS, EDGE_DEPENDS,
    EDGE_HAS, EDGE_SOURCES,
    KIND_CAPABILITY, KIND_EVIDENCE, KIND_REPORT,
    EvidenceDAG,
)

__all__ = ["render_png", "LAYOUT"]

LAYOUT = {
    "layers": {KIND_REPORT: 0, KIND_CAPABILITY: 1, KIND_EVIDENCE: 2},
    "edge_colors": {
        EDGE_ASSERTS: "#d62728",   # 红：具体裁决
        EDGE_COVERS: "#1f77b4",    # 蓝：粗粒度覆盖
        EDGE_HAS: "#2ca02c",       # 绿：能力持有证据
        EDGE_SOURCES: "#ff7f0e",   # 橙：报告是证据来源
        EDGE_CONFLICTS: "#9467bd", # 紫：矛盾对
        EDGE_DEPENDS: "#7f7f7f",   # 灰：能力依赖
    },
    "node_colors": {
        KIND_REPORT: "#ff9896",
        KIND_CAPABILITY: "#aec7e8",
        KIND_EVIDENCE: "#98df8a",
    },
}


def _layout_positions(dag: EvidenceDAG) -> Dict[str, tuple]:
    """按层分配坐标：每层节点横向均匀排布。"""
    layer_order = [KIND_REPORT, KIND_CAPABILITY, KIND_EVIDENCE]
    positions: Dict[str, tuple] = {}
    for layer_idx, kind in enumerate(layer_order):
        members = sorted([n.node_id for n in dag.nodes.values() if n.kind == kind])
        y = 1.0 - layer_idx * 1.0  # 报告 y=1, 能力 y=0, 证据 y=-1
        n = max(len(members), 1)
        for i, node_id in enumerate(members):
            x = (i + 0.5) / n * 2.0 - 1.0
            positions[node_id] = (x, y)
    return positions


def render_png(dag: EvidenceDAG, out_path: str, *, title: str = "Evidence DAG") -> str:
    """渲染 DAG 为 PNG，返回输出路径。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch

    positions = _layout_positions(dag)
    fig, ax = plt.subplots(figsize=(16, 10), dpi=110)
    ax.set_title(title, fontsize=14)
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.35, 1.35)
    ax.axis("off")

    # 边（先画，避免盖住节点）
    for e in dag.edges:
        if e.src not in positions or e.dst not in positions:
            continue
        (x1, y1), (x2, y2) = positions[e.src], positions[e.dst]
        color = LAYOUT["edge_colors"].get(e.kind, "#999999")
        alpha = 0.35 if e.kind in (EDGE_COVERS, EDGE_DEPENDS) else 0.7
        lw = 0.6 if e.kind in (EDGE_COVERS, EDGE_DEPENDS) else 1.2
        arrow = FancyArrowPatch(
            (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=8,
            color=color, alpha=alpha, lw=lw, shrinkA=6, shrinkB=6,
        )
        ax.add_patch(arrow)

    # 节点
    for n in dag.nodes.values():
        if n.node_id not in positions:
            continue
        x, y = positions[n.node_id]
        color = LAYOUT["node_colors"].get(n.kind, "#cccccc")
        ax.scatter([x], [y], s=90 if n.kind == KIND_CAPABILITY else 60,
                   c=color, edgecolors="#333333", zorder=5)
        label = n.node_id if len(n.node_id) <= 28 else n.node_id[:26] + "…"
        ax.text(x, y - 0.06, label, fontsize=6, ha="center", va="top", zorder=6)

    # 图例
    handles = []
    for kind, color in LAYOUT["node_colors"].items():
        handles.append(plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=color,
                                  markersize=8, label=f"node:{kind}"))
    for ekind, color in LAYOUT["edge_colors"].items():
        handles.append(plt.Line2D([0], [0], color=color, lw=1.5, label=f"edge:{ekind}"))
    ax.legend(handles=handles, loc="upper left", fontsize=7, frameon=True)

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path
