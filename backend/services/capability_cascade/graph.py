"""跨仓能力依赖图: 从 feature_ledger 数据驱动提取 + DAG 校验.

提取规则 (全部可审计, 零领域语义)
---------------------------------
R1 slug_ref: 账本行 A 的文本 (title/acceptance/evidence/source 拼接)
   以**词边界**引用了行 B 的 slug (大小写不敏感, len(slug)>=6),
   且 A、B 归一化后属于不同仓 => 有向边 A -> B。
   边语义: **A 依赖 B**; B 是 A 的上游。B 变更 => A 需要重验证。

仓库归一化: 账本 domain 字段历史上有大小写/别名混用 (lbm/LBM/
TensorLBM), 用 REPO_ALIASES 归一到 12 仓租户制的规范仓名; 未知
domain 原样保留 (不丢数据)。

DAG 校验: Kahn 拓扑排序; 若出现环 (账本互引), 用确定性规则破环:
按 (weight 升序, src, dst) 逐条丢弃最弱证据边直到无环, 被丢弃边
如实记入 graph.cycle_report (不粉饰)。
"""
from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Sequence, Tuple

#: 12 仓租户制规范仓名 (小写键 -> 规范名)。只含仓名, 零领域语义。
REPO_ALIASES: Dict[str, str] = {
    "tensorlbm": "TensorLBM",
    "lbm": "TensorLBM",
    "可微lbm/反演": "TensorLBM",
    "tensorfem": "TensorFEM",
    "fem": "TensorFEM",
    "tensorfvm": "TensorFVM",
    "tensordem": "TensorDEM",
    "dem": "TensorDEM",
    "tensorbem": "TensorBEM",
    "tensorsph": "TensorSPH",
    "tensordg": "TensorDG",
    "tensorcad": "TensorCAD",
    "tensorice": "TensorIce",
    "ice": "TensorIce",
    "冰区航行": "TensorIce",
    "冰区航行/结构": "TensorIce",
    "冰区结构/冰载荷": "TensorIce",
    "冰区航行/平台可判定性": "TensorIce",
    "tensorknowledge": "TensorKnowledge",
    "knowledge": "TensorKnowledge",
    "tensorplatform": "TensorPlatform",
    "platform": "TensorPlatform",
    "tensorphysics": "TensorPhysics",
    "physics": "TensorPhysics",
    "ship-performance-platform": "ship-performance-platform",
    "ship": "ship-performance-platform",
    "tensorpapers": "TensorPapers",
    "tensordata": "TensorData",
    "tensorbench": "TensorBench",
}

#: R1 规则的最小 slug 长度 (过短的 slug 词边界误报率高)
MIN_SLUG_LEN = 6


def canon_repo(domain: str) -> str:
    """domain -> 规范仓名 (未知 domain 原样保留)。"""
    key = domain.strip().lower()
    return REPO_ALIASES.get(key, domain.strip())


@dataclass(frozen=True)
class CapNode:
    """依赖图节点 = 一条 feature_ledger 能力记录。"""

    slug: str
    repo: str            # 归一化仓名
    domain: str          # 原始 domain (审计)
    title: str
    status: str
    ledger_id: int
    text: str = field(repr=False, default="")  # 拼接文本 (匹配用, 不进 repr)

    @property
    def key(self) -> str:
        return self.slug


@dataclass(frozen=True)
class CapEdge:
    """有向依赖边: src 依赖 dst (dst 是 src 的上游)。"""

    src: str
    dst: str
    src_repo: str
    dst_repo: str
    kind: str = "slug_ref"
    weight: int = 1          # 引用出现次数 (证据强度)
    evidence: str = ""       # 命中片段 (审计)

    @property
    def cross_repo(self) -> bool:
        return self.src_repo != self.dst_repo


