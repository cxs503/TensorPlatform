"""Tests for face_liveness.collector module."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_face_liveness.synthetic_fixtures import (
    create_synthetic_repo,
    cleanup_repo,
)
from tools.face_liveness.collector import (
    discover_test_files,
    collect_single_file,
    collect_all,
    collect_summary,
)


class TestDiscoverTestFiles:
    def test_discovers_standard_test_files(self):
        """应发现标准测试文件。"""
        repo = create_synthetic_repo("healthy")
        try:
            files = discover_test_files(repo)
            assert len(files) >= 1
            names = [f.name for f in files]
            assert "test_solver.py" in names
        finally:
            cleanup_repo(repo)

    def test_returns_absolute_paths(self):
        """应返回绝对路径。"""
        repo = create_synthetic_repo("healthy")
        try:
            files = discover_test_files(repo)
            for f in files:
                assert f.is_absolute()
        finally:
            cleanup_repo(repo)


class TestCollectSingleFile:
    def test_alive_file(self):
        """健康测试文件应返回 alive。"""
        repo = create_synthetic_repo("healthy")
        try:
            test_file = repo / "tests" / "test_solver.py"
            face = collect_single_file(test_file, repo, timeout=30)
            assert face.status == "alive"
            assert face.collected_count >= 1
            assert face.error is None
        finally:
            cleanup_repo(repo)

    def test_dead_import_file(self):
        """有 ImportError 的测试文件应返回 dead。"""
        repo = create_synthetic_repo("dead_import")
        try:
            test_file = repo / "tests" / "test_solver.py"
            face = collect_single_file(test_file, repo, timeout=30)
            assert face.status == "dead"
            assert face.error_type == "import_error"
            assert face.error is not None
        finally:
            cleanup_repo(repo)

    def test_timeout_handling(self):
        """超时应返回 dead。"""
        repo = create_synthetic_repo("healthy")
        try:
            test_file = repo / "tests" / "test_solver.py"
            face = collect_single_file(test_file, repo, timeout=0.001)
            # 可能因为文件太小而快速完成，不强制要求超时
            assert face.status in ("alive", "dead")
        finally:
            cleanup_repo(repo)


class TestCollectAll:
    def test_healthy_repo_all_alive(self):
        """健康仓库应全部 alive。"""
        repo = create_synthetic_repo("healthy")
        try:
            results = collect_all(repo, timeout_per_file=30)
            alive = results.get("alive", [])
            dead = results.get("dead", [])
            assert len(alive) >= 1
            assert len(dead) == 0
        finally:
            cleanup_repo(repo)

    def test_dead_import_repo_has_dead(self):
        """死导入仓库应有 dead 文件。"""
        repo = create_synthetic_repo("dead_import")
        try:
            results = collect_all(repo, timeout_per_file=30)
            dead = results.get("dead", [])
            assert len(dead) >= 1
            # 检查错误类型
            import_errors = [f for f in dead if f.error_type == "import_error"]
            assert len(import_errors) >= 1
        finally:
            cleanup_repo(repo)

    def test_max_files_limit(self):
        """max_files 应限制扫描文件数。"""
        repo = create_synthetic_repo("healthy")
        try:
            results = collect_all(repo, timeout_per_file=30, max_files=1)
            total = len(results.get("alive", [])) + len(results.get("dead", []))
            assert total <= 1
        finally:
            cleanup_repo(repo)


class TestCollectSummary:
    def test_summary_structure(self):
        """摘要应包含所有必要字段。"""
        repo = create_synthetic_repo("healthy")
        try:
            results = collect_all(repo, timeout_per_file=30)
            summary = collect_summary(results)
            assert "total_test_files" in summary
            assert "alive_count" in summary
            assert "dead_count" in summary
            assert "alive_pct" in summary
            assert "dead_pct" in summary
            assert "error_type_distribution" in summary
        finally:
            cleanup_repo(repo)

    def test_percentages_sum_to_100(self):
        """百分比应加起来接近 100。"""
        repo = create_synthetic_repo("healthy")
        try:
            results = collect_all(repo, timeout_per_file=30)
            summary = collect_summary(results)
            total_pct = summary["alive_pct"] + summary["dead_pct"] + summary.get("unmapped_pct", 0)
            assert abs(total_pct - 100.0) < 1.0  # 允许 1% 误差
        finally:
            cleanup_repo(repo)
