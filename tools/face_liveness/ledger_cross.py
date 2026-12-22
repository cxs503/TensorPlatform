"""Ledger Cross-Referencer — 能力台账与测试文件映射

将 feature_ledger / tensor_capability_deltas 中的 capability slug
与测试文件进行映射，检测 unmapped 能力。

映射规则
--------
1. 从 config/capabilities.json 读取能力定义（code_patterns, test_patterns）
2. 对每个能力，在测试文件中搜索匹配的模式
3. 如果找到匹配 → mapped
4. 如果未找到 → unmapped

输出
----
每个能力返回：
{
    "capability_id": "calc.resistance",
    "label": "阻力计算",
    "status": "mapped" | "unmapped",
    "matched_files": ["tests/test_resistance.py"],
    "matched_patterns": ["test_resistance"],
    "evidence_level": "REAL" | "MOCK" | "STUB" | "WITHHELD" | "NOT_SUPPORTED",
}
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .collector import discover_test_files


@dataclass
class CapabilityMapping:
    """单个能力的映射结果。"""
    capability_id: str
    label: str
    status: str  # mapped / unmapped
    matched_files: List[str] = field(default_factory=list)
    matched_patterns: List[str] = field(default_factory=list)
    evidence_level: Optional[str] = None
    initial_level: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "capability_id": self.capability_id,
            "label": self.label,
            "status": self.status,
            "matched_files": self.matched_files,
            "matched_patterns": self.matched_patterns,
            "evidence_level": self.evidence_level,
            "initial_level": self.initial_level,
        }


def load_capabilities_config(repo_root: Path) -> List[dict]:
    """加载能力定义配置。"""
    config_path = repo_root / "config" / "capabilities.json"
    if not config_path.exists():
        return []
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("capabilities", [])
    except (json.JSONDecodeError, OSError):
        return []


def load_feature_ledger(repo_root: Path) -> Dict[str, dict]:
    """加载 feature_ledger 数据。"""
    # 尝试多个可能的路径
    ledger_paths = [
        repo_root / "artifacts" / "capability_ledger" / "capability_ledger_v2.json",
        repo_root / "artifacts" / "capability_ledger" / "capability_ledger.json",
        repo_root / "artifacts" / "capability_audit" / "audit_results.json",
    ]
    for path in ledger_paths:
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # 提取能力条目
                caps = data.get("caps", data.get("capabilities", []))
                if caps:
                    return {c.get("cap_id", c.get("capability_id", "")): c for c in caps}
            except (json.JSONDecodeError, OSError):
                continue
    return {}


def load_capability_deltas(repo_root: Path) -> Dict[str, dict]:
    """加载 tensor_capability_deltas 数据。"""
    delta_paths = [
        repo_root / "artifacts" / "capability_deltas" / "deltas.json",
        repo_root / "artifacts" / "capability_deltas" / "capability_deltas.json",
    ]
    for path in delta_paths:
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return {d.get("capability_id", d.get("cap_id", "")): d for d in data}
                elif isinstance(data, dict):
                    return data
            except (json.JSONDecodeError, OSError):
                continue
    return {}


def match_test_patterns(
    capability: dict,
    test_files: List[Path],
) -> Tuple[List[str], List[str]]:
    """将能力的 test_patterns 与测试文件匹配。

    返回 (matched_files, matched_patterns)
    """
    test_patterns = capability.get("test_patterns", [])
    code_patterns = capability.get("code_patterns", [])
    report_patterns = capability.get("report_patterns", [])

    matched_files = []
    matched_patterns = []

    for pattern in test_patterns:
        for tf in test_files:
            rel = tf.name  # 只匹配文件名
            if pattern.lower() in rel.lower():
                matched_files.append(str(tf.relative_to(tf.parents[2] if tf.parents[1].name == "tests" else tf.parent)))
                matched_patterns.append(pattern)
                break

    # 如果 test_patterns 没匹配到，尝试 code_patterns
    if not matched_files:
        for pattern in code_patterns:
            for tf in test_files:
                rel = tf.name
                if pattern.lower() in rel.lower():
                    matched_files.append(str(tf.relative_to(tf.parents[2] if tf.parents[1].name == "tests" else tf.parent)))
                    matched_patterns.append(f"code:{pattern}")
                    break

    return matched_files, matched_patterns


def cross_reference(
    repo_root: Path,
    capabilities_config: Optional[List[dict]] = None,
    feature_ledger: Optional[Dict[str, dict]] = None,
    capability_deltas: Optional[Dict[str, dict]] = None,
) -> List[CapabilityMapping]:
    """执行能力台账与测试文件的交叉引用。

    对每个声明的能力，判定其 mapped/unmapped 状态。
    """
    if capabilities_config is None:
        capabilities_config = load_capabilities_config(repo_root)
    if feature_ledger is None:
        feature_ledger = load_feature_ledger(repo_root)
    if capability_deltas is None:
        capability_deltas = load_capability_deltas(repo_root)

    test_files = discover_test_files(repo_root)

    mappings: List[CapabilityMapping] = []

    for cap in capabilities_config:
        cap_id = cap.get("capability_id", "")
        label = cap.get("label", cap_id)
        initial_level = cap.get("initial_level", "WITHHELD")

        # 查找证据等级
        evidence_level = None
        if cap_id in feature_ledger:
            fl = feature_ledger[cap_id]
            evidence_level = fl.get("observed_level", fl.get("grade", fl.get("evidence_level")))
        elif cap_id in capability_deltas:
            cd = capability_deltas[cap_id]
            evidence_level = cd.get("observed_level", cd.get("grade", cd.get("evidence_level")))

        # 匹配测试文件
        matched_files, matched_patterns = match_test_patterns(cap, test_files)

        status = "mapped" if matched_files else "unmapped"

        mappings.append(CapabilityMapping(
            capability_id=cap_id,
            label=label,
            status=status,
            matched_files=matched_files,
            matched_patterns=matched_patterns,
            evidence_level=evidence_level,
            initial_level=initial_level,
        ))

    return mappings


def cross_reference_summary(mappings: List[CapabilityMapping]) -> dict:
    """生成交叉引用摘要。"""
    mapped = [m for m in mappings if m.status == "mapped"]
    unmapped = [m for m in mappings if m.status == "unmapped"]

    total = len(mappings)

    # 按证据等级统计
    level_counts: Dict[str, int] = {}
    for m in mappings:
        level = m.evidence_level or m.initial_level or "UNKNOWN"
        level_counts[level] = level_counts.get(level, 0) + 1

    # REAL 且 unmapped 的（fail-closed 风险）
    real_unmapped = [m for m in unmapped if m.evidence_level == "REAL"]

    return {
        "total_capabilities": total,
        "mapped_count": len(mapped),
        "unmapped_count": len(unmapped),
        "mapped_pct": round(len(mapped) / total * 100, 1) if total > 0 else 0,
        "unmapped_pct": round(len(unmapped) / total * 100, 1) if total > 0 else 0,
        "evidence_level_distribution": level_counts,
        "real_unmapped_risk": [m.to_dict() for m in real_unmapped],
        "unmapped_details": [m.to_dict() for m in unmapped],
    }
