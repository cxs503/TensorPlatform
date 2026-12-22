"""清偿编排器 pytest 套件（合成夹具，零领域语义）。

覆盖：
* 扫描器：审计 WITHHELD 条目、报告误差表 FAIL/PASS 行、非判据行（记录/—）排除；
* 生成器：C2 阈值逐字符继承（含全角记号）、C3 负控+收敛 100%、C4 去重 Jaccard；
* 执行器：白名单拦截、探针契约解析、deferred 如实记账；
* 升级器：SQLite 台账、C5 双 SQL 双算一致、孤儿=0、honest-FAIL 不升级、
  能力台账 WITHHELD→REAL 证据链。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.cure_orchestrator import criteria, scanner, generator, executor, upgrader  # noqa: E402

# ── 合成夹具（合成域名：synth.* / qty_*） ────────────────────────────────────
AUDIT_JSON = {
    "capabilities": [
        {"id": "synth.calc", "claimed_level": "REAL", "graded_level": "WITHHELD",
         "divergence": "OVERCLAIM"},
        {"id": "synth.render", "claimed_level": "REAL", "graded_level": "REAL",
         "divergence": "OK"},
        {"id": "synth.store", "claimed_level": "STUB", "graded_level": "MOCK",
         "divergence": "OVERCLAIM"},
    ]
}

REPORT_MD = """## 3. 计算结果

| 量 | 参考值 ref | 实测 got | 相对误差 | 判据 | 结果 |
|---|---|---|---|---|---|
| qty_alpha (分数 of H) | 0.5 | 0.525083 | 5.017% | ≤5% | **FAIL** |
| qty_beta (漂移) | 0.0 | 0.025 | ref=0 → 绝对带 | \\|drift\\|≤0.05 | PASS |
| qty_gamma | ≤0.005（单侧上界） | 1.4604 | 292.1× 上界 | ≤0.005 | **FAIL** |
| qty_valid | true | True | — | true | PASS |
| qty_aux（辅助，非门） | 0.055 | 0.071 | 29.5% | — | 记录 |

## 附：参数表（无判决列，不是误差表）

