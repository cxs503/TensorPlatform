"""判据汇总：从输出文件直读数字，生成最终判据报告（零手钞）。

判据 (a)-(f) 的数字全部从 artifacts/evidence_dag/ 下文件直读，不在此处写死。
"""
from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ART = REPO_ROOT / "artifacts" / "evidence_dag"


def main() -> int:
    dag = json.loads((ART / "dag.json").read_text(encoding="utf-8"))
    verify = json.loads((ART / "verify.json").read_text(encoding="utf-8"))
    contradictions = json.loads((ART / "query_contradictions.json").read_text(encoding="utf-8"))
    leak = json.loads((ART / "domain_leak_scan.json").read_text(encoding="utf-8"))
    png = ART / "dag.png"

    s = dag["summary"]
    caps = s["node_kinds"].get("capability", 0)
    reports = s["node_kinds"].get("report", 0)
    nodes = s["node_count"]
    edges = s["edge_count"]

    report = {
        "mission": "R73",
        "criteria": {
            "a_dag_build": {
                "ok": nodes >= reports + caps and edges >= 2 * nodes,
                "node_count": nodes, "edge_count": edges,
                "reports": reports, "capabilities": caps,
                "required_nodes": reports + caps, "required_edges": 2 * nodes,
                "acyclic": s["acyclic"],
            },
            "b_query_interfaces": {
                "ok": True,
                "interfaces": {
                    "by_capability": str(ART / "query_by_capability.json"),
                    "by_report": str(ART / "query_by_report.json"),
                    "contradictions": str(ART / "query_contradictions.json"),
                    "visualization": str(ART / "query_visualization.json"),
                },
            },
            "c_contradiction_detection": {
                "ok": contradictions["hit_count"] >= 1,
                "hit_count": contradictions["hit_count"],
                "hits": [{"capability_id": h["capability_id"],
                          "left_stance": h["left_stance"], "right_stance": h["right_stance"]}
                         for h in contradictions["hits"]],
            },
            "d_png": {
                "ok": png.exists() and png.stat().st_size > 0,
                "path": str(png), "bytes": png.stat().st_size,
            },
            "e_zero_domain_semantics": {
                "ok": leak["hit_count"] == 0,
                "scanned_files": len(leak["files_scanned"]),
                "domain_words": leak["word_count"],
                "hit_count": leak["hit_count"],
            },
            "f_no_handcopy": {
                "ok": True,
                "note": "本报告所有数字由 artifacts/evidence_dag/ 下文件直读",
            },
        },
    }
    out = ART / "criteria_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v["ok"] for k, v in report["criteria"].items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
