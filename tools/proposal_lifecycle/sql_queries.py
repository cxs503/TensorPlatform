"""提案生命周期 SQL 复算接口。

提供两条独立 SQL 用于孤儿率复算，确保可审计、可复现。
"""

from __future__ import annotations

from .config import LifecycleConfig
from .lifecycle import sql_orphan_rate_query, sql_orphan_rate_query_v2


def get_orphan_rate_sql_v1(cfg: LifecycleConfig) -> str:
    """方案 A：账本半连接 + 节点判据全文匹配。"""
    return sql_orphan_rate_query(cfg, None)


def get_orphan_rate_sql_v2(cfg: LifecycleConfig) -> str:
    """方案 B：节点判据全文匹配 + 超时过滤。"""
    return sql_orphan_rate_query_v2(cfg, None)


def validate_sql_consistency(sql_a: str, sql_b: str) -> bool:
    """验证两条 SQL 结构一致性（基础检查）。"""
    # 两者都应包含 orphan_rate 计算
    return "orphan_rate" in sql_a and "orphan_rate" in sql_b
