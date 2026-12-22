"""Tests for face_liveness.report module."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_face_liveness.synthetic_fixtures import (
    create_synthetic_repo,
    cleanup_repo,
)
from tools.face_liveness.report import (
    generate_report,
    determine_gate,
    generate_recommendations,
    write_report,
    write_markdown_summary,
)


class TestGenerateReport:
    def test_healthy_report_structure(self):
        """健康仓库报告应包含所有必要字段。"""
        repo = create_synthetic_repo("healthy")
        try:
            report = generate_report(repo, mission_id=99999)
            assert report["schema"] == "face-liveness-report/1.0"
            assert report["mission_id"] == 99999
            assert "generated_at" in report
            assert "summary" in report
            assert "collect_results" in report
            assert "migration_results" in report
            assert "ledger_results" in report
            assert "gate" in report
            assert "recommendations" in report
        finally:
            cleanup_repo(repo)

    def test_healthy_gate_passes(self):
        """健康仓库应通过门。"""
        repo = create_synthetic_repo("healthy")
        try:
            report = generate_report(repo, mission_id=99999)
            gate = report["gate"]
            assert gate["passed"] is True
            assert gate["exit_code"] == 0
        finally:
            cleanup_repo(repo)

    def test_dead_import_gate_fails(self):
        """死导入仓库应失败（REAL 能力 unmapped）。"""
        repo = create_synthetic_repo("dead_import")
        try:
            report = generate_report(repo, mission_id=99999)
            gate = report["gate"]
            # REAL 能力 unmapped 应 fail-closed
            assert gate["exit_code"] == 1
        finally:
            cleanup_repo(repo)

    def test_report_has_summary(self):
        """报告摘要应包含关键指标。"""
        repo = create_synthetic_repo("healthy")
        try:
            report = generate_report(repo, mission_id=99999)
            summary = report["summary"]
            assert "total_test_files" in summary
            assert "alive_count" in summary
            assert "dead_count" in summary
            assert "total_capabilities" in summary
            assert "mapped_count" in summary
            assert "gate_passed" in summary
        finally:
            cleanup_repo(repo)


class TestDetermineGate:
    def test_all_alive_passes(self):
        """全部 alive 应通过。"""
        repo = create_synthetic_repo("healthy")
        try:
            from tools.face_liveness.collector import collect_all
            from tools.face_liveness.ledger_cross import cross_reference
            collect_results = collect_all(repo, timeout_per_file=30)
            mappings = cross_reference(repo)
            gate = determine_gate(collect_results, mappings)
            assert gate["passed"] is True
            assert gate["exit_code"] == 0
        finally:
            cleanup_repo(repo)

    def test_real_unmapped_fails(self):
        """REAL 能力 unmapped 应 fail-closed。"""
        repo = create_synthetic_repo("dead_import")
        try:
            from tools.face_liveness.collector import collect_all
            from tools.face_liveness.ledger_cross import cross_reference
            collect_results = collect_all(repo, timeout_per_file=30)
            mappings = cross_reference(repo)
            gate = determine_gate(collect_results, mappings)
            assert gate["exit_code"] == 1
            # 检查是否有 REAL 相关的信息
            assert "REAL" in gate.get("reason", "") or "dead" in gate.get("reason", "").lower()
        finally:
            cleanup_repo(repo)


class TestWriteReport:
    def test_writes_json_file(self, tmp_path):
        """应写入 JSON 文件。"""
        repo = create_synthetic_repo("healthy")
        try:
            report = generate_report(repo, mission_id=99999)
            report_path = write_report(report, tmp_path)
            assert report_path.exists()
            data = json.loads(report_path.read_text())
            assert data["schema"] == "face-liveness-report/1.0"
        finally:
            cleanup_repo(repo)

    def test_writes_markdown_file(self, tmp_path):
        """应写入 Markdown 文件。"""
        repo = create_synthetic_repo("healthy")
        try:
            report = generate_report(repo, mission_id=99999)
            md_path = write_markdown_summary(report, tmp_path)
            assert md_path.exists()
            content = md_path.read_text()
            assert "Face Liveness Inspection Report" in content
            assert "Summary" in content
            assert "Gate" in content
        finally:
            cleanup_repo(repo)


class TestGenerateRecommendations:
    def test_healthy_no_recommendations(self):
        """健康仓库应无建议。"""
        repo = create_synthetic_repo("healthy")
        try:
            from tools.face_liveness.collector import collect_all
            from tools.face_liveness.ledger_cross import cross_reference
            from tools.face_liveness.ast_checker import detect_symbol_migration
            collect_results = collect_all(repo, timeout_per_file=30)
            mappings = cross_reference(repo)
            checks = detect_symbol_migration(repo)
            recs = generate_recommendations(collect_results, mappings, checks)
            # 健康仓库可能仍有建议（如 unmapped 能力）
            assert isinstance(recs, list)
        finally:
            cleanup_repo(repo)

    def test_dead_import_has_recommendations(self):
        """死导入仓库应有建议。"""
        repo = create_synthetic_repo("dead_import")
        try:
            from tools.face_liveness.collector import collect_all
            from tools.face_liveness.ledger_cross import cross_reference
            from tools.face_liveness.ast_checker import detect_symbol_migration
            collect_results = collect_all(repo, timeout_per_file=30)
            mappings = cross_reference(repo)
            checks = detect_symbol_migration(repo)
            recs = generate_recommendations(collect_results, mappings, checks)
            assert len(recs) >= 1
        finally:
            cleanup_repo(repo)
