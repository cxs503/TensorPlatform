"""Evidence DAG 查询接口 —— 4 个只读 GET 语义查询。

* ``query_by_capability``：按能力查（能力节点 + 证据 + 相关报告 + 依赖）。
* ``query_by_report``：按报告查（报告节点 + 证据 + 被裁决/被覆盖能力）。
* ``detect_contradictions``：矛盾检测（同能力下 PASS/FAIL 相反证据对）。
* ``visualization_data``：可视化数据（节点/边/布局，供渲染器与前端消费）。

零领域语义：查询参数是不透明 id；返回结构只含图数据。
"""
from __future__ import annotations

from typing import Any, Dict, List

from .model import (
    EDGE_ASSERTS, EDGE_CONFLICTS, EDGE_COVERS, EDGE_DEPENDS,
    EDGE_HAS, EDGE_SOURCES,
    KIND_CAPABILITY, KIND_EVIDENCE, KIND_REPORT,
    EvidenceDAG,
)

__all__ = [
    "query_by_capability", "query_by_report",
    "detect_contradictions", "visualization_data",
]


def _node_dict(dag: EvidenceDAG, node_id: str) -> Dict[str, Any]:
    n = dag.nodes.get(node_id)
    if n is None:
        return {}
    return n.to_dict()


def query_by_capability(dag: EvidenceDAG, capability_id: str) -> Dict[str, Any]:
    """按能力查询：返回能力节点、其证据、裁决它的报告、覆盖它的报告、依赖。"""
    if capability_id not in dag.nodes:
        return {"found": False, "capability_id": capability_id}
    node = dag.nodes[capability_id]
    # 能力 -> 证据（has）
    evidence = [e.dst for e in dag.edges_of(EDGE_HAS) if e.src == capability_id]
    # 报告 -> 能力（asserts：具体裁决）
    asserting_reports = [e.src for e in dag.edges_of(EDGE_ASSERTS) if e.dst == capability_id]
    # 报告 -> 能力（covers：粗粒度覆盖）
    covering_reports = [e.src for e in dag.edges_of(EDGE_COVERS) if e.dst == capability_id]
    # 能力 -> 能力（depends：被依赖 / 依赖）
    depends_on = [e.dst for e in dag.edges_of(EDGE_DEPENDS) if e.src == capability_id]
    depended_by = [e.src for e in dag.edges_of(EDGE_DEPENDS) if e.dst == capability_id]
    # 该能力下的冲突证据对
    conflicts = [
        {"left": e.src, "right": e.dst, "meta": e.meta}
        for e in dag.edges_of(EDGE_CONFLICTS)
        if e.meta.get("capability_id") == capability_id
    ]
    return {
        "found": True,
        "capability": _node_dict(dag, capability_id),
        "evidence": [{"id": eid, "node": _node_dict(dag, eid)} for eid in sorted(evidence)],
        "asserting_reports": sorted(asserting_reports),
        "covering_reports": sorted(covering_reports),
        "depends_on": sorted(depends_on),
        "depended_by": sorted(depended_by),
        "conflicts": conflicts,
        "evidence_count": len(evidence),
        "report_count": len(set(asserting_reports) | set(covering_reports)),
    }


def query_by_report(dag: EvidenceDAG, report_id: str) -> Dict[str, Any]:
    """按报告查询：返回报告节点、其产出的证据、被裁决/被覆盖的能力。"""
    if report_id not in dag.nodes:
        return {"found": False, "report_id": report_id}
    node = dag.nodes[report_id]
    # 报告 -> 证据（sources）
    sourced_evidence = [e.dst for e in dag.edges_of(EDGE_SOURCES) if e.src == report_id]
    # 报告 -> 能力（asserts）
    asserted_caps = [e.dst for e in dag.edges_of(EDGE_ASSERTS) if e.src == report_id]
    # 报告 -> 能力（covers）
    covered_caps = [e.dst for e in dag.edges_of(EDGE_COVERS) if e.src == report_id]
    return {
        "found": True,
        "report": _node_dict(dag, report_id),
        "sourced_evidence": [{"id": eid, "node": _node_dict(dag, eid)} for eid in sorted(sourced_evidence)],
        "asserted_capabilities": sorted(asserted_caps),
        "covered_capabilities": sorted(covered_caps),
        "evidence_count": len(sourced_evidence),
        "capability_count": len(set(asserted_caps) | set(covered_caps)),
    }


def detect_contradictions(dag: EvidenceDAG) -> Dict[str, Any]:
    """矛盾检测：同一能力下极性相反（PASS vs FAIL）的证据对，命中=1/1 语义。

    返回 ``hits``（矛盾对列表）与 ``hit_count``；空则 0。
    """
    conflicts = dag.edges_of(EDGE_CONFLICTS)
    hits: List[Dict[str, Any]] = []
    for e in sorted(conflicts, key=lambda e: e.key):
        hits.append({
            "capability_id": e.meta.get("capability_id"),
            "left_evidence": e.src,
            "right_evidence": e.dst,
            "left_stance": e.meta.get("left_stance"),
            "right_stance": e.meta.get("right_stance"),
            "severity": round(e.weight, 4),
        })
    return {
        "hit_count": len(hits),
        "hits": hits,
        "detector": "evidence_dag.conflicts",
    }


def visualization_data(dag: EvidenceDAG) -> Dict[str, Any]:
    """可视化数据：节点（含种类/标签）+ 边（含种类）+ 图摘要。

    供渲染器（render.py）与前端消费；不含任何域词条。
    """
    nodes = []
    for n in sorted(dag.nodes.values(), key=lambda n: n.node_id):
        nodes.append({
            "id": n.node_id,
            "kind": n.kind,
            "label": n.label,
            "group": n.kind,  # 渲染分组：按节点种类
        })
    edges = []
    for e in sorted(dag.edges, key=lambda e: e.key):
        edges.append({
            "source": e.src,
            "target": e.dst,
            "kind": e.kind,
            "weight": e.weight,
        })
    return {
        "nodes": nodes,
        "edges": edges,
        "summary": dag.summary(),
    }
