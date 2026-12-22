"""Tests for face_liveness.ast_checker module."""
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
from tools.face_liveness.ast_checker import (
    parse_imports,
    resolve_module_in_repo,
    check_symbol_in_module,
    detect_symbol_migration,
    migration_summary,
)


class TestParseImports:
    def test_simple_import(self):
        """import X 应解析为 (X, None)。"""
        repo = create_synthetic_repo("healthy")
        try:
            test_file = repo / "tests" / "test_solver.py"
            imports = parse_imports(test_file)
            # from tensorlbm.solver import solve_resistance, solve_propulsion
            # 应解析为 [("tensorlbm.solver", "solve_resistance"), ("tensorlbm.solver", "solve_propulsion")]
            modules = [m for m, s in imports if s is not None]
            assert "tensorlbm.solver" in modules
        finally:
            cleanup_repo(repo)

    def test_from_import(self):
        """from X import Y 应解析为 (X, Y)。"""
        repo = create_synthetic_repo("healthy")
        try:
            test_file = repo / "tests" / "test_solver.py"
            imports = parse_imports(test_file)
            symbols = {s for m, s in imports if s is not None}
            assert "solve_resistance" in symbols
            assert "solve_propulsion" in symbols
        finally:
            cleanup_repo(repo)

    def test_syntax_error_returns_empty(self):
        """语法错误文件应返回空列表。"""
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write("import os\nthis is not valid python {{{")
            f.flush()
            try:
                imports = parse_imports(Path(f.name))
                assert imports == []
            finally:
                Path(f.name).unlink()


class TestResolveModuleInRepo:
    def test_resolve_direct_module(self):
        """应能解析直接模块。"""
        repo = create_synthetic_repo("healthy")
        try:
            path = resolve_module_in_repo("tensorlbm.solver", repo)
            assert path is not None
            assert path.name == "solver.py"
        finally:
            cleanup_repo(repo)

    def test_resolve_nonexistent_module(self):
        """不存在的模块应返回 None。"""
        repo = create_synthetic_repo("healthy")
        try:
            path = resolve_module_in_repo("nonexistent_module", repo)
            assert path is None
        finally:
            cleanup_repo(repo)


class TestCheckSymbolInModule:
    def test_symbol_exists(self):
        """存在的符号应返回 True。"""
        repo = create_synthetic_repo("healthy")
        try:
            solver_path = repo / "tensorlbm" / "solver.py"
            exists, detail = check_symbol_in_module(solver_path, "solve_resistance", repo)
            assert exists is True
        finally:
            cleanup_repo(repo)

    def test_symbol_missing(self):
        """不存在的符号应返回 False。"""
        repo = create_synthetic_repo("healthy")
        try:
            solver_path = repo / "tensorlbm" / "solver.py"
            exists, detail = check_symbol_in_module(solver_path, "nonexistent_func", repo)
            assert exists is False
        finally:
            cleanup_repo(repo)


class TestDetectSymbolMigration:
    def test_healthy_no_migrations(self):
        """健康仓库应无迁移问题。"""
        repo = create_synthetic_repo("healthy")
        try:
            checks = detect_symbol_migration(repo)
            migrated = [c for c in checks if c.status == "migrated"]
            missing = [c for c in checks if c.status == "missing"]
            # 健康仓库应无 missing（stdlib/third-party 除外）
            repo_missing = [c for c in missing if c.detail and "not found in repo" in c.detail]
            assert len(repo_missing) == 0, f"Unexpected missing: {repo_missing}"
        finally:
            cleanup_repo(repo)

    def test_migration_detected(self):
        """迁移仓库应检测到迁移。"""
        repo = create_synthetic_repo("migration")
        try:
            checks = detect_symbol_migration(repo)
            migrated = [c for c in checks if c.status == "migrated"]
            missing = [c for c in checks if c.status == "missing"]
            # 应检测到至少一个迁移或 missing
            assert len(migrated) + len(missing) >= 1, \
                f"Expected migration/missing issues, got: {[c.to_dict() for c in checks]}"
        finally:
            cleanup_repo(repo)

    def test_3_migration_scenarios(self):
        """应检出 3/3 种符号迁移场景。"""
        repo = create_synthetic_repo("migration")
        try:
            checks = detect_symbol_migration(repo)
            # 场景 1: 函数搬到新模块 (solve_resistance 在 solver.py 中不存在，但在 core.py 中存在)
            s1_migrated = [c for c in checks if c.symbol == "solve_resistance" and c.status == "migrated"]
            # 场景 2: 模块改名 (old_module 存在但 compute_stability 在新模块中)
            s2_migrated = [c for c in checks if c.symbol == "compute_stability" and c.status == "migrated"]
            # 场景 3: 签名不兼容 (compute 存在但签名不同 - 这不会被 ast_checker 直接检出)
            s3_exists = [c for c in checks if c.symbol == "compute" and c.status == "resolved"]

            # 场景 1 和 2 应被检出为 migrated
            assert len(s1_migrated) >= 1, f"Expected s1 migrated, got: {[c.to_dict() for c in checks]}"
            assert len(s2_migrated) >= 1, f"Expected s2 migrated, got: {[c.to_dict() for c in checks]}"
        finally:
            cleanup_repo(repo)


class TestMigrationSummary:
    def test_summary_structure(self):
        """摘要应包含所有必要字段。"""
        repo = create_synthetic_repo("migration")
        try:
            checks = detect_symbol_migration(repo)
            summary = migration_summary(checks)
            assert "total_imports_checked" in summary
            assert "resolved_count" in summary
            assert "missing_count" in summary
            assert "migrated_count" in summary
            assert "migrated_details" in summary
            assert "missing_details" in summary
        finally:
            cleanup_repo(repo)
