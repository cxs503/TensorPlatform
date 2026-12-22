"""Collect-only Inspector — 采集面存活性检测

通过 pytest --collect-only -q 检测测试模块的 alive/dead 状态。

核心逻辑
--------
1. 扫描仓库中所有 test_*.py / *_test.py 文件
2. 对每个文件执行 pytest --collect-only -q
3. 解析输出判断：
   - 无 errors during collection + exit 0 → alive
   - 有 errors during collection → dead（记录错误类型）
   - 采集数量变化（与历史对比）→ unmapped 风险

输出
----
每个测试模块返回：
{
    "path": "tests/foo/test_bar.py",
    "status": "alive" | "dead" | "unmapped",
    "collected_count": 5,
    "error": null | "ImportError: No module named 'x'",
    "error_type": null | "import_error" | "syntax_error" | "collection_error",
}
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

# pytest 版本兼容
try:
    from _pytest.main import ExitCode
    PYTEST_EXIT_CODE = ExitCode
except ImportError:
    PYTEST_EXIT_CODE = None


@dataclass
class TestFace:
    """单个测试面的状态。"""
    path: str  # 相对于仓库根的路径
    status: str = "unmapped"  # alive / dead / unmapped
    collected_count: int = 0
    error: Optional[str] = None
    error_type: Optional[str] = None  # import_error / syntax_error / collection_error
    duration_ms: float = 0.0
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "status": self.status,
            "collected_count": self.collected_count,
            "error": self.error,
            "error_type": self.error_type,
            "duration_ms": round(self.duration_ms, 1),
            "warnings": self.warnings,
        }


def discover_test_files(repo_root: Path) -> List[Path]:
    """发现仓库中所有测试文件。"""
    test_files = []
    # 标准测试目录
    for pattern in ["tests/test_*.py", "tests/*_test.py", "test_*.py"]:
        test_files.extend(sorted(repo_root.glob(pattern)))
    # 去重
    seen = set()
    unique = []
    for f in test_files:
        if f not in seen:
            seen.add(f)
            unique.append(f)
    return unique


def collect_single_file(
    file_path: Path,
    repo_root: Path,
    timeout: float = 30.0,
) -> TestFace:
    """对单个测试文件执行 collect-only 检查。"""
    rel_path = str(file_path.relative_to(repo_root))
    face = TestFace(path=rel_path)
    start = time.time()

    # 直接运行 pytest，设置 PYTHONPATH 指向 repo_root
    # 不复制整个仓库，避免大仓库超时
    cmd = [
        sys.executable, "-m", "pytest",
        str(file_path),
        "--collect-only", "-q",
        "-p", "no:cacheprovider",
    ]

    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root)

    try:
        result = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        face.status = "dead"
        face.error = f"collect timeout after {timeout}s"
        face.error_type = "collection_error"
        face.duration_ms = (time.time() - start) * 1000
        return face
    except Exception as e:
        face.status = "dead"
        face.error = str(e)
        face.error_type = "collection_error"
        face.duration_ms = (time.time() - start) * 1000
        return face

    face.duration_ms = (time.time() - start) * 1000
    output = result.stdout + result.stderr

    # 解析采集数量
    count_match = re.search(r"(\d+)\s+test(s)?\s+collected", output)
    if count_match:
        face.collected_count = int(count_match.group(1))

    # 检测 errors during collection (多种格式)
    has_collection_error = (
        "errors during collection" in output or
        "ERROR collecting" in output or
        "Interrupted" in output
    )
    
    if has_collection_error:
        face.status = "dead"
        # 提取错误类型
        if "ImportError" in output or "ModuleNotFoundError" in output:
            face.error_type = "import_error"
            # 提取具体 import 错误（多种格式）
            import_match = re.search(r"(?:ImportError|ModuleNotFoundError):\s*(.+?)(?:\n|$)", output)
            if import_match:
                face.error = import_match.group(1).strip()
            else:
                face.error = "ImportError during collection"
        elif "SyntaxError" in output:
            face.error_type = "syntax_error"
            syntax_match = re.search(r"SyntaxError:\s*(.+?)(?:\n|$)", output)
            if syntax_match:
                face.error = syntax_match.group(1).strip()
            else:
                face.error = "SyntaxError during collection"
        else:
            face.error_type = "collection_error"
            face.error = output.strip()[-500:]  # 截断长错误
        return face

    # 检查 exit code
    if result.returncode == 0:
        face.status = "alive"
    elif result.returncode == 5:
        # 5 = no tests collected
        face.status = "alive"
        face.warnings.append("no tests collected (empty test file)")
    else:
        # 其他非零退出码（如 pytest 内部错误）
        face.status = "dead"
        face.error_type = "collection_error"
        face.error = f"pytest exit code {result.returncode}"
        face.warnings.append(output.strip()[-500:])

    return face


def collect_all(
    repo_root: Path,
    timeout_per_file: float = 30.0,
    max_files: Optional[int] = None,
) -> Dict[str, List[TestFace]]:
    """对仓库中所有测试文件执行 collect-only 检查。

    返回按状态分组的字典：{"alive": [...], "dead": [...], "unmapped": [...]}
    """
    test_files = discover_test_files(repo_root)
    if max_files:
        test_files = test_files[:max_files]

    results: Dict[str, List[TestFace]] = {"alive": [], "dead": [], "unmapped": []}

    for tf in test_files:
        face = collect_single_file(tf, repo_root, timeout_per_file)
        results[face.status].append(face)

    return results


def collect_summary(results: Dict[str, List[TestFace]]) -> dict:
    """生成采集摘要。"""
    alive = results.get("alive", [])
    dead = results.get("dead", [])
    unmapped = results.get("unmapped", [])

    total = len(alive) + len(dead) + len(unmapped)

    # 统计 dead 的错误类型分布
    error_types: Dict[str, int] = {}
    for face in dead:
        et = face.error_type or "unknown"
        error_types[et] = error_types.get(et, 0) + 1

    # 统计总采集数量
    total_collected = sum(f.collected_count for f in alive)

    return {
        "total_test_files": total,
        "alive_count": len(alive),
        "dead_count": len(dead),
        "unmapped_count": len(unmapped),
        "alive_pct": round(len(alive) / total * 100, 1) if total > 0 else 0,
        "dead_pct": round(len(dead) / total * 100, 1) if total > 0 else 0,
        "unmapped_pct": round(len(unmapped) / total * 100, 1) if total > 0 else 0,
        "total_collected_tests": total_collected,
        "error_type_distribution": error_types,
        "dead_details": [f.to_dict() for f in dead],
    }
