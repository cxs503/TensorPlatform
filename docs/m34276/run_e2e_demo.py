#!/usr/bin/env python3
"""m34276 · 端到端演示：完整升账路径（WITHHELD→REAL + 篡改回滚 + 再升账）。

用临时台账（不污染真台账）演示机制在真实工作树里的完整行为：
1. 登记 WITHHELD 能力 + 验证节点产物（判据全 PASS）
2. 三件套齐备 → 升账 REAL（auto_promotion 字段写入 + 审计日志）
3. 篡改工件 → sha256 不匹配 → 回滚 WITHHELD（审计日志）
4. 修复工件 → 再升账 REAL（幂等/可重入）
5. 独立复核门：同节点拒绝 / 异节点确认 / 复核判据 FAIL 拒绝

所有数字程序化注入，零手抄。产物：docs/m34276/e2e_demo_results.json
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.capability_ledger_auto.evidence import (  # noqa: E402
    EvidenceChain,
    check_artifact_sha256,
    register_artifacts,
)
from tools.capability_ledger_auto.promoter import AutoPromoter  # noqa: E402

TMP = ROOT / "docs" / "m34276" / "e2e_tmp"
LEDGER = TMP / "artifacts" / "capability_ledger" / "capability_ledger.json"
SLUG = "demo.cap.e2e"
results: dict = {}


def _setup():
    if TMP.exists():
        shutil.rmtree(TMP)
    LEDGER.parent.mkdir(parents=True)
    LEDGER.write_text(json.dumps({
        "schema_version": "2.0",
        "capabilities": [
            {"id": SLUG, "domain": "测试", "claimed_level": "WITHHELD", "evidence": []},
            {"id": "demo.cap.real", "domain": "测试", "claimed_level": "REAL",
             "evidence": [{"report_id": 1, "as_of": "2026-01-01T00:00:00Z",
                           "stance": "supports_real", "asserted_level": "REAL",
                           "quote_match": "x", "note": "既有 REAL"}],
             "reconciled_level": "REAL", "divergence": "OK"},
        ],
        "auto_promotion": {},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    ev = TMP / "docs" / "m_e2e" / "evidence" / SLUG
    art = ev / "artifacts"
    art.mkdir(parents=True)
    for i in range(3):
        (art / f"artifact_{i}.json").write_text(json.dumps({"i": i, "v": i * 2.0}),
                                                 encoding="utf-8")
    (ev / "report.json").write_text(json.dumps({
        "report_id": "e2e-demo", "mission_id": 34276, "capability_slug": SLUG,
        "origin_node_id": "node-origin",
        "verdicts": [
            {"id": f"C{j+1}", "criterion": f"判据 {j+1}", "status": "PASS",
             "value": "1.0", "limit": "<2.0"} for j in range(3)
        ],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return ev / "report.json", art


def _chain(report: Path, art: Path, review: str | None = "node-review",
           origin: str | None = "node-origin") -> EvidenceChain:
    return EvidenceChain(
        capability_slug=SLUG,
        verdict_report_path=str(report.relative_to(TMP)),
        artifact_sha256_list=register_artifacts(art),
        review_node_id=review, origin_node_id=origin,
    )


def main() -> int:
    report, art = _setup()
    promoter = AutoPromoter(LEDGER)

    # 1) 初始状态
    results["step1_initial"] = {"level": promoter.current_level(SLUG)}

    # 2) 三件套齐备 → 升账
    chain = _chain(report, art)
    d2 = promoter.promote(SLUG, chain, node_id="node-op")
    results["step2_promote"] = {
        "ok": d2.ok, "action": d2.action,
        "previous_state": d2.previous_state, "new_state": d2.new_state,
        "level_after": promoter.current_level(SLUG),
        "auto_promotion_state": json.loads(LEDGER.read_text(encoding="utf-8"))
                                  ["auto_promotion"][SLUG]["state"],
    }

    # 3) 篡改工件 → 回滚
    (art / "artifact_1.json").write_text('{"i": 1, "v": 999.0}', encoding="utf-8")
    g = check_artifact_sha256(art, chain.artifact_sha256_list)
    d3 = promoter.rollback(SLUG, "工件篡改（sha256 不匹配）", node_id="node-audit",
                           artifacts_dir=art, chain=chain)
    results["step3_tamper_rollback"] = {
        "gate_ok": g.ok, "gate_problems": g.detail.get("problems"),
        "rollback_ok": d3.ok, "new_state": d3.new_state,
        "level_after": promoter.current_level(SLUG),
    }

    # 4) 修复工件 → 再升账
    (art / "artifact_1.json").write_text(json.dumps({"i": 1, "v": 2.0}), encoding="utf-8")
    chain4 = _chain(report, art)  # 重新登记 sha256
    d4 = promoter.promote(SLUG, chain4, node_id="node-op")
    results["step4_repromote"] = {
        "ok": d4.ok, "action": d4.action,
        "previous_state": d4.previous_state, "new_state": d4.new_state,
        "level_after": promoter.current_level(SLUG),
    }

    # 5) 独立复核门矩阵（先回滚出 PROMOTED，再逐门测试）
    promoter.rollback(SLUG, "测试回滚（复核门矩阵前置）", node_id="node-audit")
    d5a = promoter.promote(SLUG, _chain(report, art, review="node-origin"), node_id="node-op")
    results["step5_review_same_node"] = {"ok": d5a.ok, "action": d5a.action,
                                         "reason": d5a.reason[:80]}
    d5b = promoter.promote(SLUG, _chain(report, art), node_id="node-op")
    results["step5_review_diff_node"] = {"ok": d5b.ok, "action": d5b.action,
                                         "new_state": d5b.new_state}
    promoter.rollback(SLUG, "测试回滚（复核判据 FAIL 前置）", node_id="node-audit")
    d5c = promoter.promote(SLUG, _chain(report, art), node_id="node-op",
                           review_verdicts=[{"id": "R1", "status": "FAIL",
                                             "criterion": "复核判据", "value": "9",
                                             "limit": "2"}])
    results["step5_review_verdicts_fail"] = {"ok": d5c.ok, "action": d5c.action,
                                             "reason": d5c.reason[:80]}
    # 收尾：异节点 + 复核判据 PASS → 最终 PROMOTED
    d5d = promoter.promote(SLUG, _chain(report, art), node_id="node-op",
                           review_verdicts=[{"id": "R1", "status": "PASS",
                                             "criterion": "复核判据", "value": "1",
                                             "limit": "2"}])
    results["step5_review_pass_final"] = {"ok": d5d.ok, "action": d5d.action,
                                          "new_state": d5d.new_state,
                                          "level_after": promoter.current_level(SLUG)}

    # 6) 审计日志
    results["audit_log"] = promoter.audit_history()

    # 7) 向后兼容
    doc = json.loads(LEDGER.read_text(encoding="utf-8"))
    real_entry = next(c for c in doc["capabilities"] if c["id"] == "demo.cap.real")
    results["backward_compat"] = {
        "existing_real_level": promoter.current_level("demo.cap.real"),
        "existing_real_evidence_count": len(real_entry["evidence"]),
        "existing_real_in_auto_promotion": "demo.cap.real" in doc["auto_promotion"],
    }

    out = ROOT / "docs" / "m34276" / "e2e_demo_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "audit_log"},
                     ensure_ascii=False, indent=1))
    print(f"\naudit_log entries: {len(results['audit_log'])}")
    print(f"results written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
