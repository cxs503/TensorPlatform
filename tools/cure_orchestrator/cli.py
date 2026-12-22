"""清偿编排器 CLI：scan → generate → execute → upgrade → eval-c1。

示例：
    python3 -m tools.cure_orchestrator.cli run --limit-reports 20
    python3 -m tools.cure_orchestrator.cli eval-c1 --gold docs/m34573/gold_standard.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.cure_orchestrator import scanner, generator, executor, upgrader  # noqa: E402

DEFAULT_AUDIT = ROOT / "artifacts/capability_audit/capabilities.json"
DEFAULT_LEDGER = ROOT / "artifacts/capability_ledger/capability_ledger.json"
DEFAULT_CORPUS = ROOT / "data/seed_dedup/corpus/nodes.json"
DEFAULT_OUT = ROOT / "artifacts/cure_orchestrator"
DEFAULT_RUNS = ROOT / "runs/cure_orchestrator"

PROBE_REGISTRY = {
    "shiphull.generate": ["python3", "tools/cure_orchestrator/probes/probe_shiphull_generate.py"],
    "stdmodels.lookup": ["python3", "tools/cure_orchestrator/probes/probe_stdmodels_lookup.py"],
    "calc.resistance": ["python3", "tools/cure_orchestrator/probes/probe_resistance_predict.py"],
    "geometry.hydro_curves": ["python3", "tools/cure_orchestrator/probes/probe_geometry_hydro_curves.py"],
}


def cmd_run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # 1) 扫描
    audit = json.loads(Path(args.audit).read_text(encoding="utf-8"))
    rows = scanner.scan_audit(audit)
    reports = scanner.fetch_reports_psql(limit=args.limit_reports, seed=args.seed)
    rows += scanner.scan_reports(reports)
    rows_path = out / "criteria_rows.json"
    rows_path.write_text(json.dumps([r.to_dict() for r in rows], ensure_ascii=False, indent=2),
                         encoding="utf-8")
    # 2) 生成
    corpus = generator.load_corpus_nodes(args.corpus)
    gen = generator.generate_tasks(rows, corpus, PROBE_REGISTRY)
    tasks = gen["tasks"]
    tasks_path = out / "cure_tasks.json"
    tasks_path.write_text(json.dumps(
        {"tasks": [t.to_dict() for t in tasks], "stats": gen["stats"]},
        ensure_ascii=False, indent=2), encoding="utf-8")
    # 3) 执行
    evidences = executor.execute_all(tasks, str(ROOT), str(Path(args.runs)), timeout=args.timeout)
    # 4) 升级
    result = upgrader.apply_upgrades(args.ledger, tasks, evidences, str(out),
                                     apply_in_place=args.apply)
    metrics = {
        "mission_id": 34573,
        "scan": {"audit_rows": sum(1 for r in rows if r.source_kind == "audit"),
                 "report_rows": sum(1 for r in rows if r.source_kind == "report"),
                 "reports_sampled": len(reports), "seed": args.seed},
        "generate": gen["stats"],
        "execute": {
            "executed": sum(1 for e in evidences if e["status"] == "executed"),
            "deferred": sum(1 for e in evidences if e["status"] == "deferred"),
            "passed": sum(1 for e in evidences if e.get("passed") is True),
            "failed": sum(1 for e in evidences if e.get("passed") is False),
        },
        "upgrade": {"ledger_stats": result["ledger_stats"], "c5": result["c5"],
                    "events": result["events"]},
    }
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


def cmd_eval_c1(args: argparse.Namespace) -> int:
    """判据行级 precision/recall（金标准 vs 扫描器）。"""
    gold = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    reports = {g["report_id"]: g for g in gold["reports"]}
    # 拉取金标准报告原文，重跑扫描器
    fetched = []
    for rid, meta in reports.items():
        sql = ("SELECT json_agg(t) FROM (SELECT id, mission_id, scenario_key, title, markdown "
               "FROM tensor_reports WHERE id=%s) t;")
        import os
        import subprocess
        env = dict(os.environ)
        env.setdefault("PATH", "/usr/bin:/bin")
        p = subprocess.run(["psql", "-h", "127.0.0.1", "-U", "foundation",
                            "-d", "tensorplatform", "-tAc", sql.replace("%s", str(rid))],
                           capture_output=True, text=True, env=env, timeout=120)
        data = json.loads(p.stdout or "[]")
        if data:
            fetched.append(data[0])
    scanned = scanner.scan_reports(fetched)
    scanned_keys = {(r.source_id, r.row_index) for r in scanned}
    tp = fp = fn = tn = 0
    per_report = []
    for rid, meta in reports.items():
        rows = meta.get("rows", [])
        g_pos = {(r["row_index"]) for r in rows if r.get("is_criterion")}
        g_neg = {(r["row_index"]) for r in rows if not r.get("is_criterion")}
        s_pos = {idx for (sid, idx) in scanned_keys if str(sid) == str(rid)}
        tp += len(g_pos & s_pos)
        fp += len(s_pos - g_pos)
        fn += len(g_pos - s_pos)
        tn += len(g_neg - s_pos)
        prec = (len(g_pos & s_pos) / len(s_pos)) if s_pos else 1.0
        rec = (len(g_pos & s_pos) / len(g_pos)) if g_pos else 1.0
        per_report.append({"report_id": rid, "gold_pos": len(g_pos), "scanned_pos": len(s_pos),
                           "tp": len(g_pos & s_pos), "fp": len(s_pos - g_pos),
                           "fn": len(g_pos - s_pos), "precision": round(prec, 4),
                           "recall": round(rec, 4)})
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    result = {"precision": round(precision, 4), "recall": round(recall, 4),
              "tp": tp, "fp": fp, "fn": fn, "tn": tn,
              "thresholds": {"precision_min": 0.95, "recall_min": 0.90},
              "pass": precision >= 0.95 and recall >= 0.90,
              "per_report": per_report}
    out = Path(args.out) if args.out else Path(args.gold).parent / "c1_eval.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="WITHHELD/honest-FAIL 清偿编排器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="端到端：扫描→生成→执行→升级")
    run.add_argument("--audit", default=str(DEFAULT_AUDIT))
    run.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    run.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    run.add_argument("--out", default=str(DEFAULT_OUT))
    run.add_argument("--runs", default=str(DEFAULT_RUNS))
    run.add_argument("--limit-reports", type=int, default=20)
    run.add_argument("--seed", type=int, default=34573)
    run.add_argument("--timeout", type=int, default=600)
    run.add_argument("--apply", action="store_true", help="升级写回能力台账原路径")
    ev = sub.add_parser("eval-c1", help="判据行级 precision/recall 对金标准")
    ev.add_argument("--gold", required=True)
    ev.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "eval-c1":
        return cmd_eval_c1(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
