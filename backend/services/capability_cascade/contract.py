"""契约注入: 未合并分支节点的目标文本注入上游接口契约.

场景: 12 仓租户制下, 新模块常在未合并的 GitHub 分支上开发; 下游任务
的目标 (goal) 若引用了这些上游能力, 必须注入上游接口契约并显式标注
「基线=main，上游未合并」—— 让下游工人知道: 验收基线是 main, 上游
实现尚未并入, 契约先行、实现后补 (与 ice_integration 门同构)。

C4 判据: 未合并分支节点 100% 含该标注 —— inject_contract 对每个
含 UNMERGED 上游的能力**强制**追加契约块, 由 check_annotation_coverage
机器复核 (分母 = 至少有一个 UNMERGED 上游的能力节点)。
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Dict, List, Optional

from .graph import CapabilityGraph

#: C4 强制标注 (逐字)
UNMERGED_NOTE = "基线=main，上游未合并"

MERGED = "MERGED"
UNMERGED = "UNMERGED"
UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class UpstreamStatus:
    repo: str
    branch: str
    status: str            # MERGED | UNMERGED | UNKNOWN
    head: str = ""
    note: str = ""


def branch_status(
    repo: str,
    branch: str,
    worktree: str,
    base_ref: str = "origin/main",
    timeout: int = 20,
) -> UpstreamStatus:
    """只读探测: branch 是否已并入 base_ref (git merge-base --is-ancestor)。

    worktree 不存在 / git 失败 => UNKNOWN (如实, 不猜)。
    """
    import os

    if not worktree or not os.path.isdir(worktree):
        return UpstreamStatus(repo, branch, UNKNOWN, note="worktree 不存在")

    def _git(*args: str) -> str:
        try:
            out = subprocess.run(
                ["git", "-C", worktree, *args],
                capture_output=True, text=True, timeout=timeout, check=False,
            )
            return out.stdout.strip()
        except Exception:  # pragma: no cover - 环境异常如实退化
            return ""

    head = _git("rev-parse", branch)
    if not head:
        return UpstreamStatus(repo, branch, UNKNOWN, note=f"分支 {branch} 不存在")
    rc = subprocess.run(
        ["git", "-C", worktree, "merge-base", "--is-ancestor", head, base_ref],
        capture_output=True, text=True, timeout=timeout, check=False,
    )
    if rc.returncode == 0:
        return UpstreamStatus(repo, branch, MERGED, head=head[:12])
    if rc.returncode == 1:
        return UpstreamStatus(repo, branch, UNMERGED, head=head[:12])
    return UpstreamStatus(repo, branch, UNKNOWN, head=head[:12], note="git 探测失败")


def _contract_block(capability: str, graph: CapabilityGraph,
                    statuses: Dict[str, UpstreamStatus]) -> str:
    """生成某能力的上游契约块 (只含 UNMERGED 上游; 全合并则返回空串)。"""
    node = graph.node(capability)
    lines: List[str] = []
    for up_slug in graph.upstream(capability):
        up = graph.node(up_slug)
        st = statuses.get(up.repo)
        if st is None or st.status != UNMERGED:
            continue
        lines.append(
            f"- 上游 {up_slug} @ {up.repo} (branch={st.branch}, head={st.head or 'n/a'})"
        )
        lines.append(f"  接口: {up.title[:120]}")
        lines.append(f"  状态: {UNMERGED_NOTE}")
    if not lines:
        return ""
    header = f"【上游接口契约】({UNMERGED_NOTE})"
    return "\n".join([header, *lines])


def inject_contract(
    goal: str,
    capability: str,
    graph: CapabilityGraph,
    statuses: Dict[str, UpstreamStatus],
) -> str:
    """向目标文本注入上游接口契约。

    含 UNMERGED 上游 => 强制追加契约块 (C4 标注 100% 覆盖);
    无 UNMERGED 上游 => 原文返回 (不注入噪声)。
    """
    block = _contract_block(capability, graph, statuses)
    if not block:
        return goal
    return goal.rstrip() + "\n\n" + block + "\n"


def check_annotation_coverage(
    injected: Dict[str, str],
    graph: CapabilityGraph,
    statuses: Dict[str, UpstreamStatus],
) -> dict:
    """C4 机器复核: 未合并分支节点 100% 含标注。

    分母 = injected 中至少有一个 UNMERGED 上游的能力;
    分子 = 其注入后文本含 UNMERGED_NOTE 者。
    """
    denom: List[str] = []
    for slug in injected:
        if slug not in {n.slug for n in graph.nodes}:
            continue
        ups = [graph.node(u).repo for u in graph.upstream(slug)]
        if any(statuses.get(r) is not None and statuses[r].status == UNMERGED for r in ups):
            denom.append(slug)
    hit = [s for s in denom if UNMERGED_NOTE in injected[s]]
    return {
        "note": UNMERGED_NOTE,
        "denominator": len(denom),
        "annotated": len(hit),
        "missing": sorted(set(denom) - set(hit)),
        "coverage": (len(hit) / len(denom)) if denom else 1.0,
        "passed": len(hit) == len(denom),
    }
