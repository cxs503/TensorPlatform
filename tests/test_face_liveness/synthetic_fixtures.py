"""Synthetic Fixtures for Face Liveness Tests

提供合成测试仓库，用于：
1. 负控测试：注入 3 种符号迁移场景
2. 健康仓测试：0 误报
3. 事故重放：模拟修复前/后的状态

场景
----
S1: 函数搬到新模块 (symbol_migration)
    - 原模块: tensorlbm.solver 中有 solve_resistance
    - 新模块: tensorlbm.core 中有 solve_resistance
    - 测试文件: from tensorlbm.solver import solve_resistance (broken)

S2: 模块改名 (module_rename)
    - 原模块: tensorlbm.old_module
    - 新模块: tensorlbm.new_module
    - 测试文件: from tensorlbm.old_module import something (broken)

S3: 签名不兼容 (signature_incompatible)
    - 原模块: tensorlbm.api 中有 compute(x, y, z)
    - 新模块: tensorlbm.api 中有 compute(x) (参数减少)
    - 测试文件: from tensorlbm.api import compute (import 成功但签名不兼容)

H1: 健康仓 (healthy)
    - 所有导入都可解析
    - 所有测试文件都可采集
    - 所有能力都已映射
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List


def create_synthetic_repo(
    scenario: str = "healthy",
    base_dir: str | Path | None = None,
) -> Path:
    """创建合成测试仓库。

    参数
    ----
    scenario: "healthy" | "migration" | "dead_import" | "mixed"
    base_dir: 临时目录根（默认：系统临时目录）

    返回
    ----
    仓库根路径
    """
    # 使用 /tmp/face_liveness_xxx 作为基础目录，避免 pyproject.toml 干扰
    if base_dir is None:
        base_dir = Path(tempfile.mkdtemp(prefix="face_liveness_"))
    else:
        base_dir = Path(base_dir)
    
    # 在 base_dir 下创建子目录，避免 pyproject.toml 在父目录干扰
    repo_root = base_dir / "synthetic_repo"
    repo_root.mkdir(parents=True, exist_ok=True)

    if scenario == "healthy":
        _create_healthy_repo(repo_root)
    elif scenario == "migration":
        _create_migration_repo(repo_root)
    elif scenario == "dead_import":
        _create_dead_import_repo(repo_root)
    elif scenario == "mixed":
        _create_mixed_repo(repo_root)
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    # 创建 pytest.ini 确保配置隔离
    pytest_ini = repo_root / "pytest.ini"
    pytest_ini.write_text("[pytest]\ntestpaths = tests\n", encoding="utf-8")

    return repo_root


def _create_healthy_repo(repo_root: Path) -> None:
    """创建健康仓库：所有导入可解析，所有测试可采集。"""
    # 创建包结构
    pkg = repo_root / "tensorlbm"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("# tensorlbm\n", encoding="utf-8")

    # 创建 solver 模块
    solver = pkg / "solver.py"
    solver.write_text("""
def solve_resistance(hull, water):
    return 1.0

def solve_propulsion(hull, prop):
    return 2.0
""", encoding="utf-8")

    # 创建测试文件
    tests = repo_root / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("# tests\n", encoding="utf-8")

    test_solver = tests / "test_solver.py"
    test_solver.write_text("""
from tensorlbm.solver import solve_resistance, solve_propulsion

def test_solve_resistance():
    assert solve_resistance(None, None) == 1.0

def test_solve_propulsion():
    assert solve_propulsion(None, None) == 2.0
""", encoding="utf-8")

    # 创建 capabilities.json
    config = repo_root / "config"
    config.mkdir()
    (config / "capabilities.json").write_text(json.dumps({
        "schema_version": "1.0",
        "capabilities": [
            {
                "capability_id": "calc.resistance",
                "label": "阻力计算",
                "test_patterns": ["test_solver"],
                "code_patterns": ["solve_resistance"],
                "initial_level": "WITHHELD",
            },
            {
                "capability_id": "calc.propulsion",
                "label": "推进计算",
                "test_patterns": ["test_solver"],
                "code_patterns": ["solve_propulsion"],
                "initial_level": "WITHHELD",
            },
        ],
    }, indent=2), encoding="utf-8")


def _create_migration_repo(repo_root: Path) -> None:
    """创建符号迁移仓库：3 种迁移场景。"""
    # 创建包结构
    pkg = repo_root / "tensorlbm"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("# tensorlbm\n", encoding="utf-8")

    # S1: 函数搬到新模块
    # 原模块（空壳）
    old_solver = pkg / "solver.py"
    old_solver.write_text("# solver.py - moved to core\n", encoding="utf-8")

    # 新模块（实际实现）
    core = pkg / "core.py"
    core.write_text("""
def solve_resistance(hull, water):
    return 1.0

def solve_propulsion(hull, prop):
    return 2.0
""", encoding="utf-8")

    # S2: 模块改名
    old_module = pkg / "old_module.py"
    old_module.write_text("# old_module.py - renamed to new_module\n", encoding="utf-8")

    new_module = pkg / "new_module.py"
    new_module.write_text("""
def compute_stability(hull):
    return 3.0
