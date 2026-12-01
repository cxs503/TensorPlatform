"""触发机制：git push / PR merge 后，从变更文件识别受影响的求解器能力。

两种取变更的方式：
1. CI / 本地直接调 ``changed_files(repo, base, head)``（无效范围必须失败）；
2. 调用方显式提供变更路径列表（例如 ``--changed-files-file``）。

判定规则在 ``model.affected_capabilities``（精确/目录前缀/glob），命不中任何路径的能力
不重跑——文档/README 变更因此天然零告警（A2）。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Sequence, Tuple

from .model import REGISTRY_FILES, Bundle, Capability, affected_capabilities


def git(repo: str | Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def changed_files(repo: str | Path, base: str = "HEAD~1", head: str = "HEAD") -> Tuple[str, ...]:
    """Diff the entire requested range; never replace an unresolved base with one commit.

    Disable rename detection so both the deleted and added paths trigger their
    registered capabilities. NUL delimiters preserve unusual Git path names.
    Initial pushes and manual full scans must explicitly select all capabilities.
    """
    base_sha = git(repo, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").strip()
    head_sha = git(repo, "rev-parse", "--verify", "--end-of-options", f"{head}^{{commit}}").strip()
    out = git(repo, "diff", "--name-only", "--no-renames", "-z", base_sha, head_sha, "--")
    return tuple(path for path in out.split("\0") if path)


def bundle_scope(bundle: Bundle, changed: Sequence[str], repo: str | Path) -> Tuple[str, ...]:
    """Shared monitor/config changes affect every registered capability.

    Domain implementation paths still use the registry's ordinary filter. The
    monitor's own Python code, dependency manifest, workflow and active registry
    cannot be mistaken for unrelated documentation changes.
    """
    try:
        registry_path = bundle.root.resolve().relative_to(Path(repo).resolve()).as_posix()
        registry_prefix = registry_path + "/" if registry_path != "." else ""
    except ValueError:
        registry_prefix = None
    for path in changed:
        path = path.removeprefix("./")
        if (
            (path.startswith("tools/capability_drift/") and path.endswith(".py"))
            or path in {"tools/capability_drift/requirements-ci.txt", ".github/workflows/capability-drift.yml"}
            or (registry_prefix is not None and (
                path.startswith(registry_prefix) if registry_prefix else path in REGISTRY_FILES
            ))
        ):
            return bundle.ids
    return affected_capabilities(bundle.capabilities, changed)


def trigger(
    capabilities: Sequence[Capability],
    changed: Sequence[str],
    *,
    solvers: Sequence[str] | None = None,
) -> Tuple[str, ...]:
    """变更 → 受影响能力；``solvers`` 可再按求解器仓过滤。"""
    hit = affected_capabilities(capabilities, changed)
    if solvers:
        allowed = set(solvers)
        hit = tuple(c for c in capabilities if c.id in hit and c.solver in allowed)
        return tuple(c.id for c in hit)
    return hit


def trigger_from_git(
    capabilities: Sequence[Capability],
    repo: str | Path,
    base: str = "HEAD~1",
    head: str = "HEAD",
) -> Tuple[str, ...]:
    return trigger(capabilities, changed_files(repo, base, head))