@dataclass
class CapabilityGraph:
    nodes: List[CapNode]
    edges: List[CapEdge]
    topo_order: List[str] = field(default_factory=list)
    cycle_report: Dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._by_slug: Dict[str, CapNode] = {n.slug: n for n in self.nodes}
        self._out: Dict[str, List[str]] = defaultdict(list)   # src -> [dst]
        self._in: Dict[str, List[str]] = defaultdict(list)    # dst -> [src]
        for e in self.edges:
            self._out[e.src].append(e.dst)
            self._in[e.dst].append(e.src)

    def node(self, slug: str) -> CapNode:
        return self._by_slug[slug]

    def upstream(self, slug: str) -> List[str]:
        """直接上游 (被依赖方)。"""
        return list(self._out.get(slug, ()))

    def downstream(self, slug: str) -> List[str]:
        """直接下游 (依赖方)。"""
        return list(self._in.get(slug, ()))

    def downstream_closure(self, slugs: Iterable[str]) -> Dict[str, int]:
        """传递闭包: 给定上游 slug 集合, 返回 {下游 slug: 最短深度}。

        深度 = 从任一给定上游出发的最短有向距离 (1 = 直接依赖)。
        给定集合自身不入结果。
        """
        seeds = {s for s in slugs if s in self._by_slug}
        dist: Dict[str, int] = {s: 0 for s in seeds}
        q = deque(sorted(seeds))
        while q:
            cur = q.popleft()
            for nxt in self._in.get(cur, ()):
                if nxt in seeds:
                    continue
                nd = dist[cur] + 1
                if nxt not in dist or nd < dist[nxt]:
                    dist[nxt] = nd
                    q.append(nxt)
        return {k: v for k, v in dist.items() if v > 0}

    def cross_repo_edges(self) -> List[CapEdge]:
        return [e for e in self.edges if e.cross_repo]

    def to_dict(self) -> dict:
        return {
            "n_nodes": len(self.nodes),
            "n_edges": len(self.edges),
            "n_cross_repo_edges": len(self.cross_repo_edges()),
            "topo_order": self.topo_order,
            "cycle_report": self.cycle_report,
            "nodes": [
                {"slug": n.slug, "repo": n.repo, "domain": n.domain,
                 "title": n.title, "status": n.status, "ledger_id": n.ledger_id}
                for n in self.nodes
            ],
            "edges": [
                {"src": e.src, "dst": e.dst, "src_repo": e.src_repo,
                 "dst_repo": e.dst_repo, "kind": e.kind, "weight": e.weight,
                 "cross_repo": e.cross_repo, "evidence": e.evidence}
                for e in self.edges
            ],
        }


# ---------------------------------------------------------------------------
# 提取
# ---------------------------------------------------------------------------
def load_ledger(conn) -> List[CapNode]:
    """从 feature_ledger 载入全部能力节点 (文本拼接供 R1 匹配)。"""
    cur = conn.cursor()
    cur.execute(
        """
        select id, slug, domain, coalesce(title, ''), coalesce(status, ''),
               coalesce(title, '') || ' ' || coalesce(acceptance, '') || ' '
                 || coalesce(evidence, '') || ' ' || coalesce(source, '')
        from feature_ledger
        order by id
        """
    )
    nodes: List[CapNode] = []
    for lid, slug, domain, title, status, text in cur.fetchall():
        nodes.append(
            CapNode(
                slug=slug,
                repo=canon_repo(domain),
                domain=domain,
                title=title,
                status=status,
                ledger_id=lid,
                text=text,
            )
        )
    return nodes


