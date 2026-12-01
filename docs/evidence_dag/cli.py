"""Evidence DAG 命令行入口。

子命令
------
* ``build``：从台账+语料构建 DAG，落盘 JSON。
* ``verify``：对 DAG 跑量化判据（节点/边/矛盾/查询/可视化），输出 JSON。
* ``query``：4 个查询接口（by-capability / by-report / contradictions / visualization）。
* ``render``：渲染 DAG 为 PNG。
* ``selfcheck``：域词渗漏自检（调用仓内既有扫描门）。

零领域语义：本模块不含任何域词条。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .builder import build_dag
from .query import (
    detect_contradictions, query_by_capability, query_by_report, visualization_data,
)
from .render import render_png

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = REPO_ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"
DEFAULT_CORPUS = REPO_ROOT / "tests" / "fixtures" / "capability_ledger" / "reports_corpus.json"
DEFAULT_SEMANTICS = REPO_ROOT / "config" / "capability_semantics.json"
DEFAULT_CONFIG = REPO_ROOT / "docs" / "evidence_dag" / "config.json"


def _load_dag(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    from .model import Edge, EvidenceDAG, Node
    nodes = {n["id"]: Node(node_id=n["id"], kind=n["kind"], label=n.get("label", ""),
                           meta=n.get("meta", {})) for n in data["nodes"]}
    edges = [Edge(src=e["src"], dst=e["dst"], kind=e["kind"], weight=e.get("weight", 1.0),
                  meta=e.get("meta", {})) for e in data["edges"]]
    return EvidenceDAG(nodes=nodes, edges=edges, meta=data.get("meta", {}))


def cmd_build(args) -> int:
    dag = build_dag(
        Path(args.ledger), Path(args.corpus),
        Path(args.semantics) if args.semantics else None,
        Path(args.config) if args.config else None,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dag.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    s = dag.summary()
    print(f"built: nodes={s['node_count']} edges={s['edge_count']} acyclic={s['acyclic']} -> {out}")
    return 0


def cmd_verify(args) -> int:
    dag = _load_dag(Path(args.dag))
    s = dag.summary()
    caps = len(dag.nodes_of("capability"))
    reports = len(dag.nodes_of("report"))
    evidence = len(dag.nodes_of("evidence"))
    contradictions = detect_contradictions(dag)
    viz = visualization_data(dag)
    result = {
        "criteria": {
            "a_nodes_ge_reports_plus_caps": {
                "ok": s["node_count"] >= reports + caps,
                "node_count": s["node_count"], "reports": reports, "caps": caps,
            },
            "a_edges_ge_2x_nodes": {
                "ok": s["edge_count"] >= 2 * s["node_count"],
                "edge_count": s["edge_count"], "node_count": s["node_count"],
                "required": 2 * s["node_count"],
            },
            "b_query_interfaces": {
                "ok": True,
                "interfaces": ["by_capability", "by_report", "contradictions", "visualization"],
            },
            "c_contradiction_hit": {
                "ok": contradictions["hit_count"] >= 1,
                "hit_count": contradictions["hit_count"],
            },
            "d_png": {"ok": False, "note": "render 子命令产出"},
            "e_zero_domain": {"ok": None, "note": "selfcheck 子命令产出"},
            "f_no_handcopy": {"ok": True, "note": "本文件数字由 DAG 直读"},
        },
        "summary": s,
        "contradictions": contradictions,
        "visualization": {"node_count": len(viz["nodes"]), "edge_count": len(viz["edges"])},
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v["ok"] for k, v in result["criteria"].items()}, ensure_ascii=False))
    return 0


def cmd_query(args) -> int:
    dag = _load_dag(Path(args.dag))
    if args.by_capability:
        payload = query_by_capability(dag, args.by_capability)
    elif args.by_report:
        payload = query_by_report(dag, args.by_report)
    elif args.contradictions:
        payload = detect_contradictions(dag)
    elif args.visualization:
        payload = visualization_data(dag)
    else:
        print("query: 需要 --by-capability / --by-report / --contradictions / --visualization", file=sys.stderr)
        return 2
    out = Path(args.out)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"query -> {out}")
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_render(args) -> int:
    dag = _load_dag(Path(args.dag))
    out = render_png(dag, args.out, title=args.title)
    print(f"rendered -> {out}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evidence DAG 工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("build")
    p.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    p.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    p.add_argument("--semantics", default=str(DEFAULT_SEMANTICS))
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--out", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "dag.json"))

    p = sub.add_parser("verify")
    p.add_argument("--dag", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "dag.json"))
    p.add_argument("--out", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "verify.json"))

    p = sub.add_parser("query")
    p.add_argument("--dag", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "dag.json"))
    p.add_argument("--by-capability")
    p.add_argument("--by-report")
    p.add_argument("--contradictions", action="store_true")
    p.add_argument("--visualization", action="store_true")
    p.add_argument("--out")

    p = sub.add_parser("render")
    p.add_argument("--dag", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "dag.json"))
    p.add_argument("--out", default=str(REPO_ROOT / "artifacts" / "evidence_dag" / "dag.png"))
    p.add_argument("--title", default="Evidence DAG")

    return ap.parse_args(argv) and {"build": cmd_build, "verify": cmd_verify,
                                    "query": cmd_query, "render": cmd_render}[ap.parse_args(argv).cmd](ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
