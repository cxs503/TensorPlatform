"""capability_cascade CLI —— 端到端演示与工件生成.

用法 (cd backend):
    python -m services.capability_cascade build-graph --out <dir> [--persist]
    python -m services.capability_cascade cascade --repo <repo> --ref <sha|verdict-id>
        [--kind commit|verdict] --out <dir>
    python -m services.capability_cascade inject --capability <slug> --goal <text|@file>
        --statuses <json> --out <dir>
    python -m services.capability_cascade report --out <dir>   # 全链路 + 判据 JSON
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from .cascade import CascadeEngine, TriggerEvent
from .contract import UNMERGED, UpstreamStatus, check_annotation_coverage, inject_contract
from .graph import build_graph
from .queue import QueueStore
from .store import dsn_from_env, ensure_schema
from .watcher import poll_events, record_event


def _connect():
    dsn = dsn_from_env()
    if dsn.startswith("postgresql+psycopg://"):
        dsn = "postgresql://" + dsn[len("postgresql+psycopg://"):]
    return psycopg.connect(dsn, autocommit=False)


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    print(f"[out] {path}")


def cmd_build_graph(args) -> int:
    conn = _connect()
    t0 = time.perf_counter()
    g = build_graph(conn, persist=args.persist)
    dt = time.perf_counter() - t0
    out = g.to_dict()
    out["build_seconds"] = round(dt, 4)
    _dump(Path(args.out) / "graph.json", out)
    print(f"nodes={out['n_nodes']} edges={out['n_edges']} "
          f"cross_repo={out['n_cross_repo_edges']} build={dt*1000:.1f}ms "
          f"cycles={g.cycle_report.get('had_cycles')}")
    return 0


def cmd_cascade(args) -> int:
    conn = _connect()
    ensure_schema(conn)
    g = build_graph(conn)
    engine = CascadeEngine(g)
    out_dir = Path(args.out)

    # 事件登记 (幂等) + 计时: 事件落库 -> 任务生成 的墙钟时间 (C2)
    t_event = time.perf_counter()
    record_event(conn, args.repo, args.kind, args.ref,
                 payload={"source": "cli", "mission": "m34581"})
    event_at = datetime.now(timezone.utc)
    event = TriggerEvent(repo=args.repo, kind=args.kind, ref=args.ref, at=event_at)
    tasks = engine.on_event(event, now=event_at)
    t_gen = time.perf_counter()
    gen_latency_s = t_gen - t_event

    qs = QueueStore(conn)
    added = qs.enqueue(tasks)
    batch = qs.next_batch(n=min(len(tasks), 50)) if tasks else []
    _dump(out_dir / "cascade_tasks.json", {
        "event": {"repo": args.repo, "kind": args.kind, "ref": args.ref,
                  "at": event_at.isoformat()},
        "n_tasks": len(tasks),
        "n_new_in_queue": added,
        "generation_latency_s": round(gen_latency_s, 6),
        "c2_threshold_s": 60.0,
        "c2_passed": gen_latency_s <= 60.0,
        "tasks": [t.to_row() for t in tasks],
        "queue_order": [b["task_key"] for b in batch],
    })
    print(f"event={args.kind}:{args.ref} tasks={len(tasks)} new={added} "
          f"latency={gen_latency_s*1000:.2f}ms c2={'PASS' if gen_latency_s <= 60 else 'FAIL'}")
    return 0


def cmd_inject(args) -> int:
    conn = _connect()
    g = build_graph(conn)
    goal = args.goal
    if goal.startswith("@"):
        goal = Path(goal[1:]).read_text()
    statuses = {k: UpstreamStatus(**v) for k, v in json.loads(args.statuses).items()}
    injected = inject_contract(goal, args.capability, g, statuses)
    cov = check_annotation_coverage({args.capability: injected}, g, statuses)
    out_dir = Path(args.out)
    (out_dir / "injected_goal.txt").write_text(injected)
    _dump(out_dir / "injection_coverage.json", cov)
    print(f"capability={args.capability} coverage={cov['coverage']:.0%} "
          f"passed={cov['passed']}")
    return 0


def cmd_report(args) -> int:
    """全链路: 图 + 级联 + 契约注入 + C1-C4 判据 -> report.json."""
    conn = _connect()
    ensure_schema(conn)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # (1) 依赖图
    t0 = time.perf_counter()
    g = build_graph(conn, persist=True)
    build_s = time.perf_counter() - t0
    gdict = g.to_dict()
    gdict["build_seconds"] = round(build_s, 4)
    _dump(out_dir / "graph.json", gdict)

    # (2) 级联: 优先用真实事件源 (最近的有下游闭包的事件); 无则如实登记
    #     一个 commit 事件兜底。计时 = 事件确认 -> 任务入队 的墙钟时间 (C2)。
    engine = CascadeEngine(g)
    events = poll_events(conn, since=datetime(2000, 1, 1, tzinfo=timezone.utc),
                         include_verdicts=True)
    chosen, tasks = None, []
    for ev in reversed(events):
        cand = engine.on_event(ev)
        if cand:
            chosen, tasks = ev, cand
            break
    t_cascade = time.perf_counter()
    if chosen is None:
        chosen = TriggerEvent(repo="TensorLBM", kind="commit",
                              ref="demo-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"))
        record_event(conn, chosen.repo, chosen.kind, chosen.ref,
                     payload={"source": "report-fallback", "mission": "m34581"})
        tasks = engine.on_event(chosen)
    qs = QueueStore(conn)
    added = qs.enqueue(tasks)
    batch = qs.next_batch(n=min(len(tasks), 200)) if tasks else []
    gen_latency_s = time.perf_counter() - t_cascade
    _dump(out_dir / "cascade_tasks.json", {
        "event": {"repo": chosen.repo, "kind": chosen.kind, "ref": chosen.ref,
                  "at": (chosen.at or datetime.now(timezone.utc)).isoformat()},
        "n_tasks": len(tasks),
        "n_new_in_queue": added,
        "generation_latency_s": round(gen_latency_s, 6),
        "c2_threshold_s": 60.0,
        "c2_passed": gen_latency_s <= 60.0,
        "tasks": [t.to_row() for t in tasks],
        "queue_order": [b["task_key"] for b in batch],
    })

    # (3) 契约注入: 对图中全部含上游的能力注入并复核 C4。
    #     statuses 取最坏情形 (全部上游仓 UNMERGED) —— 若最坏情形下
    #     标注仍 100% 覆盖, 则任意真实分支状态子集必然覆盖。
    statuses = {n.repo: UpstreamStatus(repo=n.repo, branch="agent/demo",
                                       status=UNMERGED)
                for n in g.nodes}
    injected = {}
    for n in g.nodes:
        if g.upstream(n.slug):
            injected[n.slug] = inject_contract(
                f"任务目标: 验证能力 {n.slug} ({n.repo})", n.slug, g, statuses)
    cov = check_annotation_coverage(injected, g, statuses)
    _dump(out_dir / "injection_coverage.json", cov)
    (out_dir / "injected_goals_sample.json").write_text(
        json.dumps(dict(list(injected.items())[:5]), ensure_ascii=False, indent=2))

    # (4) 判据汇总
    c1 = gdict["n_cross_repo_edges"] >= 20
    c3 = (not g.cycle_report.get("had_cycles")) and len(g.topo_order) == gdict["n_nodes"]
    report = {
        "mission": "m34581",
        "node": "P336W3-N04",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "graph": {
            "n_nodes": gdict["n_nodes"],
            "n_edges": gdict["n_edges"],
            "n_cross_repo_edges": gdict["n_cross_repo_edges"],
            "build_seconds": gdict["build_seconds"],
            "cycle_report": gdict["cycle_report"],
        },
        "cascade": {
            "event": {"repo": chosen.repo, "kind": chosen.kind, "ref": chosen.ref},
            "n_tasks": len(tasks),
            "n_new_in_queue": added,
            "generation_latency_s": round(gen_latency_s, 6),
        },
        "criteria": {
            "C1_cross_repo_edges": {"value": gdict["n_cross_repo_edges"],
                                    "threshold": ">=20", "passed": c1},
            "C2_cascade_latency_s": {"value": round(gen_latency_s, 6),
                                    "threshold": "<=60", "passed": gen_latency_s <= 60.0},
            "C3_dag": {"value": {"had_cycles": g.cycle_report.get("had_cycles", False),
                                 "topo_sorted": len(g.topo_order),
                                 "nodes": gdict["n_nodes"]},
                       "threshold": "无环", "passed": c3},
            "C4_contract_annotation": {"value": cov, "threshold": "100%",
                                       "passed": cov["passed"]},
        },
        "all_passed": c1 and (gen_latency_s <= 60.0) and c3 and cov["passed"],
    }
    _dump(out_dir / "report.json", report)
    print(json.dumps(report["criteria"], ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="services.capability_cascade")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("build-graph")
    sp.add_argument("--out", required=True)
    sp.add_argument("--persist", action="store_true")
    sp.set_defaults(fn=cmd_build_graph)
    sp = sub.add_parser("cascade")
    sp.add_argument("--repo", required=True)
    sp.add_argument("--ref", required=True)
    sp.add_argument("--kind", choices=["commit", "verdict"], default="commit")
    sp.add_argument("--out", required=True)
    sp.set_defaults(fn=cmd_cascade)
    sp = sub.add_parser("inject")
    sp.add_argument("--capability", required=True)
    sp.add_argument("--goal", required=True)
    sp.add_argument("--statuses", required=True,
                    help="JSON: {repo: {repo, branch, status, head, note}}")
    sp.add_argument("--out", required=True)
    sp.set_defaults(fn=cmd_inject)
    sp = sub.add_parser("report")
    sp.add_argument("--out", required=True)
    sp.set_defaults(fn=cmd_report)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
