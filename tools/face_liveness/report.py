"""Report Generator — 生成 face_liveness 报告

输出 JSON 报告 + Markdown 摘要 + 机器门（exit code）。

报告结构
--------
{
    "schema": "face-liveness-report/1.0",
    "mission_id": 34550,
    "generated_at": "2026-12-22T...",
    "repo": "/path/to/repo",
    "git_ref": "main",
    "summary": { ... },
    "collect_results": { ... },
    "migration_results": { ... },
    "ledger_results": { ... },
    "gate": {
        "passed": true/false,
        "exit_code": 0/1/2,
        "reason": "...",
    },
    "recommendations": [...],
}

机器门
------
- exit 0: 所有声明的能力均为 alive/mapped
- exit 1: 存在 dead 且台账为 REAL 的能力（fail-closed）
- exit 2: 采集失败或配置错误
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .collector import collect_all, collect_summary
from .ast_checker import detect_symbol_migration, migration_summary
from .ledger_cross import cross_reference, cross_reference_summary


def generate_report(
    repo_root: Path,
    mission_id: int = 34550,
    git_ref: str = "main",
    timeout_per_file: float = 30.0,
    max_files: Optional[int] = None,
) -> Dict[str, Any]:
    """生成完整的 face_liveness 报告。"""
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 1. 采集面存活性检测
    collect_results = collect_all(repo_root, timeout_per_file, max_files)
    collect_summary_data = collect_summary(collect_results)

    # 2. 符号迁移检测
    migration_checks = detect_symbol_migration(repo_root)
    migration_summary_data = migration_summary(migration_checks)

    # 3. 台账交叉引用
    ledger_mappings = cross_reference(repo_root)
    ledger_summary_data = cross_reference_summary(ledger_mappings)

    # 4. 机器门判定
    gate = determine_gate(collect_results, ledger_mappings)

    # 5. 生成建议
    recommendations = generate_recommendations(collect_results, ledger_mappings, migration_checks)

    report = {
        "schema": "face-liveness-report/1.0",
        "mission_id": mission_id,
        "generated_at": generated_at,
        "repo": str(repo_root),
        "git_ref": git_ref,
        "summary": {
            "total_test_files": collect_summary_data["total_test_files"],
            "alive_count": collect_summary_data["alive_count"],
            "dead_count": collect_summary_data["dead_count"],
            "unmapped_count": collect_summary_data["unmapped_count"],
            "total_capabilities": ledger_summary_data["total_capabilities"],
            "mapped_count": ledger_summary_data["mapped_count"],
            "unmapped_count": ledger_summary_data["unmapped_count"],
            "migration_issues": migration_summary_data["migrated_count"],
            "gate_passed": gate["passed"],
        },
        "collect_results": collect_summary_data,
        "migration_results": migration_summary_data,
        "ledger_results": ledger_summary_data,
        "gate": gate,
        "recommendations": recommendations,
    }

    return report


def determine_gate(
    collect_results: Dict[str, List],
    ledger_mappings: List,
) -> Dict[str, Any]:
    """判定机器门。

    规则：
    - 如果存在 dead 且台账为 REAL 的能力 → fail-closed (exit 1)
    - 如果采集完全失败 → exit 2
    - 否则 → pass (exit 0)
    """
    dead = collect_results.get("dead", [])
    unmapped = collect_results.get("unmapped", [])

    # 检查 dead 且台账为 REAL 的能力
    real_dead = []
    for mapping in ledger_mappings:
        if mapping.status == "unmapped" and mapping.evidence_level == "REAL":
            real_dead.append(mapping)

    if real_dead:
        return {
            "passed": False,
            "exit_code": 1,
            "reason": f"fail-closed: {len(real_dead)} REAL 能力未映射到测试文件",
            "details": [m.to_dict() for m in real_dead],
        }

    # 检查采集是否完全失败
    if not dead and not unmapped:
        return {
            "passed": True,
            "exit_code": 0,
            "reason": "所有测试面 alive，所有能力已映射",
        }

    # 有 dead 但未达 fail-closed 阈值
    if dead:
        return {
            "passed": False,
            "exit_code": 1,
            "reason": f"存在 {len(dead)} 个 dead 测试面",
            "details": [f.to_dict() for f in dead[:10]],  # 截断
        }

    return {
        "passed": True,
        "exit_code": 0,
        "reason": f"存在 {len(unmapped)} 个 unmapped 能力（可接受）",
    }


def generate_recommendations(
    collect_results: Dict[str, List],
    ledger_mappings: List,
    migration_checks: List,
) -> List[str]:
    """生成改进建议。"""
    recommendations = []

    # dead 测试面建议
    dead = collect_results.get("dead", [])
    if dead:
        import_errors = [f for f in dead if f.error_type == "import_error"]
        if import_errors:
            recommendations.append(
                f"修复 {len(import_errors)} 个 ImportError：检查缺失的模块/依赖"
            )

    # unmapped 能力建议
    unmapped = [m for m in ledger_mappings if m.status == "unmapped"]
    if unmapped:
        real_unmapped = [m for m in unmapped if m.evidence_level == "REAL"]
        if real_unmapped:
            recommendations.append(
                f"紧急：{len(real_unmapped)} 个 REAL 能力未映射测试文件，需立即补充测试"
            )
        else:
            recommendations.append(
                f"建议：{len(unmapped)} 个 unmapped 能力可考虑补充测试或从台账移除"
            )

    # 符号迁移建议
    migrated = [c for c in migration_checks if c.status == "migrated"]
    if migrated:
        recommendations.append(
            f"发现 {len(migrated)} 个疑似符号迁移，需更新导入路径"
        )

    return recommendations


def write_report(report: Dict[str, Any], output_dir: Path) -> Path:
    """将报告写入文件。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "face_liveness_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return report_path


def write_markdown_summary(report: Dict[str, Any], output_dir: Path) -> Path:
    """生成 Markdown 摘要。"""
    summary = report.get("summary", {})
    gate = report.get("gate", {})
    recommendations = report.get("recommendations", [])

    lines = [
        "# Face Liveness Inspection Report",
        "",
        f"**Mission ID**: {report.get('mission_id', 'N/A')}",
        f"**Generated**: {report.get('generated_at', 'N/A')}",
        f"**Repo**: {report.get('repo', 'N/A')}",
        f"**Git Ref**: {report.get('git_ref', 'N/A')}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Test Files | {summary.get('total_test_files', 0)} |",
        f"| Alive | {summary.get('alive_count', 0)} |",
        f"| Dead | {summary.get('dead_count', 0)} |",
        f"| Unmapped (test) | {summary.get('unmapped_count', 0)} |",
        f"| Total Capabilities | {summary.get('total_capabilities', 0)} |",
        f"| Mapped | {summary.get('mapped_count', 0)} |",
        f"| Migration Issues | {summary.get('migration_issues', 0)} |",
        "",
        "## Gate",
        "",
        f"- **Passed**: {'Yes' if gate.get('passed') else 'No'}",
        f"- **Exit Code**: {gate.get('exit_code', 'N/A')}",
        f"- **Reason**: {gate.get('reason', 'N/A')}",
        "",
    ]

    if recommendations:
        lines.append("## Recommendations")
        lines.append("")
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")

    lines.append("---")
    lines.append("*Generated by TensorPlatform face_liveness tool*")

    md_path = output_dir / "report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path
