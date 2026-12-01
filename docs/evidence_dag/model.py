"""Evidence DAG 数据模型 —— 平台层机制，零领域语义。

节点 id / 边类型 / 裁决词表全部为不透明数据；本模块只做结构运算。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# 节点种类（不透明枚举）
KIND_CAPABILITY = "capability"
KIND_REPORT = "report"
KIND_EVIDENCE = "evidence"

# 边种类（不透明枚举）
EDGE_ASSERTS = "asserts"      # report -> capability：报告对能力作出具体裁决
EDGE_HAS = "has"              # capability -> evidence：能力持有证据
EDGE_SOURCES = "sources"      # report -> evidence：报告是证据来源
EDGE_CONFLICTS = "conflicts"  # evidence -> evidence：同能力下相反裁决证据对
EDGE_DEPENDS = "depends"      # capability -> capability：能力间依赖
EDGE_COVERS = "covers"        # report -> capability：报告覆盖某能力所属域（粗粒度相关）

__all__ = [
    "KIND_CAPABILITY", "KIND_REPORT", "KIND_EVIDENCE",
    "EDGE_ASSERTS", "EDGE_HAS", "EDGE_SOURCES", "EDGE_CONFLICTS",
    "EDGE_DEPENDS", "EDGE_COVERS",
    "Node", "Edge", "EvidenceDAG", "edge_key",
]


def edge_key(src: str, dst: str, kind: str) -> str:
    return f"{src}->{dst}::{kind}"


@dataclass(frozen=True)
class Node:
    """DAG 节点：id 不透明，kind 为节点种类枚举。"""
    node_id: str
    kind: str
    label: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "kind": self.kind, "label": self.label, "meta": dict(self.meta)}


@dataclass(frozen=True)
class Edge:
    """DAG 边：src/dst 为节点 id，kind 为边种类枚举，weight 为强度。"""
    src: str
    dst: str
    kind: str
    weight: float = 1.0
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return edge_key(self.src, self.dst, self.kind)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "src": self.src, "dst": self.dst, "kind": self.kind,
            "weight": round(self.weight, 6), "meta": dict(self.meta),
        }


@dataclass
class EvidenceDAG:
    """有向无环图：节点表 + 边表 + 元数据。"""
    nodes: Dict[str, Node]
    edges: List[Edge]
    meta: Dict[str, Any] = field(default_factory=dict)

    # ── 图结构 ────────────────────────────────────────────────
    def adjacency(self, kind: Optional[str] = None) -> Dict[str, List[str]]:
        """按边种类（可选）返回 src -> [dst] 邻接表（确定性排序）。"""
        adj: Dict[str, List[str]] = {n: [] for n in self.nodes}
        for e in self.edges:
            if kind is not None and e.kind != kind:
                continue
            adj.setdefault(e.src, [])
            adj.setdefault(e.dst, [])
            adj[e.src].append(e.dst)
        return {k: sorted(set(v)) for k, v in adj.items()}

    def reverse_adjacency(self, kind: Optional[str] = None) -> Dict[str, List[str]]:
        rev: Dict[str, List[str]] = {n: [] for n in self.nodes}
        for e in self.edges:
            if kind is not None and e.kind != kind:
                continue
            rev.setdefault(e.dst, []).append(e.src)
        return {k: sorted(set(v)) for k, v in rev.items()}

    def edges_of(self, kind: str) -> List[Edge]:
        return [e for e in self.edges if e.kind == kind]

    def nodes_of(self, kind: str) -> List[Node]:
        return [n for n in self.nodes.values() if n.kind == kind]

    def has_cycle(self) -> bool:
        """DAG 校验：拓扑排序判环（有环返回 True）。

        用「去重后的简单图」判环：同一 (src,dst) 的多条边（如 asserts+covers）
        不重复计数，避免把稠密多边误判为环。
        """
        simple = {(e.src, e.dst) for e in self.edges if e.src in self.nodes and e.dst in self.nodes}
        indeg = {n: 0 for n in self.nodes}
        for src, dst in simple:
            if dst in indeg:
                indeg[dst] += 1
        queue = [n for n, d in indeg.items() if d == 0]
        seen = 0
        while queue:
            n = queue.pop(0)
            seen += 1
            for m in self.adjacency().get(n, []):
                if (n, m) in simple and m in indeg:
                    indeg[m] -= 1
                    if indeg[m] == 0:
                        queue.append(m)
        return seen != len(self.nodes)

    # ── 报告 ──────────────────────────────────────────────────
    def summary(self) -> Dict[str, Any]:
        by_kind: Dict[str, int] = {}
        by_edge: Dict[str, int] = {}
        for n in self.nodes.values():
            by_kind[n.kind] = by_kind.get(n.kind, 0) + 1
        for e in self.edges:
            by_edge[e.kind] = by_edge.get(e.kind, 0) + 1
        return {
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "node_kinds": dict(sorted(by_kind.items())),
            "edge_kinds": dict(sorted(by_edge.items())),
            "acyclic": not self.has_cycle(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meta": dict(self.meta),
            "summary": self.summary(),
            "nodes": [n.to_dict() for n in sorted(self.nodes.values(), key=lambda n: n.node_id)],
            "edges": [e.to_dict() for e in sorted(self.edges, key=lambda e: e.key)],
        }
