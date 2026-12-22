"""事件轮询: 上游变更事件源 -> TriggerEvent 流.

两个真实事件源 (零领域语义):
1. cascade_trigger_events 表 —— commit 类事件 (CI/人工登记, 幂等);
2. tensor_maturity_verdicts 表 —— verdict 类事件 (成熟度裁决落库即事件)。

轮询语义: since 之后的新事件; 幂等 (verdict 按 id 去重, commit 按
(repo, kind, ref) 唯一约束)。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from .cascade import TriggerEvent


def record_event(conn, repo: str, kind: str, ref: str, payload: Optional[dict] = None) -> str:
    """登记一个上游变更事件 (幂等)。返回 event_id。"""
    cur = conn.cursor()
    cur.execute(
        """
        insert into cascade_trigger_events (repo, kind, ref, payload)
        values (%s, %s, %s, %s)
        on conflict (repo, kind, ref) do nothing
        """,
        (repo, kind, ref, _json_dumps(payload or {})),
    )
    conn.commit()
    return f"{kind}:{ref}"


def poll_events(
    conn,
    since: Optional[datetime] = None,
    include_verdicts: bool = True,
) -> List[TriggerEvent]:
    """轮询 since 之后的全部上游变更事件 (commit + verdict)。"""
    since = since or datetime(2000, 1, 1, tzinfo=timezone.utc)
    events: List[TriggerEvent] = []
    cur = conn.cursor()
    cur.execute(
        """
        select repo, kind, ref, payload, created_at
        from cascade_trigger_events
        where created_at > %s
        order by created_at, id
        """,
        (since,),
    )
    for repo, kind, ref, payload, at in cur.fetchall():
        events.append(TriggerEvent(repo=repo, kind=kind, ref=ref,
                                   at=at, payload=payload or {}))
    if include_verdicts:
        cur.execute(
            """
            select repo, 'verdict', id::text, evidence, created_at
            from tensor_maturity_verdicts
            where created_at > %s
            order by created_at, id
            """,
            (since,),
        )
        for repo, kind, ref, payload, at in cur.fetchall():
            events.append(TriggerEvent(repo=repo, kind=kind, ref=ref,
                                       at=at, payload=payload or {}))
    events.sort(key=lambda e: (e.at or datetime.min.replace(tzinfo=timezone.utc), e.event_id))
    return events


def _json_dumps(obj) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False, default=str)
