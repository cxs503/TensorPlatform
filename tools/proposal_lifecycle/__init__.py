"""提案生命周期账本与孤儿复活器。

模块结构
--------
* config.py    —— 配置装载（阈值/超时/判据）
* lifecycle.py —— 核心逻辑（漏斗/孤儿/复活）
* sql_queries.py —— SQL 复算接口

使用示例
--------
>>> from proposal_lifecycle.config import load_config
>>> from proposal_lifecycle.lifecycle import run_lifecycle
>>> cfg = load_config()
>>> report = run_lifecycle(store, session, cfg, gate_cfg)
>>> print(report.funnel.total_proposals)
"""

from __future__ import annotations

from .config import LifecycleConfig, load_config
from .lifecycle import (
    FunnelResult,
    LifecycleReport,
    OrphanResult,
    RevivalResult,
    run_lifecycle,
)
from .sql_queries import (
    get_orphan_rate_sql_v1,
    get_orphan_rate_sql_v2,
    validate_sql_consistency,
)

__all__ = [
    "LifecycleConfig",
    "load_config",
    "FunnelResult",
    "LifecycleReport",
    "OrphanResult",
    "RevivalResult",
    "run_lifecycle",
    "get_orphan_rate_sql_v1",
    "get_orphan_rate_sql_v2",
    "validate_sql_consistency",
]
