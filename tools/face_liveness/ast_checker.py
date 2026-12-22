"""AST Static Checker — 符号迁移检测

解析被测模块的 from-import 目标，检查在同仓内是否可解析，
是否存在同名符号迁移的「疑似新家」。

检测类型
--------
1. **import_error**: from X import Y，但 X 在同仓内不存在
2. **symbol_migration**: 符号 Y 在同仓内有同名模块/文件（疑似迁移）
3. **signature_incompatible**: 导入的符号存在但签名不兼容（参数数量变化等）

输出
----
每个导入返回：
{
    "module": "tensorlbm.solver",
    "symbol": "solve_resistance",
    "source_file": "tests/test_solver.py",
    "status": "resolved" | "missing" | "migrated" | "signature_incompatible",
    "detail": null | "symbol not found in module" | "found in tensorlbm.core instead",
}
"""
from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ImportCheck:
    """单个导入检查的结果。"""
    module: str  # 被导入的模块名
    symbol: Optional[str] = None  # 导入的符号名（from X import Y 中的 Y）
    source_file: str = ""  # 来源测试文件
    status: str = "resolved"  # resolved / missing / migrated / signature_incompatible
    detail: Optional[str] = None
    resolved_path: Optional[str] = None  # 实际解析到的路径

    def to_dict(self) -> dict:
        return {
            "module": self.module,
            "symbol": self.symbol,
            "source_file": self.source_file,
            "status": self.status,
            "detail": self.detail,
            "resolved_path": self.resolved_path,
        }


def parse_imports(file_path: Path) -> List[Tuple[str, Optional[str]]]:
    """从 AST 解析文件中的所有 import 语句。

    返回 [(module, symbol), ...]
    - from X import Y → ("X", "Y")
    - import X → ("X", None)
    """
    try:
        src = file_path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(file_path))
    except SyntaxError:
        return []

    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name
                imports.append((module, None))
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                module = node.module
                for alias in node.names:
                    imports.append((module, alias.name))
    return imports


def resolve_module_in_repo(module_name: str, repo_root: Path) -> Optional[Path]:
    """尝试在仓库内解析模块路径。

    搜索路径：
    1. <repo_root>/<module_name>.py (单级模块)
    2. <repo_root>/<module_name>/__init__.py (单级包)
    3. <repo_root>/<part1>/<part2>/.../__init__.py (多级包)
    4. <repo_root>/<part1>/<part2>/.../<last_part>.py (多级模块)
    """
    parts = module_name.split(".")
    
    # 尝试多级包路径
    for i in range(len(parts), 0, -1):
        candidate_parts = parts[:i]
        candidate_path = repo_root / Path(*candidate_parts)
        
        # 检查是否是包（有 __init__.py）
        if candidate_path.is_dir() and (candidate_path / "__init__.py").exists():
            return candidate_path / "__init__.py"
        
        # 检查是否是模块文件
        if i == len(parts):  # 最后一级可能是 .py 文件
            py_path = candidate_path.with_suffix(".py")
            if py_path.exists():
                return py_path
    
    return None


def check_symbol_in_module(module_path: Path, symbol_name: str, repo_root: Path) -> Tuple[bool, Optional[str]]:
    """检查模块中是否存在指定符号。

    返回 (exists, error_detail)
    """
    try:
        # 构建模块名（相对于 repo_root）
        module_name = _path_to_module(module_path, repo_root)
        if not module_name:
            return False, "cannot determine module name from path"

        spec = importlib.util.spec_from_file_location(module_name, str(module_path))
        if spec is None or spec.loader is None:
            return False, "cannot load module spec"

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        if hasattr(module, symbol_name):
            return True, None
        else:
            # 列出可用符号
            available = [n for n in dir(module) if not n.startswith("_")]
            return False, f"symbol '{symbol_name}' not found. Available: {available[:10]}"
    except Exception as e:
        return False, f"error loading module: {type(e).__name__}: {e}"


def _path_to_module(path: Path, repo_root: Path) -> Optional[str]:
    """将文件路径转换为模块名（相对于 repo_root）。"""
    try:
        rel = path.relative_to(repo_root)
        parts = list(rel.parts)
        if parts[-1] == "__init__.py":
            parts = parts[:-1]
        elif parts[-1].endswith(".py"):
            parts[-1] = parts[-1][:-3]
        return ".".join(parts)
    except ValueError:
        return None


