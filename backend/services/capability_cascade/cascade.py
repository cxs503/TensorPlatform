"""级联引擎: 上游变更事件 -> 下游重验证任务 (纯函数规划, 幂等).

事件模型
--------
TriggerEvent(repo, kind, ref):
    kind="commit"  上游仓 main 出现新提交 (ref=commit sha);
    kind="verdict" 上游仓能力成熟度裁决变更 (ref=verdict id)。
事件来源见 watcher.py (cascade_trigger_events 表 + tensor_maturity_verdicts)。

规划规则 (CascadeEngine.on_event, 纯函数, 无 DB 依赖)
------------------------------------------------------
1. 变更集 = 图中 repo == event.repo 的全部能力节点;
2. 下游闭包 = 传递依赖这些能力的全部能力 (任意仓), 带最短深度;
3. 每个下游能力生成一条 VerifyTask, 按 (深度, 拓扑序) 排序 ——
   上游先验证, 下游后验证 (依赖序执行);
4. task_key = "cascade:{kind}:{ref}:{slug}" 全局幂等:
   同一事件对同一能力只生成一次 (队列侧 ON CONFLICT DO NOTHING 双保险)。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .graph import CapabilityGraph


@dataclass(frozen=True)
class TriggerEvent:
    repo: str
    kind: str                      # "commit" | "verdict"
    ref: str                       # commit sha / verdict id
    at: Optional[datetime] = None
    payload: Dict[str, object] = field(default_factory=dict)

    @property
    def event_id(self) -> str:
        return f"{self.kind}:{self.ref}"


@dataclass
class VerifyTask:
    task_key: str
    capability: str                # 待重验证能力 slug
    repo: str                      # 该能力所在仓
    upstream_repo: str             # 触发变更的上游仓
    upstream_ref: str
    trigger_kind: str
    depth: int                     # 距变更集的最短距离 (1=直接依赖)
    priority: int                  # 拓扑序 (小=先执行)
    cross_repo: bool
    state: str = "queued"
    created_at: Optional[datetime] = None

    def to_row(self) -> dict:
        return {
            "task_key": self.task_key,
            "capability_slug": self.capability,
            "repo": self.repo,
            "upstream_repo": self.upstream_repo,
            "upstream_ref": self.upstream_ref,
            "trigger_kind": self.trigger_kind,
            "depth": self.depth,
            "priority": self.priority,
            "state": self.state,
        }


class CascadeEngine:
    """上游变更 -> 下游重验证任务规划器。"""

    def __init__(self, graph: CapabilityGraph) -> None:
        self.graph = graph
        self._topo_rank = {s: i for i, s in enumerate(graph.topo_order)}

    def changed_nodes(self, repo: str) -> List[str]:
        return sorted(n.slug for n in self.graph.nodes if n.repo == repo)

    def on_event(self, event: TriggerEvent, now: Optional[datetime] = None) -> List[VerifyTask]:
        """规划下游重验证任务 (不写库)。返回按依赖序 (深度, 拓扑序) 排序的任务。"""
        now = now or datetime.now(timezone.utc)
        changed = self.changed_nodes(event.repo)
        if not changed:
            return []
        closure = self.graph.downstream_closure(changed)
        tasks: List[VerifyTask] = []
        for slug, depth in closure.items():
            node = self.graph.node(slug)
            tasks.append(
                VerifyTask(
                    task_key=f"cascade:{event.event_id}:{slug}",
                    capability=slug,
                    repo=node.repo,
                    upstream_repo=event.repo,
                    upstream_ref=event.ref,
                    trigger_kind=event.kind,
                    depth=depth,
                    priority=self._topo_rank.get(slug, len(self._topo_rank)),
                    cross_repo=node.repo != event.repo,
                    created_at=now,
                )
            )
        tasks.sort(key=lambda t: (t.depth, t.priority, t.capability))
        return tasks
