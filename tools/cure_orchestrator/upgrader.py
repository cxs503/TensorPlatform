"""升级器：验证通过后自动升级台账（WITHHELD→REAL / FAIL→PASS），附证据链。

* 能力台账：``artifacts/capability_ledger/capability_ledger.json`` 的副本上做
  claimed_level 升级并追加证据（evidence chain：探针工件 + sha256 + as_of）。
* 清偿台账：SQLite（cure_entries / evidence_checks / source_provenance），
  支持两条独立 SQL 双算（C5）与孤儿（无溯源/无主判据）复核。
* honest-FAIL 不可覆盖：验证未通过 → 记 ``honest_fail``，绝不改写原报告判决；
  升级是**后继判决**（新证据新判决），原报告原文不动。
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS cure_entries (
    entry_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    measured TEXT NOT NULL,
    threshold_verbatim TEXT NOT NULL,
    direction TEXT NOT NULL,
    from_level TEXT NOT NULL,
    to_level TEXT NOT NULL,
    status TEXT NOT NULL,            -- upgraded | honest_fail | deferred
    passed INTEGER,                  -- 1/0/NULL(deferred)
    evidence_path TEXT,
    evidence_sha256 TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence_checks (
    entry_id TEXT NOT NULL,
    check_name TEXT NOT NULL,
    check_kind TEXT NOT NULL,        -- main | negative | convergence
    passed INTEGER,
    detail TEXT,
    PRIMARY KEY (entry_id, check_name)
);
CREATE TABLE IF NOT EXISTS source_provenance (
    entry_id TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    row_index INTEGER NOT NULL,
    verdict TEXT NOT NULL,
    row_text TEXT
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _from_to(task, evidence: Dict[str, Any]) -> tuple:
    if task.kind == "capability_withheld":
        return "WITHHELD", "REAL"
    src = task.source_refs[0] if task.source_refs else {}
    return str(src.get("verdict", "FAIL")), "PASS"


def build_cure_ledger(tasks: List, evidences: List[Dict[str, Any]],
                      db_path: str) -> Dict[str, Any]:
    """任务+证据 → SQLite 清偿台账。返回统计。"""
    by_task = {e["task_id"]: e for e in evidences}
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    if Path(db_path).exists():
        Path(db_path).unlink()
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    stats = {"entries": 0, "upgraded": 0, "honest_fail": 0, "deferred": 0}
    for task in tasks:
        ev = by_task.get(task.task_id)
        entry_id = task.task_id
        passed = None if ev is None else ev.get("passed")
        status = ("upgraded" if passed else
                  "deferred" if (ev is None or ev.get("passed") is None) else "honest_fail")
        if passed is None:
            status = "deferred"
        from_level, to_level = _from_to(task, ev or {})
        con.execute(
            "INSERT INTO cure_entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (entry_id, task.task_id, task.kind, task.subject, task.measured,
             task.threshold_verbatim, task.direction, from_level, to_level,
             status, passed,
             (ev or {}).get("evidence_path"), (ev or {}).get("evidence_sha256"), _now()))
        for src in task.source_refs:
            con.execute(
                "INSERT INTO source_provenance VALUES (?,?,?,?,?,?)",
                (entry_id, src.get("source_kind"), str(src.get("source_id")),
                 int(src.get("row_index", -1)), str(src.get("verdict")),
                 src.get("row_text", "")))
        if ev:
            for c in ev.get("checks", []):
                con.execute(
                    "INSERT OR REPLACE INTO evidence_checks VALUES (?,?,?,?,?)",
                    (entry_id, str(c.get("name")), str(c.get("kind", "main")),
                     None if c.get("passed") is None else int(bool(c.get("passed"))),
                     str(c.get("detail", ""))[:500]))
        stats["entries"] += 1
        stats[status] += 1
    con.commit()
    con.close()
    return stats


def dual_sql_check(db_path: str) -> Dict[str, Any]:
    """C5：两条独立 SQL 双算升级数 + 孤儿复核。

    SQL#1（状态位路径）：cure_entries.status='upgraded' 直接计数；
    SQL#2（证据推导路径）：从 evidence_checks 推导——主判据全过 + ≥1 负控过 +
    ≥1 收敛过 + 无失败项 → 应升级数。两路差异 ≤1%。
    孤儿 = 无主判据或无溯源的条目（必须为 0）。
    """
    con = sqlite3.connect(db_path)
    sql1 = ("SELECT subject, COUNT(*) FROM cure_entries WHERE status='upgraded' GROUP BY subject")
    sql2 = ("SELECT e.subject, COUNT(*) FROM cure_entries e WHERE "
            "EXISTS(SELECT 1 FROM evidence_checks c WHERE c.entry_id=e.entry_id "
            "       AND c.check_kind='main' AND c.passed=1) "
            "AND EXISTS(SELECT 1 FROM evidence_checks c WHERE c.entry_id=e.entry_id "
            "       AND c.check_kind='negative' AND c.passed=1) "
            "AND EXISTS(SELECT 1 FROM evidence_checks c WHERE c.entry_id=e.entry_id "
            "       AND c.check_kind='convergence' AND c.passed=1) "
            "AND NOT EXISTS(SELECT 1 FROM evidence_checks c WHERE c.entry_id=e.entry_id "
            "       AND c.passed=0) "
            "AND e.passed=1 GROUP BY e.subject")
    s1 = dict(con.execute(sql1).fetchall())
    s2 = dict(con.execute(sql2).fetchall())
    subjects = sorted(set(s1) | set(s2))
    per_subject = [{"subject": s, "sql1": s1.get(s, 0), "sql2": s2.get(s, 0)} for s in subjects]
    n1, n2 = sum(s1.values()), sum(s2.values())
    rel = abs(n1 - n2) / n1 if n1 else (0.0 if n2 == 0 else 1.0)
    orphans_main = con.execute(
        "SELECT COUNT(*) FROM cure_entries e WHERE e.status IN ('upgraded','honest_fail') "
        "AND NOT EXISTS("
        "SELECT 1 FROM evidence_checks c WHERE c.entry_id=e.entry_id AND c.check_kind='main')").fetchone()[0]
    orphans_prov = con.execute(
        "SELECT COUNT(*) FROM cure_entries e WHERE NOT EXISTS("
        "SELECT 1 FROM source_provenance p WHERE p.entry_id=e.entry_id)").fetchone()[0]
    con.close()
    return {
        "sql1_upgraded_total": n1,
        "sql2_derived_total": n2,
        "rel_diff": rel,
        "per_subject": per_subject,
        "orphans_no_main_check": orphans_main,
        "orphans_no_provenance": orphans_prov,
        "pass": rel <= 0.01 and orphans_main == 0 and orphans_prov == 0,
    }


def apply_upgrades(ledger_path: str, tasks: List, evidences: List[Dict[str, Any]],
                   out_dir: str, apply_in_place: bool = False) -> Dict[str, Any]:
    """能力台账升级（WITHHELD→REAL）+ 清偿台账落库 + 升级事件流。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    by_task = {e["task_id"]: e for e in evidences}

    # 1) SQLite 清偿台账 + C5
    db_path = str(out / "cure_ledger.sqlite3")
    stats = build_cure_ledger(tasks, evidences, db_path)
    c5 = dual_sql_check(db_path)

    # 2) 能力台账升级（副本；apply_in_place=True 时写回原路径）
    with open(ledger_path, encoding="utf-8") as fh:
        ledger = json.load(fh)
    events: List[Dict[str, Any]] = []
    caps = {c["id"]: c for c in ledger.get("capabilities", [])}
    for task in tasks:
        ev = by_task.get(task.task_id)
        if task.kind != "capability_withheld" or not ev or ev.get("passed") is not True:
            continue
        cap = caps.get(task.subject)
        if cap is None:
            events.append({"task_id": task.task_id, "action": "skip_unknown_capability",
                           "subject": task.subject, "as_of": _now()})
            continue
        old = cap.get("claimed_level")
        cap.setdefault("evidence", []).append({
            "report_id": f"cure:{task.task_id}",
            "as_of": _now(),
            "stance": "supports",
            "asserted_level": "REAL",
            "quote_match": task.threshold_verbatim,
            "note": f"清偿编排器探针 {task.artifact}：主判据/负控/收敛判据全部通过"
                    f"（证据 sha256={ev.get('evidence_sha256')}）。",
        })
        if old == "REAL":
            # 台账已自述 REAL（审计判 OVERCLAIM）：清偿证据把自述变成有证据支撑的声明
            events.append({"task_id": task.task_id, "action": "evidence_backed_claim",
                           "subject": task.subject, "from": old, "to": "REAL",
                           "evidence_sha256": ev.get("evidence_sha256"), "as_of": _now()})
            continue
        cap["claimed_level"] = "REAL"
        events.append({"task_id": task.task_id, "action": "upgrade",
                       "subject": task.subject, "from": old, "to": "REAL",
                       "evidence_sha256": ev.get("evidence_sha256"), "as_of": _now()})
    upgraded_path = str(out / "capability_ledger_upgraded.json")
    with open(upgraded_path, "w", encoding="utf-8") as fh:
        json.dump(ledger, fh, ensure_ascii=False, indent=2)
    if apply_in_place:
        with open(ledger_path, "w", encoding="utf-8") as fh:
            json.dump(ledger, fh, ensure_ascii=False, indent=2)
    events_path = str(out / "upgrade_events.jsonl")
    with open(events_path, "w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    return {"ledger_stats": stats, "c5": c5, "events": events,
            "upgraded_ledger_path": upgraded_path, "events_path": events_path,
            "db_path": db_path}
