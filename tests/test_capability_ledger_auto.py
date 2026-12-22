"""capability_ledger_auto 回归测试（验收判据 a–f 全覆盖）。

覆盖：
* (a) auto_promotion 字段写入 {capability_slug, promotion_timestamp, evidence_chain}
* (b) 端到端：WITHHELD→REAL 翻绿 + 证据链完整
* (c) 防篡改：工件 sha256 不匹配 → 回滚 WITHHELD
* (d) 独立复核：复核节点独立复跑判据通过 → 确认；不通过 → 拒绝；同节点 → 拒绝
* (e) 审计日志：每次升账/回滚/拒绝记录 timestamp, node_id, reason, evidence_chain_path
* (f) 向后兼容：既有 REAL 能力不受影响
* 判据门：verdicts 存在非 PASS → 拒绝（不改状态）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.capability_ledger_auto.evidence import (  # noqa: E402
    EvidenceChain,
    check_artifact_sha256,
    check_independent_review,
    check_verdicts,
    register_artifacts,
)
from tools.capability_ledger_auto.promoter import (  # noqa: E402
    STATE_PROMOTED,
    STATE_ROLLED_BACK,
    AutoPromoter,
)


# ────────────────────────────────────────── 夹具
def _make_ledger(tmp_path: Path) -> Path:
    """合成台账：一个 WITHHELD 能力（待升账）+ 一个既有 REAL 能力（向后兼容对照）。"""
    ledger = {
        "schema_version": "2.0",
        "capabilities": [
            {"id": "demo.cap.withheld", "domain": "测试", "claimed_level": "WITHHELD",
             "evidence": [], "note": "待升账"},
            {"id": "demo.cap.real", "domain": "测试", "claimed_level": "REAL",
             "evidence": [{"report_id": 1, "as_of": "2026-01-01T00:00:00Z",
                           "stance": "supports_real", "asserted_level": "REAL",
                           "quote_match": "x", "note": "既有 REAL"}],
             "reconciled_level": "REAL", "divergence": "OK", "note": "既有 REAL"},
        ],
        "auto_promotion": {},
    }
    p = tmp_path / "artifacts" / "capability_ledger" / "capability_ledger.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def _make_evidence(tmp_path: Path, slug: str = "demo.cap.withheld",
                   all_pass: bool = True, n_artifacts: int = 2) -> tuple[Path, Path]:
    """合成验证节点产物：report.json（verdicts）+ artifacts/（n_artifacts 个文件）。"""
    ev = tmp_path / "docs" / "m_test" / "evidence" / slug
    art = ev / "artifacts"
    art.mkdir(parents=True, exist_ok=True)
    for i in range(n_artifacts):
        (art / f"artifact_{i}.json").write_text(
            json.dumps({"i": i, "value": i * 1.5}), encoding="utf-8")
    verdicts = [
        {"id": f"C{j+1}", "criterion": f"判据 {j+1}",
         "status": "PASS" if (all_pass or j < 1) else "FAIL",
         "value": "1.0", "limit": "<2.0"}
        for j in range(3)
    ]
    report = {
        "report_id": f"test-{slug}", "mission_id": 99999,
        "capability_slug": slug, "origin_node_id": "node-origin",
        "verdicts": verdicts,
    }
    (ev / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    return ev / "report.json", art


def _chain(tmp_path: Path, slug: str = "demo.cap.withheld",
           review_node: str | None = "node-review",
           origin_node: str | None = "node-origin") -> EvidenceChain:
    report = tmp_path / "docs" / "m_test" / "evidence" / slug / "report.json"
    art = report.parent / "artifacts"
    return EvidenceChain(
        capability_slug=slug,
        verdict_report_path=str(report.relative_to(tmp_path)),
        artifact_sha256_list=register_artifacts(art),
        review_node_id=review_node,
        origin_node_id=origin_node,
    )


# ────────────────────────────────────────── (a)+(b) 升账
def test_promote_writes_auto_promotion_field(tmp_path):
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    dec = promoter.promote("demo.cap.withheld", chain, node_id="node-op")

    assert dec.ok and dec.action == "promote"
    assert dec.previous_state == "WITHHELD" and dec.new_state == "REAL"
    # (a) auto_promotion 字段
    doc = json.loads(ledger_p.read_text(encoding="utf-8"))
    rec = doc["auto_promotion"]["demo.cap.withheld"]
    assert rec["capability_slug"] == "demo.cap.withheld"
    assert rec["promotion_timestamp"]
    assert rec["evidence_chain"]["capability_slug"] == "demo.cap.withheld"
    assert rec["evidence_chain"]["artifact_sha256_list"]
    assert rec["evidence_chain"]["review_node_id"] == "node-review"
    assert rec["state"] == STATE_PROMOTED
    # 台账行翻绿
    entry = next(c for c in doc["capabilities"] if c["id"] == "demo.cap.withheld")
    assert entry["reconciled_level"] == "REAL"
    assert entry["evidence"][-1]["asserted_level"] == "REAL"
    assert promoter.current_level("demo.cap.withheld") == "REAL"


def test_promote_e2e_flip_and_idempotent(tmp_path):
    """(b) 端到端：WITHHELD→REAL 翻绿；重复升账幂等 no-op。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    d1 = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert d1.ok and d1.new_state == "REAL"
    # 幂等：再升一次 → no-op，状态不变
    d2 = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert d2.ok and d2.previous_state == "REAL" and d2.new_state == "REAL"
    assert promoter.current_level("demo.cap.withheld") == "REAL"