| 参数 | 值 |
|---|---|
| H | 16.0 |
"""


# ── 扫描器 ───────────────────────────────────────────────────────────────────
def test_scan_audit_withheld_only():
    rows = scanner.scan_audit(AUDIT_JSON)
    assert [r.source_id for r in rows] == ["synth.calc"]
    r = rows[0]
    assert r.threshold_verbatim == "REAL" and r.direction == "ge"
    assert r.verdict == "WITHHELD" and r.measured == "synth.calc.evidence_level"


def test_scan_report_finds_criterion_rows():
    rows = scanner.scan_report(123, REPORT_MD, scenario_key="synth-case")
    verdicts = {(r.row_index, r.verdict) for r in rows}
    # FAIL 行与 PASS 行都识别；记录行与参数表排除
    assert any(v == "FAIL" for _, v in verdicts)
    assert any(v == "PASS" for _, v in verdicts)
    assert all("qty_aux" not in r.measured for r in rows)
    assert all(r.scenario_key == "synth-case" for r in rows)


def test_scan_report_threshold_verbatim():
    rows = scanner.scan_report(123, REPORT_MD)
    th = {r.threshold_verbatim for r in rows}
    assert "≤5%" in th
    assert "≤0.005" in th  # 判据列逐字符保留（参考值列的修饰语不并入阈值）


def test_scan_report_direction_parsing():
    rows = scanner.scan_report(123, REPORT_MD)
    dirs = {r.threshold_verbatim: r.direction for r in rows}
    assert dirs["≤5%"] == "le"
    assert dirs["≤0.005"] == "le"


def test_parse_direction_tokens():
    assert criteria.parse_direction("≥0.15 m") == "ge"
    assert criteria.parse_direction("±0.5") == "band"
    assert criteria.parse_direction("[0.1, 0.2]") == "band"
    assert criteria.parse_direction("==true") == "eq"
    assert criteria.parse_direction("0.5") == "none"


# ── 生成器 ───────────────────────────────────────────────────────────────────
def _rows_from_fixtures():
    return scanner.scan_audit(AUDIT_JSON) + scanner.scan_report(123, REPORT_MD)


def test_generate_c2_verbatim_inheritance():
    gen = generator.generate_tasks(_rows_from_fixtures())
    assert gen["stats"]["c2_violations"] == 0
    for t in gen["tasks"]:
        assert t.c2_inherited_verbatim is True
        src = t.source_refs[0]
        # 阈值与源行逐字符一致
        assert t.threshold_verbatim in REPORT_MD or t.threshold_verbatim == "REAL"


def test_generate_c3_negative_control_and_convergence():
    gen = generator.generate_tasks(_rows_from_fixtures())
    assert gen["stats"]["c3_coverage"] == 1.0
    for t in gen["tasks"]:
        assert len(t.negative_controls) >= 1
        assert len(t.convergence_criteria) >= 1
        # 收敛判据里含继承阈值原样复用（不降标）
        assert any(c["threshold_verbatim"] == t.threshold_verbatim
                   for c in t.convergence_criteria)


def test_generate_c4_dedup_against_corpus():
    corpus = ["capability_withheld synth.calc synth.calc.evidence_level REAL"]
    gen = generator.generate_tasks(_rows_from_fixtures(), corpus)
    # 与语料几乎相同的任务必须被标记为重复
    assert gen["stats"]["c4_dedup_violation_rate"] > 0
    gen2 = generator.generate_tasks(_rows_from_fixtures(),
                                    ["完全无关的语料条目：花园浇水调度算法"])
    assert gen2["stats"]["c4_dedup_violation_rate"] == 0.0


def test_generate_skips_pass_rows():
    gen = generator.generate_tasks(_rows_from_fixtures())
    subjects = [t.subject for t in gen["tasks"]]
    assert all("qty_beta" not in s and "qty_valid" not in s for s in subjects)
    assert gen["stats"]["pass_rows_registered"] >= 2


# ── 执行器 ───────────────────────────────────────────────────────────────────
def test_executor_rejects_non_allowlisted_command(tmp_path):
    rows = _rows_from_fixtures()
    gen = generator.generate_tasks(rows)
    task = gen["tasks"][0]
    task.command = ["rm", "-rf", "/"]
    ev = executor.execute_task(task, str(ROOT), str(tmp_path))
    assert ev["status"] == "deferred"
    assert ev["reason"].startswith("command_not_allowed")


def test_executor_runs_probe_contract(tmp_path):
    rows = _rows_from_fixtures()
    gen = generator.generate_tasks(rows)
    task = gen["tasks"][0]
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import json\n"
        "print(json.dumps({'checks': ["
        "{'name':'m','kind':'main','passed':True,'detail':'ok'},"
        "{'name':'nc','kind':'negative','passed':True,'detail':'ok'},"
        "{'name':'cv','kind':'convergence','passed':True,'detail':'ok'}]}))\n")
    task.command = ["python3", str(probe)]
    ev = executor.execute_task(task, str(ROOT), str(tmp_path))
    assert ev["status"] == "executed" and ev["passed"] is True
    assert len(ev["checks"]) == 3
    assert (tmp_path / f"{task.task_id}.json").exists()


def test_executor_deferred_without_command(tmp_path):
    rows = _rows_from_fixtures()
    gen = generator.generate_tasks(rows)
    task = next(t for t in gen["tasks"] if t.command is None)
    ev = executor.execute_task(task, str(ROOT), str(tmp_path))
    assert ev["status"] == "deferred" and ev["passed"] is None
    assert ev["reason"] == "no_runnable_command"


# ── 升级器 ───────────────────────────────────────────────────────────────────
def _evidence(task, main=True, negative=True, convergence=True):
    checks = [
        {"name": "m1", "kind": "main", "passed": main, "detail": "ok"},
        {"name": "nc1", "kind": "negative", "passed": negative, "detail": "ok"},
        {"name": "cv1", "kind": "convergence", "passed": convergence, "detail": "ok"},
    ]
    return {"task_id": task.task_id, "status": "executed", "passed": all(
        [main, negative, convergence]), "checks": checks, "evidence_sha256": "deadbeef"}


def test_upgrader_dual_sql_and_orphans(tmp_path):
    rows = _rows_from_fixtures()
    gen = generator.generate_tasks(rows)
    tasks = gen["tasks"][:4]
    evidences = [_evidence(t) for t in tasks]
    db = str(tmp_path / "cure.sqlite3")
    stats = upgrader.build_cure_ledger(tasks, evidences, db)
    assert stats["entries"] == len(tasks)
    c5 = upgrader.dual_sql_check(db)
    assert c5["sql1_upgraded_total"] == c5["sql2_derived_total"]
    assert c5["rel_diff"] <= 0.01
    assert c5["orphans_no_main_check"] == 0
    assert c5["orphans_no_provenance"] == 0
    assert c5["pass"] is True


def test_upgrader_honest_fail_not_upgraded(tmp_path):
    rows = _rows_from_fixtures()
    gen = generator.generate_tasks(rows)
    task = gen["tasks"][0]
    ev = _evidence(task, main=False)  # 主判据失败
    ev["passed"] = False
    db = str(tmp_path / "cure.sqlite3")
    upgrader.build_cure_ledger([task], [ev], db)
    c5 = upgrader.dual_sql_check(db)
    assert c5["sql1_upgraded_total"] == 0
    con = sqlite3.connect(db)
    status = con.execute("SELECT status FROM cure_entries").fetchone()[0]
    con.close()
    assert status == "honest_fail"


def test_upgrader_capability_ledger_with_evidence_chain(tmp_path):
    ledger = {"schema_version": 1, "capabilities": [
        {"id": "synth.calc", "claimed_level": "WITHHELD", "evidence": []}]}
    lp = tmp_path / "ledger.json"
    lp.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
    rows = scanner.scan_audit(AUDIT_JSON)
    gen = generator.generate_tasks(rows)
    task = gen["tasks"][0]
    ev = _evidence(task)
    ev["evidence_path"] = str(tmp_path / "ev.json")
    res = upgrader.apply_upgrades(str(lp), [task], [ev], str(tmp_path / "out"))
    upgraded = json.loads((tmp_path / "out" / "capability_ledger_upgraded.json")
                          .read_text(encoding="utf-8"))
    cap = upgraded["capabilities"][0]
    assert cap["claimed_level"] == "REAL"
    assert cap["evidence"][-1]["report_id"] == f"cure:{task.task_id}"
    assert cap["evidence"][-1]["asserted_level"] == "REAL"
    assert any(e["action"] == "upgrade" for e in res["events"])
    assert res["c5"]["pass"] is True


def test_upgrader_noop_when_already_real(tmp_path):
    """台账已自述 REAL：不重复升级，但清偿证据必须入链（自述→有证据支撑）。"""
    ledger = {"schema_version": 1, "capabilities": [
        {"id": "synth.calc", "claimed_level": "REAL", "evidence": []}]}
    lp = tmp_path / "ledger.json"
    lp.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
    rows = scanner.scan_audit(AUDIT_JSON)
    gen = generator.generate_tasks(rows)
    task = gen["tasks"][0]
    ev = _evidence(task)
    res = upgrader.apply_upgrades(str(lp), [task], [ev], str(tmp_path / "out"))
    assert any(e["action"] == "evidence_backed_claim" for e in res["events"])
    upgraded = json.loads((tmp_path / "out" / "capability_ledger_upgraded.json")
                          .read_text(encoding="utf-8"))
    cap = upgraded["capabilities"][0]
    assert cap["claimed_level"] == "REAL"
    assert cap["evidence"][-1]["report_id"] == f"cure:{task.task_id}"