def _snippet(text: str, pat: re.Pattern, width: int = 90) -> str:
    m = pat.search(text)
    if not m:
        return ""
    lo = max(0, m.start() - width // 2)
    hi = min(len(text), m.end() + width // 2)
    return ("…" if lo > 0 else "") + text[lo:hi].replace("\n", " ") + ("…" if hi < len(text) else "")


def extract_edges(nodes: Sequence[CapNode]) -> List[CapEdge]:
    """R1 规则提取依赖边 (跨仓, 词边界, 大小写不敏感)。

    同一 (src, dst) 对合并为一条边, weight = 引用出现总次数。
    """
    by_slug: Dict[str, CapNode] = {n.slug: n for n in nodes}
    pats: Dict[str, re.Pattern] = {
        n.slug: re.compile(r"\b" + re.escape(n.slug) + r"\b", re.IGNORECASE)
        for n in nodes
        if len(n.slug) >= MIN_SLUG_LEN
    }
    agg: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    for a in nodes:
        for b in nodes:
            if a.slug == b.slug or a.repo == b.repo:
                continue
            pat = pats.get(b.slug)
            if pat is None:
                continue
            hits = pat.findall(a.text)
            if hits:
                agg[(a.slug, b.slug)].extend(hits)
    edges: List[CapEdge] = []
    for (src, dst), hits in sorted(agg.items()):
        a, b = by_slug[src], by_slug[dst]
        edges.append(
            CapEdge(
                src=src,
                dst=dst,
                src_repo=a.repo,
                dst_repo=b.repo,
                kind="slug_ref",
                weight=len(hits),
                evidence=_snippet(a.text, pats[dst]),
            )
        )
    return edges


# ---------------------------------------------------------------------------
# DAG 校验 / 破环
# ---------------------------------------------------------------------------
def topological_sort(
    nodes: Sequence[CapNode], edges: Sequence[CapEdge]
) -> Tuple[List[str], List[str]]:
    """Kahn 拓扑排序。返回 (排序结果, 未排序节点=环上/环下游)。

    排序确定性: 同层按 slug 字典序。
    """
    slugs = {n.slug for n in nodes}
    adj: Dict[str, List[str]] = defaultdict(list)
    indeg: Dict[str, int] = {s: 0 for s in slugs}
    for e in edges:
        if e.src in slugs and e.dst in slugs:
            adj[e.dst].append(e.src)  # 拓扑序: 上游(dst) 先于 下游(src)
            indeg[e.src] += 1
    ready = sorted(s for s in slugs if indeg[s] == 0)
    order: List[str] = []
    while ready:
        cur = ready.pop(0)
        order.append(cur)
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
        ready.sort()
    cyclic = sorted(s for s in slugs if s not in set(order))
    return order, cyclic


def break_cycles(
    nodes: Sequence[CapNode], edges: Sequence[CapEdge]
) -> Tuple[List[CapEdge], List[CapEdge], Dict[str, object]]:
    """确定性破环: 按 (weight 升序, src, dst) 逐条丢弃最弱证据边直到无环。

    返回 (保留边, 丢弃边, 报告)。丢弃边如实记录, 不粉饰。
    """
    kept = list(edges)
    dropped: List[CapEdge] = []
    while True:
        _, cyclic = topological_sort(nodes, kept)
        if not cyclic:
            break
        cand = sorted(kept, key=lambda e: (e.weight, e.src, e.dst))
        victim = cand[0]
        kept.remove(victim)
        dropped.append(victim)
    report = {
        "had_cycles": bool(dropped),
        "dropped_edges": [
            {"src": e.src, "dst": e.dst, "weight": e.weight, "evidence": e.evidence}
            for e in dropped
        ],
        "cyclic_nodes_before_break": sorted({s for e in dropped for s in (e.src, e.dst)}),
    }
    return kept, dropped, report


def build_graph(conn, persist: bool = False) -> CapabilityGraph:
    """完整构建: 载入 -> 提取 -> 破环(如需) -> 拓扑排序。

    persist=True 时把边写入 capability_dependency_edges 表 (审计留痕)。
    """
    nodes = load_ledger(conn)
    edges = extract_edges(nodes)
    kept, dropped, report = break_cycles(nodes, edges)
    order, cyclic = topological_sort(nodes, kept)
    assert not cyclic, f"破环后仍有环: {cyclic}"
    g = CapabilityGraph(nodes=nodes, edges=kept, topo_order=order, cycle_report=report)
    if persist:
        from .store import ensure_schema

        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("delete from capability_dependency_edges where graph_version = %s",
                    ("v1-r1",))
        for e in kept:
            cur.execute(
                """
                insert into capability_dependency_edges
                    (src_slug, dst_slug, src_repo, dst_repo, kind, weight,
                     evidence, cross_repo, graph_version)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (src_slug, dst_slug, graph_version) do nothing
                """,
                (e.src, e.dst, e.src_repo, e.dst_repo, e.kind, e.weight,
                 e.evidence, e.cross_repo, "v1-r1"),
            )
        conn.commit()
    return g
