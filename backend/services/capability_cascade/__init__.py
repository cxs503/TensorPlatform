"""capability_cascade —— 跨仓能力依赖图与验证级联 (P336W3-N04).

12 仓租户制下, 一个能力 (feature_ledger.slug) 往往依赖其它仓的能力
(如 TensorIce 依赖 TensorLBM 的求解内核, TensorPapers 依赖各求解仓的
验证证据)。上游能力变更 (commit / 成熟度裁决) 时, 下游依赖能力必须
重新验证 —— 本模块提供这条链路的机器机制:

    graph.py     依赖图: 从 feature_ledger 数据驱动提取 capability_slug
                 依赖边 (跨仓), 拓扑排序 / 无环校验 / 环破除。
    cascade.py   级联引擎: 上游变更事件 -> 下游重验证任务 (纯函数规划,
                 幂等 task_key)。
    queue.py     验证队列: cascade_verification_queue 表, 按拓扑序
                 (上游先) 出队, 生成 cluster 作业规格 (dry-run 默认)。
    contract.py  契约注入: 未合并分支节点的目标文本注入上游接口契约,
                 并强制标注「基线=main，上游未合并」。
    watcher.py   事件轮询: cascade_trigger_events + tensor_maturity_verdicts
                 -> TriggerEvent 流。
    store.py     DSN 解析与幂等 DDL。

零领域语义: 依赖关系全部来自账本文本引用 (可审计), 不硬编码任何
域词条; 仓库名归一化表只含 12 仓租户制的仓名别名。
"""
from .graph import (
    CapEdge,
    CapNode,
    CapabilityGraph,
    build_graph,
    canon_repo,
    extract_edges,
    load_ledger,
    topological_sort,
)
from .cascade import CascadeEngine, TriggerEvent, VerifyTask
from .queue import QueueStore, build_job_spec
from .contract import UNMERGED_NOTE, UpstreamStatus, branch_status, inject_contract
from .watcher import poll_events, record_event

__all__ = [
    "CapEdge",
    "CapNode",
    "CapabilityGraph",
    "build_graph",
    "canon_repo",
    "extract_edges",
    "load_ledger",
    "topological_sort",
    "CascadeEngine",
    "TriggerEvent",
    "VerifyTask",
    "QueueStore",
    "build_job_spec",
    "UNMERGED_NOTE",
    "UpstreamStatus",
    "branch_status",
    "inject_contract",
    "poll_events",
    "record_event",
]
