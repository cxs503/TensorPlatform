"""验证队列: cascade_verification_queue 表 + 拓扑序出队 + 作业规格.

队列语义
--------
* 入队幂等: task_key 唯一, ON CONFLICT DO NOTHING;
* 出队按 (depth, priority) —— 上游先验证, 下游后验证 (依赖序);
* 作业规格 build_job_spec: 生成 cluster 作业 (repo/ref/cmd/cores/timeout),
  默认 dry_run=True 只把规格记入队列行 job_spec 字段, 不碰真实
  cluster_jobs 表; dispatch(dry_run=False) 才真正递交调度队列。
"""
from __future__ import annotations

from typing import List, Optional

from .cascade import VerifyTask

DEFAULT_TIMEOUT_S = 3600
DEFAULT_CORES = 4


def build_job_spec(task: VerifyTask, test_hint: str = "") -> dict:
    """生成 cluster 作业规格 (不执行)。

    cmd 优先用能力自带的测试提示 (test_hint, 来自账本 evidence 中的
    pytest 路径); 否则退化为仓内 pytest 全量 (保守: 宁可多跑不可漏跑)。
    """
    cmd = test_hint.strip() or "pytest -q"
    return {
        "repo": task.repo,
        "ref": "main",
        "cmd": cmd,
        "cores": DEFAULT_CORES,
        "timeout": DEFAULT_TIMEOUT_S,
        "note": (
            f"cascade re-verification (auto): upstream {task.upstream_repo}@{task.upstream_ref} "
            f"({task.trigger_kind}) -> {task.capability} depth={task.depth}"
        ),
        "sched": "cluster_queue",
    }


class QueueStore:
    """cascade_verification_queue 的读写封装 (psycopg3 连接)。"""

    def __init__(self, conn) -> None:
        self.conn = conn

    def enqueue(self, tasks: List[VerifyTask], job_specs: Optional[dict] = None) -> int:
        """幂等入队, 返回实际新增行数。"""
        job_specs = job_specs or {}
        cur = self.conn.cursor()
        added = 0
        for t in tasks:
            spec = job_specs.get(t.task_key) or build_job_spec(t)
            cur.execute(
                """
                insert into cascade_verification_queue
                    (task_key, capability_slug, repo, upstream_repo,
                     upstream_ref, trigger_kind, depth, priority, state, job_spec)
                values (%s, %s, %s, %s, %s, %s, %s, %s, 'queued', %s)
                on conflict (task_key) do nothing
                """,
                (t.task_key, t.capability, t.repo, t.upstream_repo,
                 t.upstream_ref, t.trigger_kind, t.depth, t.priority,
                 _json_dumps(spec)),
            )
            added += cur.rowcount
        self.conn.commit()
        return added

    def next_batch(self, n: int = 10) -> List[dict]:
        """按依赖序 (depth, priority) 取 n 条 queued 任务。"""
        cur = self.conn.cursor()
        cur.execute(
            """
            select task_key, capability_slug, repo, upstream_repo, upstream_ref,
                   trigger_kind, depth, priority, job_spec
            from cascade_verification_queue
            where state = 'queued'
            order by depth, priority, id
            limit %s
            for update skip locked
            """,
            (n,),
        )
        rows = cur.fetchall()
        out = []
        for (task_key, slug, repo, up_repo, up_ref, kind, depth, prio, spec) in rows:
            cur.execute(
                "update cascade_verification_queue set state='running' where task_key=%s",
                (task_key,),
            )
            out.append({
                "task_key": task_key, "capability": slug, "repo": repo,
                "upstream_repo": up_repo, "upstream_ref": up_ref,
                "trigger_kind": kind, "depth": depth, "priority": prio,
                "job_spec": spec,
            })
        self.conn.commit()
        return out

    def finish(self, task_key: str, state: str, result: Optional[dict] = None) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            update cascade_verification_queue
            set state=%s, result=%s, finished_at=now()
            where task_key=%s
            """,
            (state, _json_dumps(result or {}), task_key),
        )
        self.conn.commit()

    def count(self, state: Optional[str] = None) -> int:
        cur = self.conn.cursor()
        if state:
            cur.execute("select count(*) from cascade_verification_queue where state=%s", (state,))
        else:
            cur.execute("select count(*) from cascade_verification_queue")
        return int(cur.fetchone()[0])

    def dispatch(self, task_key: str, dry_run: bool = True) -> dict:
        """把队列行的 job_spec 递交真实调度队列 (cluster_jobs)。

        dry_run=True (默认): 只返回规格, 不写 cluster_jobs —— 避免
        级联演示污染真实 HPC 队列。
        """
        cur = self.conn.cursor()
        cur.execute(
            "select job_spec from cascade_verification_queue where task_key=%s",
            (task_key,),
        )
        row = cur.fetchone()
        if row is None:
            raise KeyError(task_key)
        spec = row[0]
        if dry_run:
            return {"dry_run": True, "spec": spec}
        cur.execute(
            """
            insert into cluster_jobs (repo, ref, cmd, cores, timeout, note, sched, state)
            values (%s, %s, %s, %s, %s, %s, 'cluster_queue', 'queued')
            """,
            (spec["repo"], spec.get("ref", "main"), spec["cmd"],
             spec.get("cores", DEFAULT_CORES), spec.get("timeout", DEFAULT_TIMEOUT_S),
             spec.get("note", "")),
        )
        self.conn.commit()
        return {"dry_run": False, "spec": spec, "cluster_job_id": cur.lastrowid}


def _json_dumps(obj) -> str:
    import json

    if isinstance(obj, str):
        return obj
    return json.dumps(obj, ensure_ascii=False, default=str)
