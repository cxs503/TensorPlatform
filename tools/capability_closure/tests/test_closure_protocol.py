"""NOT_SUPPORTED 关闭协议验收测试（C1-C4）。

全部用合成能力名（cap.a / cap.b / cap.c …），零领域语义：
KPI 键、测试模式、消费者集合全部由测试注入，不依赖真实台账。

覆盖：
- C1 评估覆盖：≥3 条 NOT_SUPPORTED 进入流程
- C2 判定可复现：同一条目两次评估结果一致（纯函数）
- C3 注销闭环：closed 条目 100% 带废弃理由与证据
- C4 负控：『可恢复但无消费者』→ 判定为废弃（ABANDON_NO_CONSUMER）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.capability_closure.protocol import (
    ABANDONED,
    RECOVERABLE,
    ClosureProtocol,
    assess,
    close,
    decide,
    document,
    run_closure,
    write_closure_ledger,
)


# ── 合成夹具 ─────────────────────────────────────────────────────────────
def _synthetic_ledger(*caps: dict) -> dict:
    """构造合成台账（capabilities 列表）。"""
    return {
        "schema_version": "1.0",
        "capabilities": [
            {"id": cid, "domain": "合成", "claimed_level": "NOT_SUPPORTED",
             "evidence": [], "note": f"合成条目 {cid}"}
            for cid in caps
        ],
    }


def _synthetic_cap(cid: str, **over) -> dict:
    base = {"id": cid, "domain": "合成", "claimed_level": "NOT_SUPPORTED",
            "evidence": [], "note": f"合成条目 {cid}"}
    base.update(over)
    return base


# KPI 键：形如 "kpi_cap.a"（含能力 id 子串），模拟「该能力被某 KPI 锚定」
def _kpi_for(cid: str) -> str:
    return f"kpi_{cid}"


# ── C1 评估覆盖 ───────────────────────────────────────────────────────────
def test_c1_all_not_supported_entries_enter_process():
    """C1：全部 NOT_SUPPORTED 条目（≥3）进入流程。"""
    ledger = _synthetic_ledger("cap.a", "cap.b", "cap.c")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.a")],
        test_patterns_map={"cap.a": ["test_a"], "cap.b": ["test_b"], "cap.c": ["test_c"]},
        test_files=["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"],
        consumer_refs=["depends_on:cap.a", "depends_on:cap.b", "depends_on:cap.c"],
    )
    records = proto.run(ledger)
    assert len(records) == 3, "全部 3 条 NOT_SUPPORTED 必须进入流程"
    assert all(r.status == "closed" for r in records)


def test_c1_skips_non_not_supported_entries():
    """C1：非 NOT_SUPPORTED 条目不进入流程（只处理目标）。"""
    ledger = {
        "capabilities": [
            _synthetic_cap("cap.a"),
            {"id": "cap.real", "domain": "合成", "claimed_level": "REAL",
             "evidence": [], "note": ""},
        ]
    }
    proto = ClosureProtocol(kpi_keys=[], test_patterns_map={}, test_files=[], consumer_refs=[])
    records = proto.run(ledger)
    assert [r.capability_id for r in records] == ["cap.a"]


# ── C2 判定可复现 ─────────────────────────────────────────────────────────
def test_c2_same_entry_twice_same_result():
    """C2：同一条目两次评估结果一致（纯函数确定性）。"""
    cap = _synthetic_cap("cap.a")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.a")],
        test_patterns_map={"cap.a": ["test_a"]},
        test_files=["tests/test_a.py"],
        consumer_refs=["depends_on:cap.a"],
    )
    FIXED_TS = "2026-12-22T00:00:00+00:00"
    r1 = proto.process_entry(cap, now=FIXED_TS)
    r2 = proto.process_entry(cap, now=FIXED_TS)
    assert r1.to_dict() == r2.to_dict(), "两次运行必须逐字节一致（含关闭时间戳）"
    assert r1.decision == r2.decision == RECOVERABLE


def test_c2_assess_is_pure_function():
    """C2：assess 是纯函数——同输入同输出，无副作用。"""
    a1 = assess("cap.a", kpi_keys=[_kpi_for("cap.a")], test_patterns=["test_a"],
                test_files=["tests/test_a.py"], consumer_refs=["depends_on:cap.a"])
    a2 = assess("cap.a", kpi_keys=[_kpi_for("cap.a")], test_patterns=["test_a"],
                test_files=["tests/test_a.py"], consumer_refs=["depends_on:cap.a"])
    assert a1.to_dict() == a2.to_dict()


# ── C3 注销闭环 ───────────────────────────────────────────────────────────
def test_c3_closed_entries_have_reason_and_evidence():
    """C3：closed 条目 100% 带废弃理由与证据。"""
    ledger = _synthetic_ledger("cap.a", "cap.b")
    proto = ClosureProtocol(
        kpi_keys=[],
        test_patterns_map={"cap.a": ["test_a"]},
        test_files=["tests/test_a.py"],
        consumer_refs=[],
    )
    records = proto.run(ledger)
    for r in records:
        assert r.status == "closed"
        assert r.reason, "必须带废弃理由"
        assert r.reason_code, "必须带机器可裁理由码"
        assert r.evidence, "必须带证据链"
        assert r.closed_at, "必须带关闭时间戳"


def test_c3_evidence_chain_has_sha256():
    """C3：证据链每条带 sha256（可回溯）。"""
    cap = _synthetic_cap("cap.a")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.a")],
        test_patterns_map={"cap.a": ["test_a"]},
        test_files=["tests/test_a.py"],
        consumer_refs=["depends_on:cap.a"],
    )
    r = proto.process_entry(cap)
    for ev in r.evidence:
        assert len(ev["sha256"]) == 16, "sha256 前缀必须 16 位"
        assert ev["kind"] in {"kpi_anchor", "machine_accept", "consumer"}


# ── C4 负控 ───────────────────────────────────────────────────────────────
def test_c4_recoverable_but_no_consumer_is_abandoned():
    """C4：『可恢复但无消费者』（KPI 真 + 机器可算真 + 消费者假）→ 废弃。"""
    cap = _synthetic_cap("cap.c4")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.c4")],              # Q1 真：有 KPI 锚点
        test_patterns_map={"cap.c4": ["test_c4"]},
        test_files=["tests/test_c4.py"],            # Q2 真：有机器可算验收
        consumer_refs=[],                           # Q3 假：无消费者
    )
    r = proto.process_entry(cap)
    assert r.decision == ABANDONED, "无消费者必须判废弃"
    assert r.reason_code == "ABANDON_NO_CONSUMER", "必须命中 ABANDON_NO_CONSUMER 理由码"
    # 语义校验：Q1∧Q2 真、Q3 假
    a = r.assessment
    assert a.q1_kpi_anchor and a.q2_machine_accept and not a.q3_consumer


def test_c4_recoverable_all_yes_generates_recovery():
    """C4 对照：三问全真 → 可恢复（生成恢复任务）。"""
    cap = _synthetic_cap("cap.ok")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.ok")],
        test_patterns_map={"cap.ok": ["test_ok"]},
        test_files=["tests/test_ok.py"],
        consumer_refs=["depends_on:cap.ok"],
    )
    r = proto.process_entry(cap)
    assert r.decision == RECOVERABLE
    assert r.reason_code == "RECOVERABLE_ALL_YES"


def test_c4_no_kpi_is_abandoned():
    """C4 变体：无 KPI 锚点（即使有测试和消费者）→ 废弃。"""
    cap = _synthetic_cap("cap.nokpi")
    proto = ClosureProtocol(
        kpi_keys=[],
        test_patterns_map={"cap.nokpi": ["test_nokpi"]},
        test_files=["tests/test_nokpi.py"],
        consumer_refs=["depends_on:cap.nokpi"],
    )
    r = proto.process_entry(cap)
    assert r.decision == ABANDONED
    assert r.reason_code == "ABANDON_NO_KPI"


# ── 持久化 ───────────────────────────────────────────────────────────────
def test_write_and_load_closure_ledger(tmp_path):
    """关闭台账可落盘、可回读（原子写 + 幂等）。"""
    ledger = _synthetic_ledger("cap.a", "cap.b", "cap.c")
    proto = ClosureProtocol(
        kpi_keys=[_kpi_for("cap.a")],
        test_patterns_map={"cap.a": ["test_a"], "cap.b": ["test_b"], "cap.c": ["test_c"]},
        test_files=["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"],
        consumer_refs=["depends_on:cap.a", "depends_on:cap.b", "depends_on:cap.c"],
    )
    records = proto.run(ledger)
    out = tmp_path / "closure_ledger.json"
    write_closure_ledger(records, out)
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["count"] == 3
    assert all(r["status"] == "closed" for r in data["records"])


def test_run_closure_convenience():
    """run_closure 便捷入口：一键跑完整协议。"""
    ledger = _synthetic_ledger("cap.a", "cap.b")
    records = run_closure(
        ledger,
        kpi_keys=[_kpi_for("cap.a")],
        test_patterns_map={"cap.a": ["test_a"], "cap.b": ["test_b"]},
        test_files=["tests/test_a.py", "tests/test_b.py"],
        consumer_refs=["depends_on:cap.a", "depends_on:cap.b"],
    )
    assert len(records) == 2
    assert all(r.status == "closed" for r in records)
