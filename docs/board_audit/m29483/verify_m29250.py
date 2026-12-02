#!/usr/bin/env python3
"""m29250 (FEAT-AGENT-HARNESS) 交差审计独立复核 —— board-audit m29483 自建。

独立复算被审单的核心声明（不复用被审脚本代码，纯 SQL 第二实现路径）：
  C1 四环时间线：m28940(failed) → NKL 3516 / KB 3362 → 26 注入行 → cited_count
  C2 回路时延：write_to_inject / inject_to_cite（真实时刻相减）
  C3 基准裁判：tensor_benchmark_cases 对 anchor_slug='FEAT-AGENT-HARNESS' 是否有 ref/tolerance 行
  C4 报告六段：tensor_reports id=26612 六段标题齐全
  C5 生产钩子活性：快照(15:40:57)之后是否仍有新引用（生产侧回路是否活着）
  C6 复现命令：recompute_timeline.sql 只读性 + 快照值复现

用法: python3 docs/board_audit/m29483/verify_m29250.py
输出: docs/board_audit/m29483/verify_output.json
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

DB = "tensorplatform"
OUT = Path(__file__).resolve().parent


def sql(query: str) -> list[list[str]]:
    r = subprocess.run(
        ["su", "postgres", "-c", f'psql -d {DB} -t -A -F "\\x01" -c "{query}"'],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:400])
    return [ln.split("\x01") for ln in r.stdout.strip().splitlines() if ln.strip()]


def one(q: str) -> str:
    rows = sql(q)
    return rows[0][0] if rows and rows[0] else ""


def main() -> None:
    out: dict = {}

    # C1 四环时间线
    out["c1_timeline"] = {
        "m28940": one("SELECT status || '|' || finished_at FROM tensor_dev_missions WHERE id=28940"),
        "nkl_3516": one("SELECT entry_id || '|' || mission_id || '|' || registered_at "
                        "FROM negative_knowledge_ledger WHERE id=3516"),
        "kb_3362": one("SELECT kb_key || '|' || created_at FROM knowledge_base WHERE id=3362"),
        "inj_rows": int(one("SELECT count(*) FROM knowledge_injections WHERE kb_key='negk:loop:28940'")),
        "first_injected_at": one("SELECT min(injected_at) FROM knowledge_injections WHERE kb_key='negk:loop:28940'"),
        "cited_count_now": int(one("SELECT cited_count FROM knowledge_base WHERE id=3362")),
        "cited_rows_now": int(one("SELECT count(*) FROM knowledge_injections "
                                   "WHERE kb_key='negk:loop:28940' AND citation_count>0")),
    }

    # C2 回路时延（独立相减）
    out["c2_latency_s"] = {
        "write_to_inject": float(one(
            "SELECT extract(epoch from (min(injected_at)::timestamptz) - "
            "(SELECT registered_at FROM negative_knowledge_ledger WHERE id=3516)) "
            "FROM knowledge_injections WHERE kb_key='negk:loop:28940'")),
        "inject_to_first_cite": float(one(
            "SELECT extract(epoch from (min(cited_at)::timestamptz) - min(injected_at)::timestamptz) "
            "FROM knowledge_injections WHERE kb_key='negk:loop:28940' AND cited_at IS NOT NULL")),
    }

    # C3 基准裁判
    out["c3_benchmark_judge"] = {
        "registered_rows": int(one(
            "SELECT count(*) FROM tensor_benchmark_cases WHERE anchor_slug='FEAT-AGENT-HARNESS'")),
        "table_total_rows": int(one("SELECT count(*) FROM tensor_benchmark_cases")),
    }

    # C4 报告六段（逐段计数，避免多行 markdown 被行式 helper 截断）
    secs = []
    for ch in "①②③④⑤⑥":
        n = int(one(f"SELECT count(*) FROM tensor_reports WHERE id=26612 "
                    f"AND markdown LIKE '%## {ch}%'"))
        if n:
            secs.append(ch)
    out["c4_report_six_sections"] = {
        "report_id": 26612,
        "sections_found": secs,
        "all_six": len(secs) == 6,
    }

    # C5 生产钩子活性（快照 15:40:57 之后的新引用）
    out["c5_live_after_snapshot"] = {
        "citations_after_154057": [
            r[0] for r in sql(
                "SELECT cited_at FROM knowledge_injections WHERE kb_key='negk:loop:28940' "
                "AND cited_at > '2026-12-02T15:40:57+00:00' ORDER BY cited_at")],
    }

    # C6 复现命令只读性 + 快照值
    sqlf = Path("/root/tp-agent/work/m29250/docs/m29250/recompute_timeline.sql").read_text()
    out["c6_repro"] = {
        "write_stmts": len(re.findall(r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP)", sqlf, re.M | re.I)),
        "select_stmts": len(re.findall(r"^\s*SELECT", sqlf, re.M | re.I)),
        "snapshot_write_to_inject_s": float(one(
            "SELECT extract(epoch from (min(injected_at)::timestamptz) - "
            "(SELECT registered_at FROM negative_knowledge_ledger WHERE id=3516)) "
            "FROM knowledge_injections WHERE kb_key='negk:loop:28940'")),
    }

    (OUT / "verify_output.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
