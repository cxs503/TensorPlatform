"""
能力台账自动对账门 —— 扫描→判决→落盘→一致性校验（零领域语义）
=================================================================
本模块实现「能力台账自动对账门」：
1. 扫描：读 config/capabilities.json 注册表 + 报告元数据快照
2. 推导：按 signals/thresholds/matching 规则自动判决等级
3. 落盘：输出 artifacts/capability_ledger/auto_reconcile.json
4. 一致性校验：与人工审计（capability_ledger.json）比对，计算一致率

机器验收判据：一致率 ≥ 0.9
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# 添加 tools 到路径
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from capability_ledger import engine as _engine  # noqa: E402


# ── 常量 ──────────────────────────────────────────────────────────────
EVIDENCE_LEVELS = ("REAL", "MOCK", "STUB", "WITHHELD", "NOT_SUPPORTED")
LEVEL_RANK = {"NOT_SUPPORTED": 0, "STUB": 1, "MOCK": 2, "WITHHELD": 3, "REAL": 4}

# 人工审计台账路径（单一真值）
MANUAL_LEDGER_PATH = _REPO_ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"
# 自动对账输出路径
AUTO_RECONCILE_PATH = _REPO_ROOT / "artifacts" / "capability_ledger" / "auto_reconcile.json"
# 报告语料库路径
CORPUS_PATH = _REPO_ROOT / "tests" / "fixtures" / "capability_ledger" / "reports_corpus.json"
# 平台报告索引路径（自动生成）
PLATFORM_INDEX_PATH = _REPO_ROOT / "artifacts" / "capability_ledger" / "platform_reports_index.json"


# ── 加载人工审计台账 ──────────────────────────────────────────────────
def load_manual_ledger() -> dict[str, str]:
    """加载人工审计台账，返回 {capability_id: reconciled_level}。"""
    if not MANUAL_LEDGER_PATH.exists():
        return {}
    with open(MANUAL_LEDGER_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    manual: dict[str, str] = {}
    for cap in data.get("capabilities", []):
        cap_id = cap.get("id", "")
        # 取最新证据的 asserted_level，若无证据则取 claimed_level
        evidence = cap.get("evidence", [])
        if evidence:
            sorted_ev = sorted(
                evidence,
                key=lambda e: str(e.get("as_of", "")),
                reverse=True,
            )
            manual[cap_id] = sorted_ev[0].get("asserted_level", cap.get("claimed_level", "WITHHELD"))
        else:
            manual[cap_id] = cap.get("claimed_level", "WITHHELD")
    return manual


# ── 生成平台报告索引 ──────────────────────────────────────────────────
def generate_platform_index() -> dict:
    """从 reports_corpus.json 生成 platform_reports_index.json。"""
    if not CORPUS_PATH.exists():
        return {"schema_version": "platform-reports-index/1.0", "records": [], "warnings": ["语料库缺失"]}
    
    with open(CORPUS_PATH, "r", encoding="utf-8") as f:
        corpus = json.load(f)
    
    records = []
    
    # 处理在线报告
    for rid, rec in corpus.get("reports", {}).items():
        if rid.isdigit():
            records.append({
                "id": int(rid),
                "scenario_key": rec.get("title", ""),
                "tags": [rec.get("title", "")],
                "title": rec.get("title", ""),
                "summary": rec.get("markdown", "")[:500],
                "created_at": rec.get("created_at", ""),
                "mission_id": rec.get("mission_id"),
            })
    
    # 处理仓内文档
    for rid, rec in corpus.get("docs", {}).items():
        if rid.startswith("doc:"):
            doc_path = rid[4:]  # 去掉 "doc:" 前缀
            records.append({
                "id": rid,
                "scenario_key": doc_path,
                "tags": [doc_path],
                "title": rec.get("title", doc_path),
                "summary": rec.get("markdown", "")[:500],
                "created_at": rec.get("created_at", ""),
                "mission_id": None,
            })
    
    index = {
        "schema_version": "platform-reports-index/1.0",
        "generated_at": _engine.now_iso(),
        "as_of": _engine.now_iso(),
        "records": records,
        "source_path": str(CORPUS_PATH),
        "missing": False,
        "warnings": [],
    }
    
    # 落盘
    PLATFORM_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PLATFORM_INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    
    return index


# ── 自动对账引擎 ──────────────────────────────────────────────────────
def auto_reconcile(cfg_path: str | Path | None = None, root: str | Path | None = None) -> dict[str, Any]:
    """执行自动对账，返回 {capability_id: {grade, confidence, reason}}。"""
    root_p = _engine.repo_root(root)
    cfg = _engine.load_config(path=cfg_path, root=root_p)
    registry = _engine.load_registry(cfg, root_p)
    
    # 使用生成的平台报告索引
    snapshot = _engine.load_snapshot(cfg, root_p)
    if snapshot.get("missing"):
        # 如果索引缺失，先生成
        generate_platform_index()
        snapshot = _engine.load_snapshot(cfg, root_p)
    
    records = snapshot.get("records", [])
    auto_result: dict[str, dict[str, Any]] = {}
    
    for reg_entry in registry.get("capabilities", []):
        cap_id = reg_entry["capability_id"]
        
        # 推导等级
        derived = _engine.derive_capability(reg_entry, records, cfg)
        # 注意：derive_capability 返回的 grade 在 "evidence" 字段中
        grade = derived.get("evidence", derived.get("registry_level", "WITHHELD"))
        grade_source = derived.get("grade_source", "unknown")
        reason = derived.get("reason", "")
        
        # 计算置信度：基于证据数量和判决确定性
        evidence_count = derived.get("evidence_count", 0)
        if grade_source == "registry_initial":
            confidence = 0.5  # 无证据，仅靠注册表初值
        elif grade_source == "weak_evidence_only":
            confidence = 0.6  # 弱证据，置信度中等
        elif grade_source == "evidence":
            confidence = min(0.95, 0.7 + evidence_count * 0.05)  # 强证据，置信度高
        elif grade_source == "evidence_veto":
            confidence = 0.85  # 证据否决，置信度较高
        else:
            confidence = 0.5
        
        auto_result[cap_id] = {
            "grade": grade,
            "confidence": round(confidence, 2),
            "grade_source": grade_source,
            "evidence_count": evidence_count,
            "reason": reason,
        }
    
    return auto_result


# ── 一致性校验 ────────────────────────────────────────────────────────
def calculate_consistency(manual: dict[str, str], auto: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """计算自动对账与人工审计的一致性。"""
    total = 0
    matched = 0
    mismatches: list[dict[str, Any]] = []
    
    all_ids = set(manual.keys()) | set(auto.keys())
    
    for cap_id in sorted(all_ids):
        total += 1
        manual_level = manual.get(cap_id)
        auto_level = auto.get(cap_id, {}).get("grade")
        
        if manual_level is None or auto_level is None:
            # 一方缺失，记为不一致
            mismatches.append({
                "capability_id": cap_id,
                "manual_level": manual_level,
                "auto_level": auto_level,
                "reason": "一方缺失",
            })
            continue
        
        if manual_level == auto_level:
            matched += 1
        else:
            mismatches.append({
                "capability_id": cap_id,
                "manual_level": manual_level,
                "auto_level": auto_level,
                "reason": f"等级分歧：人工={manual_level}, 自动={auto_level}",
            })
    
    consistency_rate = matched / total if total > 0 else 0.0
    
    return {
        "total_capabilities": total,
        "matched": matched,
        "mismatches": len(mismatches),
        "consistency_rate": round(consistency_rate, 4),
        "mismatches_detail": mismatches,
        "acceptance_pass": consistency_rate >= 0.9,
    }


# ── 主流程 ────────────────────────────────────────────────────────────
def main(cfg_path: str | Path | None = None, root: str | Path | None = None) -> dict[str, Any]:
    """执行完整对账流程：扫描→判决→落盘→一致性校验。"""
    root_p = _engine.repo_root(root)
    
    # 1. 加载人工审计台账
    manual = load_manual_ledger()
    
    # 2. 生成平台报告索引（如果缺失）
    generate_platform_index()
    
    # 3. 执行自动对账
    auto = auto_reconcile(cfg_path=cfg_path, root=root_p)
    
    # 4. 计算一致性
    consistency = calculate_consistency(manual, auto)
    
    # 5. 构建输出
    output = {
        "schema_version": "auto-reconcile/1.0",
        "as_of": _engine.now_iso(),
        "manual_ledger_path": str(MANUAL_LEDGER_PATH),
        "auto_ledger_path": str(AUTO_RECONCILE_PATH),
        "consistency": consistency,
        "capabilities": {
            cap_id: {
                "grade": auto[cap_id]["grade"],
                "confidence": auto[cap_id]["confidence"],
                "grade_source": auto[cap_id]["grade_source"],
                "evidence_count": auto[cap_id]["evidence_count"],
                "reason": auto[cap_id]["reason"],
                "manual_level": manual.get(cap_id),
                "match": manual.get(cap_id) == auto[cap_id]["grade"],
            }
            for cap_id in sorted(auto.keys())
        },
    }
    
    # 6. 落盘
    AUTO_RECONCILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(AUTO_RECONCILE_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    return output


if __name__ == "__main__":
    result = main()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    
    # 打印一致性结果
    consistency = result["consistency"]
    print(f"\n=== 一致性校验 ===")
    print(f"总能力数: {consistency['total_capabilities']}")
    print(f"匹配数: {consistency['matched']}")
    print(f"分歧数: {consistency['mismatches']}")
    print(f"一致率: {consistency['consistency_rate']:.2%}")
    print(f"验收通过: {'是' if consistency['acceptance_pass'] else '否'}")
    
    if consistency["mismatches_detail"]:
        print(f"\n=== 分歧详情 ===")
        for m in consistency["mismatches_detail"]:
            print(f"  {m['capability_id']}: 人工={m['manual_level']}, 自动={m['auto_level']} ({m['reason']})")
    
    # 退出码：一致率 < 0.9 则非 0
    sys.exit(0 if consistency["acceptance_pass"] else 1)
