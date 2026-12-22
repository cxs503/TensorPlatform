"""DSN 解析与幂等 DDL (migration 134_capability_cascade.sql 同构)."""
from __future__ import annotations

import os
from pathlib import Path

MIGRATION_SQL = Path(__file__).resolve().parents[2] / "migrations" / "134_capability_cascade.sql"


def dsn_from_env() -> str:
    """解析 DSN: TP_PG_DSN -> DATABASE_URL(仅 postgresql*) -> 本机默认。

    注意: 平台环境里 DATABASE_URL 常被其它服务设为 sqlite, 非 PG 的
    DATABASE_URL 一律跳过 (本模块只连 PG 账本库)。
    """
    for key in ("TP_PG_DSN", "DATABASE_URL"):
        val = os.getenv(key)
        if val and val.startswith(("postgresql", "postgres")):
            return val
    user = os.getenv("TP_PG_USER", "foundation")
    host = os.getenv("TP_PG_HOST", "127.0.0.1")
    port = os.getenv("TP_PG_PORT", "5432")
    db = os.getenv("TP_PG_DB", "tensorplatform")
    return f"postgresql+psycopg://{user}@{host}:{port}/{db}"


def ensure_schema(conn) -> None:
    """幂等建表 (与 backend/migrations/134_capability_cascade.sql 一致)。"""
    sql = MIGRATION_SQL.read_text()
    cur = conn.cursor()
    cur.execute(sql)
    conn.commit()
