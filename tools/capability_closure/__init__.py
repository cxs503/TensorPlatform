"""能力台账 NOT_SUPPORTED 条目正式关闭协议（capability closure protocol）。

把「NOT_SUPPORTED 未交付节点」从僵尸状态（永远躺在台账里、无裁决、无证据）
变成可机器复算的正式关闭流程：

    评估（三问） → 判定（可恢复/废弃） → 文档化（理由+证据+影响面） → 注销（closed）

零领域语义：能力 id / KPI 键 / 测试模式 / 消费者全部经数据源注入，
本模块只放机制（与 tools/capability_audit_gate 同纪律）。
"""
from __future__ import annotations

from .protocol import (
    ClosureDecision,
    ClosureRecord,
    ClosureProtocol,
    assess,
    decide,
    document,
    close,
    run_closure,
)

__all__ = [
    "ClosureDecision",
    "ClosureRecord",
    "ClosureProtocol",
    "assess",
    "decide",
    "document",
    "close",
    "run_closure",
]