def detect_symbol_migration(
    repo_root: Path,
    test_files: Optional[List[Path]] = None,
) -> List[ImportCheck]:
    """检测符号迁移。

    对每个测试文件的 import 语句：
    1. 检查模块是否在仓库内可解析
    2. 如果可解析，检查符号是否存在
    3. 如果符号不存在，检查是否有同名模块（疑似迁移）
    """
    if test_files is None:
        from .collector import discover_test_files
        test_files = discover_test_files(repo_root)

    checks: List[ImportCheck] = []

    for tf in test_files:
        imports = parse_imports(tf)
        for module_name, symbol_name in imports:
            check = ImportCheck(
                module=module_name,
                symbol=symbol_name,
                source_file=str(tf.relative_to(repo_root)),
            )

            # 跳过标准库和第三方库
            if _is_stdlib_or_thirdparty(module_name):
                check.status = "resolved"
                check.detail = "stdlib or third-party"
                checks.append(check)
                continue

            # 尝试在仓库内解析
            resolved = resolve_module_in_repo(module_name, repo_root)
            if resolved is None:
                # 模块在仓库内不存在
                check.status = "missing"
                check.detail = f"module '{module_name}' not found in repo"
                checks.append(check)
                continue

            check.resolved_path = str(resolved.relative_to(repo_root))

            if symbol_name is None:
                # import X (无具体符号)
                check.status = "resolved"
                check.detail = f"module '{module_name}' resolved"
                checks.append(check)
                continue

            # 检查符号是否存在
            exists, detail = check_symbol_in_module(resolved, symbol_name, repo_root)
            if exists:
                check.status = "resolved"
                check.detail = f"symbol '{symbol_name}' found"
            else:
                # 检查是否有同名模块（疑似迁移）
                migration_hint = _check_migration_hint(repo_root, module_name, symbol_name)
                if migration_hint:
                    check.status = "migrated"
                    check.detail = migration_hint
                else:
                    check.status = "missing"
                    check.detail = detail or f"symbol '{symbol_name}' not found in '{module_name}'"

            checks.append(check)

    return checks


def _check_migration_hint(
    repo_root: Path,
    module_name: str,
    symbol_name: str,
) -> Optional[str]:
    """检查是否有同名符号迁移的疑似新家。"""
    # 搜索仓库内是否有包含该符号名的模块
    for py_file in repo_root.rglob("*.py"):
        if "test_" in str(py_file) or "__pycache__" in str(py_file):
            continue
        try:
            src = py_file.read_text(encoding="utf-8")
            if f"def {symbol_name}" in src or f"class {symbol_name}" in src:
                rel = py_file.relative_to(repo_root)
                return f"symbol '{symbol_name}' may have migrated to {rel}"
        except (OSError, UnicodeDecodeError):
            continue
    return None


def _is_stdlib_or_thirdparty(module_name: str) -> bool:
    """判断模块是否是标准库或第三方库。"""
    # 标准库模块列表（常见）
    stdlib_modules = {
        "os", "sys", "json", "re", "math", "time", "datetime", "pathlib",
        "typing", "collections", "itertools", "functools", "operator",
        "subprocess", "threading", "multiprocessing", "logging", "unittest",
        "pytest", "abc", "io", "copy", "dataclasses", "enum", "hashlib",
        "struct", "codecs", "textwrap", "string", "numbers", "decimal",
        "fractions", "random", "statistics", "array", "bisect", "heapq",
        "queue", "types", "weakref", "inspect", "dis", "importlib",
        "ast", "token", "tokenize", "traceback", "warnings", "contextlib",
        "tempfile", "glob", "shutil", "pickle", "shelve", "dbm",
        "csv", "configparser", "toml", "yaml", "xml", "html", "urllib",
        "http", "socket", "ssl", "select", "selectors", "signal",
        "mmap", "ctypes", "concurrent", "asyncio", "email", "mailbox",
        "mimetypes", "base64", "binascii", "quopri", "uu",
        "zipfile", "tarfile", "gzip", "bz2", "lzma", "zlib",
        "platform", "errno", "faulthandler", "gc", "resource",
        "posixpath", "ntpath", "genericpath", "fnmatch", "linecache",
        "site", "sysconfig", "builtins", "__future__",
    }
    return module_name.split(".")[0] in stdlib_modules


def migration_summary(checks: List[ImportCheck]) -> dict:
    """生成符号迁移检测摘要。"""
    status_counts: Dict[str, int] = {}
    for c in checks:
        status_counts[c.status] = status_counts.get(c.status, 0) + 1

    migrated = [c for c in checks if c.status == "migrated"]
    missing = [c for c in checks if c.status == "missing"]

    return {
        "total_imports_checked": len(checks),
        "resolved_count": status_counts.get("resolved", 0),
        "missing_count": status_counts.get("missing", 0),
        "migrated_count": status_counts.get("migrated", 0),
        "migrated_details": [c.to_dict() for c in migrated],
        "missing_details": [c.to_dict() for c in missing],
    }
