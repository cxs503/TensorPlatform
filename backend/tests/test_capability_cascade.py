"""capability_cascade pytest (P336W3-N04 跨仓能力依赖图与验证级联).

运行: cd backend && pytest tests/test_capability_cascade.py -q

纯函数用例 (合成数据, 无 DB) + PG 集成用例 (真实 feature_ledger,
DB 不可达时 skip)。判据映射:
    C1 依赖图覆盖 >=20 跨仓边      -> test_pg_c1_cross_repo_edges
    C2 级联触发 <=1min             -> test_pg_c2_cascade_latency
    C3 无环 (拓扑排序)             -> test_pg_c3_dag + 合成环用例
    C4 契约注入 100% 标注          -> test_c4_annotation_coverage_*
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from services.capability_cascade.cascade import CascadeEngine, TriggerEvent, VerifyTask
from services.capability_cascade.contract import (
    UNMERGED,
    UNMERGED_NOTE,
    UpstreamStatus,
    check_annotation_coverage,
    inject_contract,
)
from services.capability_cascade.graph import (
    CapEdge,
    CapNode,
    CapabilityGraph,
    break_cycles,
    extract_edges,
    topological_sort,
)
from services.capability_cascade.queue import QueueStore, build_job_spec

BACKEND = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# 合成图工具
# ---------------------------------------------------------------------------
def _node(slug, repo, title="t", text=""):
    return CapNode(slug=slug, repo=repo, domain=repo, title=title,
                   status="open", ledger_id=hash(slug) % 100000, text=text)


def _synthetic_graph():
    """A(TensorIce) 依赖 B(TensorLBM) 依赖 C(TensorPlatform);
    D(TensorPapers) 依赖 A 与 B; E(TensorLBM) 与 A 互引 (制造 2-环)。"""
    nodes = [
        _node("ICE-CONTACT", "TensorIce", "冰接触",
              "depends on LBM-KERNEL and PLAT-CORE, coupled with LBM-EXTRA"),
        _node("LBM-KERNEL", "TensorLBM", "LBM 内核", "uses PLAT-CORE"),
        _node("PLAT-CORE", "TensorPlatform", "平台核心", ""),
        _node("PAPER-ICE", "TensorPapers", "冰区论文", "cites ICE-CONTACT and LBM-KERNEL"),
        _node("LBM-EXTRA", "TensorLBM", "LBM 扩展", "references ICE-CONTACT"),
    ]
    edges = extract_edges(nodes)
    return nodes, edges


def _graph(nodes, edges):
    order, cyclic = topological_sort(nodes, edges)
    return CapabilityGraph(nodes=nodes, edges=edges, topo_order=order,
                           cycle_report={"had_cycles": bool(cyclic)})


# ---------------------------------------------------------------------------
# 图提取 (R1 规则)
# ---------------------------------------------------------------------------
def test_extract_edges_cross_repo_only():
    nodes, edges = _synthetic_graph()
    pairs = {(e.src, e.dst) for e in edges}
    assert ("ICE-CONTACT", "LBM-KERNEL") in pairs
    assert ("ICE-CONTACT", "PLAT-CORE") in pairs
    assert ("LBM-KERNEL", "PLAT-CORE") in pairs
    assert ("PAPER-ICE", "ICE-CONTACT") in pairs
    assert ("PAPER-ICE", "LBM-KERNEL") in pairs
    # 同仓引用不成边 (LBM-EXTRA 与 LBM-KERNEL 同仓)
    assert not any(e.src == "LBM-EXTRA" and e.dst == "LBM-KERNEL" for e in edges)
    assert all(e.cross_repo for e in edges)


def test_extract_edges_word_boundary_no_substring_false_positive():
    # "LBM-KERNEL" 不应被 "XLBM-KERNELX" 之外的子串误配; 短 slug (<6) 不参与
    nodes = [
        _node("SHORT", "TensorIce", "短", "mentions PLAT-CORE"),
        _node("PLAT-CORE", "TensorPlatform", "核心", ""),
        _node("ICE-EDGE", "TensorIce", "边", "mentions PLAT-COREX and PLAT-CORE"),
    ]
    edges = extract_edges(nodes)
    pairs = {(e.src, e.dst) for e in edges}
    assert ("ICE-EDGE", "PLAT-CORE") in pairs
    assert ("SHORT", "PLAT-CORE") in pairs  # SHORT 长度 5 < 6 但它是 src, 规则限制的是 dst slug
    assert not any(e.dst == "SHORT" for e in edges)  # 短 slug 不作 dst


def test_topological_sort_order_upstream_first():
    nodes, edges = _synthetic_graph()
    kept, dropped, report = break_cycles(nodes, edges)
    order, cyclic = topological_sort(nodes, kept)
    assert cyclic == []
    pos = {s: i for i, s in enumerate(order)}
    # 上游先于下游
    assert pos["PLAT-CORE"] < pos["LBM-KERNEL"] < pos["ICE-CONTACT"]
    assert pos["ICE-CONTACT"] < pos["PAPER-ICE"]
    assert report["had_cycles"] is True  # 合成图含互引环, 破环必须如实记录
    assert dropped, "环必须被破除并记录"


def test_break_cycles_deterministic_and_honest():
    nodes, edges = _synthetic_graph()
    kept1, dropped1, rep1 = break_cycles(nodes, edges)
    kept2, dropped2, rep2 = break_cycles(nodes, edges)
    assert [(e.src, e.dst) for e in kept1] == [(e.src, e.dst) for e in kept2]
    assert [(e.src, e.dst) for e in dropped1] == [(e.src, e.dst) for e in dropped2]
    assert rep1["had_cycles"] is True
    assert rep1["dropped_edges"], "被丢弃边必须留痕"
    # 破环后必须无环
    _, cyclic = topological_sort(nodes, kept1)
    assert cyclic == []


def test_downstream_closure_depths():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    closure = g.downstream_closure(["PLAT-CORE"])
    # LBM-KERNEL 与 ICE-CONTACT 都直接引用 PLAT-CORE => 深度 1
    assert closure["LBM-KERNEL"] == 1
    assert closure["ICE-CONTACT"] == 1
    # PAPER-ICE 经 ICE-CONTACT/LBM-KERNEL 间接依赖 => 深度 2
    assert closure["PAPER-ICE"] == 2
    assert closure["LBM-EXTRA"] == 2
    assert "PLAT-CORE" not in closure


# ---------------------------------------------------------------------------
# 级联引擎
# ---------------------------------------------------------------------------
def test_cascade_on_event_generates_downstream_tasks():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    engine = CascadeEngine(g)
    ev = TriggerEvent(repo="TensorLBM", kind="commit", ref="abc123")
    tasks = engine.on_event(ev)
    caps = {t.capability for t in tasks}
    # TensorLBM 变更 => 依赖它的 ICE-CONTACT / PAPER-ICE 重验证
    assert "ICE-CONTACT" in caps
    assert "PAPER-ICE" in caps
    # 同仓其它能力 (LBM-EXTRA) 不在下游闭包 => 不生成
    assert "LBM-EXTRA" not in caps
    # 依赖序: 深度小的在前
    depths = [t.depth for t in tasks]
    assert depths == sorted(depths)
    by_cap = {t.capability: t for t in tasks}
    # 两者都直接引用 LBM-KERNEL (变更集成员) => 深度 1
    assert by_cap["ICE-CONTACT"].depth == 1
    assert by_cap["PAPER-ICE"].depth == 1
    assert by_cap["ICE-CONTACT"].cross_repo is True


def test_cascade_task_key_idempotent():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    engine = CascadeEngine(g)
    ev = TriggerEvent(repo="TensorLBM", kind="commit", ref="abc123")
    t1 = engine.on_event(ev)
    t2 = engine.on_event(ev)
    assert [t.task_key for t in t1] == [t.task_key for t in t2]
    assert len({t.task_key for t in t1}) == len(t1)  # 无重复 key
    assert all(t.task_key.startswith("cascade:commit:abc123:") for t in t1)


def test_cascade_no_change_no_tasks():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    engine = CascadeEngine(g)
    assert engine.on_event(TriggerEvent(repo="TensorDEM", kind="commit", ref="zzz")) == []


def test_build_job_spec():
    t = VerifyTask(task_key="k", capability="ICE-CONTACT", repo="TensorIce",
                   upstream_repo="TensorLBM", upstream_ref="abc",
                   trigger_kind="commit", depth=1, priority=0, cross_repo=True)
    spec = build_job_spec(t)
    assert spec["repo"] == "TensorIce"
    assert spec["ref"] == "main"
    assert "cascade re-verification" in spec["note"]
    assert spec["sched"] == "cluster_queue"
    spec2 = build_job_spec(t, test_hint="pytest tests/test_ice.py -q")
    assert spec2["cmd"] == "pytest tests/test_ice.py -q"


# ---------------------------------------------------------------------------
# 契约注入 (C4)
# ---------------------------------------------------------------------------
def _statuses_for(g, unmerged_repos):
    return {
        n.repo: UpstreamStatus(repo=n.repo, branch="agent/demo",
                               status=UNMERGED if n.repo in unmerged_repos else "MERGED")
        for n in g.nodes
    }


def test_c4_annotation_coverage_all_unmerged():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    statuses = _statuses_for(g, {"TensorLBM", "TensorPlatform", "TensorIce"})
    injected = {
        n.slug: inject_contract(f"goal {n.slug}", n.slug, g, statuses)
        for n in g.nodes if g.upstream(n.slug)
    }
    cov = check_annotation_coverage(injected, g, statuses)
    assert cov["denominator"] >= 3
    assert cov["passed"] is True
    assert cov["coverage"] == 1.0
    assert cov["missing"] == []
    for slug, text in injected.items():
        if any(statuses[graph_repo(g, u)].status == UNMERGED for u in g.upstream(slug)):
            assert UNMERGED_NOTE in text


def graph_repo(g, slug):
    return g.node(slug).repo


def test_c4_no_annotation_when_all_merged():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    statuses = _statuses_for(g, set())  # 全部已合并
    goal = "goal ICE-CONTACT"
    out = inject_contract(goal, "ICE-CONTACT", g, statuses)
    assert out == goal  # 无未合并上游 => 不注入
    cov = check_annotation_coverage({"ICE-CONTACT": out}, g, statuses)
    assert cov["denominator"] == 0
    assert cov["passed"] is True


def test_c4_partial_unmerged_only_annotates_affected():
    nodes, edges = _synthetic_graph()
    kept, _, _ = break_cycles(nodes, edges)
    g = _graph(nodes, kept)
    # 只有 TensorPlatform 未合并: ICE-CONTACT (依赖 PLAT-CORE) 必须标注;
    # PAPER-ICE 的上游 ICE-CONTACT/LBM-KERNEL 仓已合并 => 不标注
    statuses = _statuses_for(g, {"TensorPlatform"})
    out_ice = inject_contract("goal", "ICE-CONTACT", g, statuses)
    out_paper = inject_contract("goal", "PAPER-ICE", g, statuses)
    assert UNMERGED_NOTE in out_ice
    assert UNMERGED_NOTE not in out_paper
    assert "PLAT-CORE" in out_ice  # 契约块列出未合并上游能力


# ---------------------------------------------------------------------------
# PG 集成 (真实 feature_ledger; DB 不可达则 skip)
# ---------------------------------------------------------------------------
def _pg_conn():
    try:
        import psycopg

        from services.capability_cascade.store import dsn_from_env

        dsn = dsn_from_env()
        if dsn.startswith("postgresql+psycopg://"):
            dsn = "postgresql://" + dsn[len("postgresql+psycopg://"):]
        conn = psycopg.connect(dsn, connect_timeout=5)
        conn.execute("select 1")
        return conn
    except Exception as exc:  # pragma: no cover - 环境相关
        pytest.skip(f"PG 不可达: {exc}")


@pytest.fixture(scope="module")
def pg():
    conn = _pg_conn()
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture(scope="module")
def real_graph(pg):
    from services.capability_cascade.graph import build_graph

    return build_graph(pg)


def test_pg_c1_cross_repo_edges(pg, real_graph):
    """C1: 依赖图覆盖 >=20 条跨仓 capability 依赖边。"""
    n = len(real_graph.cross_repo_edges())
    assert n >= 20, f"跨仓边 {n} < 20"


def test_pg_c3_dag(pg, real_graph):
    """C3: 依赖图 DAG 校验通过 (拓扑排序无环)。"""
    order, cyclic = topological_sort(real_graph.nodes, real_graph.edges)
    assert cyclic == [], f"存在环: {cyclic}"
    assert len(order) == len(real_graph.nodes)
    assert real_graph.cycle_report.get("had_cycles") in (True, False)


def test_pg_c2_cascade_latency(pg, real_graph):
    """C2: 上游变更 -> 下游重验证任务自动生成, 延迟 <= 60s。"""
    from services.capability_cascade.queue import QueueStore
    from services.capability_cascade.store import ensure_schema
    from services.capability_cascade.watcher import record_event

    ensure_schema(pg)
    engine = CascadeEngine(real_graph)
    # 选一个真实有下游闭包的上游仓 (取跨仓边 dst 出现最多的仓)
    from collections import Counter

    dst_repo = Counter(e.dst_repo for e in real_graph.cross_repo_edges()).most_common(1)[0][0]
    ref = f"pytest-c2-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    t0 = datetime.now(timezone.utc)
    record_event(pg, dst_repo, "commit", ref, payload={"source": "pytest-c2"})
    ev = TriggerEvent(repo=dst_repo, kind="commit", ref=ref, at=t0)
    tasks = engine.on_event(ev, now=t0)
    t1 = datetime.now(timezone.utc)
    assert tasks, f"{dst_repo} 无下游闭包, 选仓失败"
    latency = (t1 - t0).total_seconds()
    assert latency <= 60.0, f"级联生成延迟 {latency}s > 60s"
    qs = QueueStore(pg)
    added = qs.enqueue(tasks)
    assert added == len(tasks)
    # 幂等: 二次入队 0 新增
    assert qs.enqueue(tasks) == 0
    # 出队依赖序: depth 非降
    batch = qs.next_batch(n=len(tasks))
    depths = [b["depth"] for b in batch]
    assert depths == sorted(depths)
    for b in batch:
        qs.finish(b["task_key"], "done", {"note": "pytest-c2"})


def test_pg_queue_roundtrip_and_job_spec(pg):
    from services.capability_cascade.queue import QueueStore
    from services.capability_cascade.store import ensure_schema

    ensure_schema(pg)
    qs = QueueStore(pg)
    t = VerifyTask(task_key=f"pytest-rt-{datetime.now(timezone.utc).strftime('%f')}",
                   capability="X-CAP", repo="TensorIce", upstream_repo="TensorLBM",
                   upstream_ref="deadbeef", trigger_kind="commit",
                   depth=1, priority=0, cross_repo=True)
    assert qs.enqueue([t]) == 1
    batch = qs.next_batch(n=1)
    assert batch and batch[0]["capability"] == "X-CAP"
    spec = batch[0]["job_spec"]
    assert spec["repo"] == "TensorIce" and spec["ref"] == "main"
    disp = qs.dispatch(batch[0]["task_key"], dry_run=True)
    assert disp["dry_run"] is True
    qs.finish(batch[0]["task_key"], "done", {"ok": True})
    assert qs.count(state="done") >= 1


def test_pg_graph_persist_audit(pg):
    """依赖图边落库 (审计留痕), 与内存图一致。"""
    from services.capability_cascade.graph import build_graph
    from services.capability_cascade.store import ensure_schema

    ensure_schema(pg)
    g = build_graph(pg, persist=True)
    cur = pg.cursor()
    cur.execute("select count(*) from capability_dependency_edges where graph_version='v1-r1'")
    n_db = int(cur.fetchone()[0])
    assert n_db == len(g.edges)
    cur.execute(
        "select count(*) from capability_dependency_edges "
        "where graph_version='v1-r1' and cross_repo"
    )
    n_cross = int(cur.fetchone()[0])
    assert n_cross == len(g.cross_repo_edges())
