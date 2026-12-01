"""Evidence DAG 构建器 —— 从能力台账 + 报告语料自动构建。

零领域语义：本模块不含任何域词条。能力 id、报告 id、域标签、裁决词表全部作为
**数据**从台账/报告语料/配置注入；代码只做结构运算（读取、匹配、建边）。

数据源
------
* 能力台账 ``artifacts/capability_ledger/capability_ledger.json``：
  21 条能力 + 每条能力的证据条目（report_id / stance / asserted_level / note）。
* 报告语料 ``tests/fixtures/capability_ledger/reports_corpus.json``：
  10 份报告（title / markdown / mission_id）。
* 依赖边 ``config/capability_semantics.json``：能力间 ``depends_on`` 声明边。
* 裁决映射 ``docs/evidence_dag/config.json``：stance -> 极性（PASS/FAIL）。

边构建规则
----------
* ``asserts``：台账证据条目里 (report_id, capability_id) 一一对应。
* ``has``：能力 -> 其证据条目。
* ``sources``：证据条目 -> 其来源报告。
* ``conflicts``：同一能力下极性相反（PASS vs FAIL）的证据条目对。
* ``depends``：语义配置里 ``depends_on`` 声明边。
* ``covers``：报告标题+正文出现某能力所属域标签 -> 报告连到该域全部能力
  （粗粒度相关，用于导航/可视化；不参与矛盾判定）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .model import (
    EDGE_ASSERTS, EDGE_CONFLICTS, EDGE_COVERS, EDGE_DEPENDS,
    EDGE_HAS, EDGE_SOURCES,
    KIND_CAPABILITY, KIND_EVIDENCE, KIND_REPORT,
    Edge, EvidenceDAG, Node,
)

__all__ = [
    "load_json", "load_ledger", "load_reports", "load_depends_edges",
    "load_verdict_config", "build_dag", "DEFAULT_CONFIG",
]

DEFAULT_CONFIG = {
    "verdict_mapping": {
        "contradicts": "FAIL",
        "supports_real": "PASS",
        "conditional": "PASS_CONDITIONAL",
    },
    "polarity": {"PASS": 1.0, "PASS_CONDITIONAL": 0.5, "FAIL": -1.0},
    "conflict_threshold": 0.0,  # 极性差绝对值 > 阈值即冲突
}


def load_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"missing source: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_ledger(ledger_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """返回 (capabilities, evidence_items)。"""
    data = load_json(ledger_path)
    if isinstance(data, dict):
        caps = data.get("capabilities") or []
    elif isinstance(data, list):
        caps = data
    else:
        raise ValueError(f"ledger 结构不支持: {type(data)!r}")
    caps = [c for c in caps if isinstance(c, Mapping)]
    evidence: List[Dict[str, Any]] = []
    for c in caps:
        cid = str(c.get("id") or c.get("capability_id") or "")
        if not cid:
            continue
        for idx, ev in enumerate(c.get("evidence") or []):
            if not isinstance(ev, Mapping):
                continue
            evidence.append({
                "evidence_id": f"ev-{cid}-{idx}",
                "capability_id": cid,
                "report_id": str(ev.get("report_id") or ""),
                "stance": str(ev.get("stance") or ""),
                "asserted_level": str(ev.get("asserted_level") or ""),
                "note": str(ev.get("note") or ""),
                "quote_match": str(ev.get("quote_match") or ""),
            })
    return caps, evidence


def load_reports(corpus_path: Path) -> List[Dict[str, Any]]:
    """返回报告列表（含 doc 引用）。"""
    data = load_json(corpus_path)
    reports: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        for rid, rep in (data.get("reports") or {}).items():
            if not isinstance(rep, Mapping):
                continue
            reports.append({
                "report_id": str(rid),
                "kind": "report",
                "title": str(rep.get("title") or ""),
                "markdown": str(rep.get("markdown") or ""),
                "mission_id": rep.get("mission_id"),
            })
    elif isinstance(data, list):
        for rep in data:
            if not isinstance(rep, Mapping):
                continue
            reports.append({
                "report_id": str(rep.get("report_id") or ""),
                "kind": "report",
                "title": str(rep.get("title") or ""),
                "markdown": str(rep.get("markdown") or ""),
                "mission_id": rep.get("mission_id"),
            })
    return reports


def load_depends_edges(semantics_path: Path) -> List[Tuple[str, str]]:
    """从语义配置读 ``depends_on`` 声明边（src=被依赖，dst=依赖者）。"""
    data = load_json(semantics_path)
    edges: List[Tuple[str, str]] = []
    for entry in (data.get("capabilities") or []):
        if not isinstance(entry, Mapping):
            continue
        dst = str(entry.get("id") or "")
        if not dst:
            continue
        for dep in entry.get("depends_on") or []:
            src = str(dep)
            if src and src != dst:
                edges.append((src, dst))
    return edges


def load_verdict_config(config_path: Optional[Path]) -> Dict[str, Any]:
    if config_path is None or not config_path.exists():
        return dict(DEFAULT_CONFIG)
    data = load_json(config_path)
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(data.get("verdict_config") or {})
    return cfg


def _polarity(stance: str, cfg: Dict[str, Any]) -> Optional[float]:
    """stance -> 极性（PASS=+1 / FAIL=-1 / 条件=+0.5）；未知返回 None。"""
    verdict = (cfg.get("verdict_mapping") or {}).get(stance)
    if verdict is None:
        return None
    return (cfg.get("polarity") or {}).get(verdict)


def _domain_to_caps(caps: Sequence[Mapping[str, Any]]) -> Dict[str, List[str]]:
    """从台账构建 域标签 -> [能力 id] 映射（域标签是数据，非代码）。"""
    mapping: Dict[str, List[str]] = {}
    for c in caps:
        domain = str(c.get("domain") or "")
        cid = str(c.get("id") or "")
        if domain and cid:
            mapping.setdefault(domain, []).append(cid)
    for k in mapping:
        mapping[k] = sorted(set(mapping[k]))
    return mapping


def _mention_domains(text: str, domains: Iterable[str]) -> List[str]:
    """报告文本里出现哪些域标签（子串匹配；域标签是数据）。"""
    return [d for d in domains if d and d in text]


def build_dag(
    ledger_path: Path,
    corpus_path: Path,
    semantics_path: Optional[Path] = None,
    config_path: Optional[Path] = None,
    *,
    extra_reports: Sequence[Mapping[str, Any]] = (),
) -> EvidenceDAG:
    """构建证据 DAG。

    ``extra_reports``：额外报告（如 doc 引用），格式同 load_reports 输出。
    """
    caps, evidence = load_ledger(ledger_path)
    reports = load_reports(corpus_path)
    reports = list(reports) + [dict(r) for r in extra_reports]
    cfg = load_verdict_config(config_path)
    domain_to_caps = _domain_to_caps(caps)
    all_domains = sorted(domain_to_caps)

    # ── 节点 ──────────────────────────────────────────────────
    nodes: Dict[str, Node] = {}
    for c in caps:
        cid = str(c.get("id") or "")
        if cid:
            nodes[cid] = Node(node_id=cid, kind=KIND_CAPABILITY,
                              label=str(c.get("label") or ""),
                              meta={"domain": str(c.get("domain") or ""),
                                    "claimed_level": str(c.get("claimed_level") or "")})
    for r in reports:
        rid = str(r.get("report_id") or "")
        if rid:
            nodes[rid] = Node(node_id=rid, kind=KIND_REPORT,
                              label=str(r.get("title") or "")[:80],
                              meta={"kind": str(r.get("kind") or "report"),
                                    "mission_id": r.get("mission_id")})
    for ev in evidence:
        eid = str(ev.get("evidence_id") or "")
        if eid:
            nodes[eid] = Node(node_id=eid, kind=KIND_EVIDENCE,
                              label=f"{ev.get('capability_id')}@{ev.get('report_id')}",
                              meta={"stance": ev.get("stance"),
                                    "asserted_level": ev.get("asserted_level")})

    # ── 边 ────────────────────────────────────────────────────
    edges: List[Edge] = []
    seen: set = set()

    def add(src: str, dst: str, kind: str, weight: float = 1.0, meta: Optional[Dict] = None):
        key = f"{src}->{dst}::{kind}"
        if key in seen or src not in nodes or dst not in nodes:
            return
        seen.add(key)
        edges.append(Edge(src=src, dst=dst, kind=kind, weight=weight, meta=meta or {}))

    # asserts / has / sources：来自台账证据
    for ev in evidence:
        rid, cid, eid = ev["report_id"], ev["capability_id"], ev["evidence_id"]
        if not rid:
            continue
        add(rid, cid, EDGE_ASSERTS, weight=1.0,
            meta={"stance": ev["stance"], "asserted_level": ev["asserted_level"]})
        add(cid, eid, EDGE_HAS, weight=1.0)
        add(rid, eid, EDGE_SOURCES, weight=1.0)

    # conflicts：同一能力下极性相反的证据对
    by_cap: Dict[str, List[Dict[str, Any]]] = {}
    for ev in evidence:
        by_cap.setdefault(ev["capability_id"], []).append(ev)
    for cid, evs in by_cap.items():
        for i in range(len(evs)):
            for j in range(i + 1, len(evs)):
                pi = _polarity(evs[i]["stance"], cfg)
                pj = _polarity(evs[j]["stance"], cfg)
                if pi is None or pj is None:
                    continue
                if abs(pi - pj) > float(cfg.get("conflict_threshold", 0.0)):
                    add(evs[i]["evidence_id"], evs[j]["evidence_id"], EDGE_CONFLICTS,
                        weight=abs(pi - pj),
                        meta={"capability_id": cid,
                              "left_stance": evs[i]["stance"], "right_stance": evs[j]["stance"]})

    # depends：语义配置声明边
    if semantics_path is not None:
        for src, dst in load_depends_edges(semantics_path):
            add(src, dst, EDGE_DEPENDS, weight=1.0)

    # covers：报告文本出现域标签 -> 连到该域全部能力（粗粒度）
    for r in reports:
        rid = str(r.get("report_id") or "")
        if not rid:
            continue
        text = f"{r.get('title') or ''} {r.get('markdown') or ''}"
        for domain in _mention_domains(text, all_domains):
            for cid in domain_to_caps[domain]:
                add(rid, cid, EDGE_COVERS, weight=0.5,
                    meta={"domain": domain})

    meta = {
        "sources": {
            "ledger": str(ledger_path),
            "corpus": str(corpus_path),
            "semantics": str(semantics_path) if semantics_path else None,
            "config": str(config_path) if config_path else None,
        },
        "verdict_mapping": cfg.get("verdict_mapping"),
        "node_counts": {k: len([n for n in nodes.values() if n.kind == k])
                        for k in (KIND_CAPABILITY, KIND_REPORT, KIND_EVIDENCE)},
    }
    return EvidenceDAG(nodes=nodes, edges=edges, meta=meta)