# ────────────────────────────────────────── (c) 防篡改
def test_tamper_rollback(tmp_path):
    """(c) 修改 artifacts/ 任一文件 → sha256 不匹配 → 回滚 WITHHELD。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    assert promoter.promote("demo.cap.withheld", chain, node_id="node-op").ok

    # 篡改：改一个工件的字节
    art = tmp_path / "docs" / "m_test" / "evidence" / "demo.cap.withheld" / "artifacts"
    (art / "artifact_0.json").write_text('{"i": 0, "value": 999.0}', encoding="utf-8")

    # 工件门复跑 → 不匹配
    g = check_artifact_sha256(art, chain.artifact_sha256_list)
    assert not g.ok and any(p.startswith("mismatch:") for p in g.detail["problems"])

    dec = promoter.rollback("demo.cap.withheld", "工件篡改（sha256 不匹配）",
                            node_id="node-audit", artifacts_dir=art, chain=chain)
    assert dec.ok and dec.new_state == "WITHHELD"
    assert promoter.current_level("demo.cap.withheld") == "WITHHELD"
    doc = json.loads(ledger_p.read_text(encoding="utf-8"))
    assert doc["auto_promotion"]["demo.cap.withheld"]["state"] == STATE_ROLLED_BACK
    # 回滚后不可再直接升账（必须先修复工件并重新登记）
    d = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert not d.ok  # 工件门仍不匹配


def test_tamper_detect_missing_and_unregistered(tmp_path):
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path, n_artifacts=2)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    assert promoter.promote("demo.cap.withheld", chain, node_id="node-op").ok
    art = tmp_path / "docs" / "m_test" / "evidence" / "demo.cap.withheld" / "artifacts"
    # 删一个
    (art / "artifact_1.json").unlink()
    g = check_artifact_sha256(art, chain.artifact_sha256_list)
    assert any(p.startswith("missing:") for p in g.detail["problems"])
    # 新增未登记
    (art / "artifact_new.json").write_text("{}", encoding="utf-8")
    g = check_artifact_sha256(art, chain.artifact_sha256_list)
    assert any(p.startswith("unregistered:") for p in g.detail["problems"])


# ────────────────────────────────────────── (d) 独立复核
def test_review_same_node_rejected(tmp_path):
    """复核节点 = 原节点 → 独立性不满足 → 拒绝。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path, review_node="node-origin", origin_node="node-origin")
    dec = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert not dec.ok and dec.action == "reject"
    assert "独立性" in dec.reason
    assert promoter.current_level("demo.cap.withheld") == "WITHHELD"


def test_review_verdicts_fail_rejected(tmp_path):
    """复核节点独立复跑判据不通过 → 升账拒绝。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    review_verdicts = [
        {"id": "R1", "criterion": "复核判据 1", "status": "PASS", "value": "1", "limit": "2"},
        {"id": "R2", "criterion": "复核判据 2", "status": "FAIL", "value": "9", "limit": "2"},
    ]
    dec = promoter.promote("demo.cap.withheld", chain, review_verdicts=review_verdicts,
                           node_id="node-op")
    assert not dec.ok and "复核判据" in dec.reason
    assert promoter.current_level("demo.cap.withheld") == "WITHHELD"


def test_review_pass_confirms(tmp_path):
    """复核节点独立复跑判据全 PASS → 升账确认。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    review_verdicts = [
        {"id": "R1", "criterion": "复核判据 1", "status": "PASS", "value": "1", "limit": "2"},
    ]
    dec = promoter.promote("demo.cap.withheld", chain, review_verdicts=review_verdicts,
                           node_id="node-op")
    assert dec.ok and dec.new_state == "REAL"