""", encoding="utf-8")

    # S3: 签名不兼容
    api = pkg / "api.py"
    api.write_text("""
def compute(x):  # 原签名: compute(x, y, z)
    return x * 2
""", encoding="utf-8")

    # 创建测试文件（使用旧的导入路径）
    tests = repo_root / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("# tests\n", encoding="utf-8")

    # 测试文件 1: 使用旧模块路径（S1）
    test_solver = tests / "test_solver.py"
    test_solver.write_text("""
from tensorlbm.solver import solve_resistance, solve_propulsion

def test_solve_resistance():
    assert solve_resistance(None, None) == 1.0
""", encoding="utf-8")

    # 测试文件 2: 使用旧模块名（S2）
    test_old = tests / "test_old_module.py"
    test_old.write_text("""
from tensorlbm.old_module import compute_stability

def test_compute_stability():
    assert compute_stability(None) == 3.0
""", encoding="utf-8")

    # 测试文件 3: 使用旧签名（S3）
    test_api = tests / "test_api.py"
    test_api.write_text("""
from tensorlbm.api import compute

def test_compute():
    # 原调用: compute(x, y, z)
    # 新签名: compute(x)
    result = compute(5)
    assert result == 10
""", encoding="utf-8")

    # 创建 capabilities.json
    config = repo_root / "config"
    config.mkdir()
    (config / "capabilities.json").write_text(json.dumps({
        "schema_version": "1.0",
        "capabilities": [
            {
                "capability_id": "calc.resistance",
                "label": "阻力计算",
                "test_patterns": ["test_solver"],
                "code_patterns": ["solve_resistance"],
                "initial_level": "WITHHELD",
            },
            {
                "capability_id": "calc.stability",
                "label": "稳性计算",
                "test_patterns": ["test_old_module"],
                "code_patterns": ["compute_stability"],
                "initial_level": "WITHHELD",
            },
        ],
    }, indent=2), encoding="utf-8")


def _create_dead_import_repo(repo_root: Path) -> None:
    """创建 ImportError 仓库：模拟修复前的状态。"""
    # 创建包结构（缺少依赖）
    pkg = repo_root / "tensorlbm"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("# tensorlbm\n", encoding="utf-8")

    # solver 模块引用不存在的依赖
    solver = pkg / "solver.py"
    solver.write_text("""
import nonexistent_module  # 这个模块不存在

def solve_resistance(hull, water):
    return 1.0
""", encoding="utf-8")

    # 创建测试文件
    tests = repo_root / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("# tests\n", encoding="utf-8")

    test_solver = tests / "test_solver.py"
    test_solver.write_text("""
from tensorlbm.solver import solve_resistance

def test_solve_resistance():
    assert solve_resistance(None, None) == 1.0
""", encoding="utf-8")

    # 创建 capabilities.json
    config = repo_root / "config"
    config.mkdir()
    (config / "capabilities.json").write_text(json.dumps({
        "schema_version": "1.0",
        "capabilities": [
            {
                "capability_id": "calc.resistance",
                "label": "阻力计算",
                "test_patterns": ["test_solver"],
                "code_patterns": ["solve_resistance"],
                "initial_level": "REAL",  # 注意：REAL 但测试 dead
            },
        ],
    }, indent=2), encoding="utf-8")


def _create_mixed_repo(repo_root: Path) -> None:
    """创建混合仓库：部分 alive，部分 dead。"""
    # 创建包结构
    pkg = repo_root / "tensorlbm"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("# tensorlbm\n", encoding="utf-8")

    # 正常模块
    solver = pkg / "solver.py"
    solver.write_text("""
def solve_resistance(hull, water):
    return 1.0
""", encoding="utf-8")

    # 有问题的模块
    broken = pkg / "broken.py"
    broken.write_text("""
import totally_missing_module

def broken_func():
    pass
""", encoding="utf-8")

    # 创建测试文件
    tests = repo_root / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("# tests\n", encoding="utf-8")

    # 正常测试
    test_solver = tests / "test_solver.py"
    test_solver.write_text("""
from tensorlbm.solver import solve_resistance

def test_solve_resistance():
    assert solve_resistance(None, None) == 1.0
""", encoding="utf-8")

    # 有问题的测试
    test_broken = tests / "test_broken.py"
    test_broken.write_text("""
from tensorlbm.broken import broken_func

def test_broken():
    broken_func()
""", encoding="utf-8")

    # 创建 capabilities.json
    config = repo_root / "config"
    config.mkdir()
    (config / "capabilities.json").write_text(json.dumps({
        "schema_version": "1.0",
        "capabilities": [
            {
                "capability_id": "calc.resistance",
                "label": "阻力计算",
                "test_patterns": ["test_solver"],
                "code_patterns": ["solve_resistance"],
                "initial_level": "WITHHELD",
            },
            {
                "capability_id": "calc.broken",
                "label": "损坏计算",
                "test_patterns": ["test_broken"],
                "code_patterns": ["broken_func"],
                "initial_level": "MOCK",
            },
        ],
    }, indent=2), encoding="utf-8")


def cleanup_repo(repo_root: Path) -> None:
    """清理合成仓库。"""
    if repo_root.exists():
        shutil.rmtree(repo_root)