def test_review_missing_rejected(tmp_path):
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path, review_node=None)
    dec = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert not dec.ok and "复核节点" in dec.reason


# ────────────────────────────────────────── 判据门
def test_verdict_gate_fail_rejected(tmp_path):
    """verdicts 存在非 PASS → 拒绝（不改状态）。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path, all_pass=False)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    dec = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert not dec.ok and dec.action == "reject"
    assert "verdict_gate" in dec.reason
    assert promoter.current_level("demo.cap.withheld") == "WITHHELD"


def test_verdict_gate_missing_verdicts(tmp_path):
    ledger_p = _make_ledger(tmp_path)
    ev = tmp_path / "docs" / "m_test" / "evidence" / "demo.cap.withheld"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "report.json").write_text(json.dumps({"verdicts": []}), encoding="utf-8")
    (ev / "artifacts").mkdir(exist_ok=True)
    (ev / "artifacts" / "a.json").write_text("{}", encoding="utf-8")
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    dec = promoter.promote("demo.cap.withheld", chain, node_id="node-op")
    assert not dec.ok and "verdicts" in dec.reason


# ────────────────────────────────────────── (e) 审计日志
def test_audit_log_records_all_actions(tmp_path):
    """(e) 每次升账/回滚/拒绝记录 timestamp, node_id, reason, evidence_chain_path。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    # 拒绝（同节点复核）
    bad = _chain(tmp_path, review_node="node-origin")
    promoter.promote("demo.cap.withheld", bad, node_id="node-op-1")
    # 升账
    promoter.promote("demo.cap.withheld", chain, node_id="node-op-2")
    # 回滚
    promoter.rollback("demo.cap.withheld", "测试回滚", node_id="node-op-3")

    rows = promoter.audit_history()
    assert len(rows) == 3
    for r in rows:
        assert r["timestamp"]
        assert r["node_id"]
        assert r["reason"]
        assert "evidence_chain_path" in r
        assert r["capability_slug"] == "demo.cap.withheld"
    assert [r["action"] for r in rows] == ["reject", "promote", "rollback"]
    # 审计日志是 JSONL 文件（append-only）
    log_p = promoter.audit_log_path
    assert log_p.is_file()
    lines = [l for l in log_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 3
    for l in lines:
        json.loads(l)  # 每行可解析


# ────────────────────────────────────────── (f) 向后兼容
def test_backward_compat_existing_real_untouched(tmp_path):
    """(f) 既有 REAL 能力不受 auto_promotion 影响。"""
    ledger_p = _make_ledger(tmp_path)
    _make_evidence(tmp_path)
    promoter = AutoPromoter(ledger_p)
    chain = _chain(tmp_path)
    promoter.promote("demo.cap.withheld", chain, node_id="node-op")

    doc = json.loads(ledger_p.read_text(encoding="utf-8"))
    real_entry = next(c for c in doc["capabilities"] if c["id"] == "demo.cap.real")
    assert real_entry["claimed_level"] == "REAL"
    assert real_entry["reconciled_level"] == "REAL"
    assert len(real_entry["evidence"]) == 1  # 未被追加证据行
    assert "demo.cap.real" not in doc["auto_promotion"]
    assert promoter.current_level("demo.cap.real") == "REAL"


def test_no_auto_promotion_field_backward_compat(tmp_path):
    """台账无 auto_promotion 字段时，current_level 退回既有对账逻辑。"""
    ledger_p = _make_ledger(tmp_path)
    doc = json.loads(ledger_p.read_text(encoding="utf-8"))
    del doc["auto_promotion"]
    ledger_p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    promoter = AutoPromoter(ledger_p)
    assert promoter.current_level("demo.cap.real") == "REAL"
    assert promoter.current_level("demo.cap.withheld") == "WITHHELD"


# ────────────────────────────────────────── 门单元
def test_check_verdicts_all_pass(tmp_path):
    _make_evidence(tmp_path)
    report = tmp_path / "docs" / "m_test" / "evidence" / "demo.cap.withheld" / "report.json"
    g = check_verdicts(report)
    assert g.ok and g.detail["n_pass"] == 3


def test_check_independent_review_matrix():
    assert check_independent_review("A", "B").ok
    assert not check_independent_review("A", "A").ok
    assert not check_independent_review(None, "B").ok
    assert not check_independent_review("A", "B", [{"status": "FAIL"}]).ok
    assert check_independent_review("A", "B", [{"status": "PASS"}]).ok


def test_register_artifacts_empty_dir_rejected(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    with pytest.raises(Exception):
        register_artifacts(d)
