"""Bounded mission lease supervision shared by API claims and resident apps.

This service settles lost executions. It never retries work, invents a successful
result, or resolves an acceptance gate. The mission row remains the authority;
the execution-attempt trigger records the corresponding ownership transition.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
import os
import time
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from services.budget_accounting import budget_used_for_row

logger = logging.getLogger(__name__)
CLAIM_TIMEOUT_SECONDS = 240
BOOT_GRACE_SECONDS = 300


def reap_stale_missions(
    db: Any, *, organization_id: int | None, limit: int = 100,
    source: str = "claim", stale_seconds: int = CLAIM_TIMEOUT_SECONDS,
    batch_seconds: float | None = None, event_writer: Any,
) -> list[dict[str, Any]]:
    """Settle one bounded batch in the caller's transaction, without committing.

    Locked live rows are skipped so concurrent heartbeats/claims cannot be
    overwritten. Selecting and settling each row under the same lock also
    prevents two API processes from recording the same failure twice.
    """
    if not 1 <= limit <= 1000 or stale_seconds < CLAIM_TIMEOUT_SECONDS:
        raise ValueError("invalid mission supervision batch or lease timeout")
    if source not in {"claim", "resident_supervisor"}:
        raise ValueError("unknown mission supervision source")
    deadline = time.monotonic() + batch_seconds if batch_seconds is not None else None

    rows = db.execute(text("""
        SELECT id, organization_id, session_id, result, budget, created_at,
               heartbeat_at, budget_used, fail_stage
        FROM tensor_dev_missions
        WHERE (CAST(:org AS bigint) IS NULL OR organization_id = :org)
          AND status IN ('claimed', 'running')
          AND COALESCE(heartbeat_at, created_at)
              < clock_timestamp() - make_interval(secs => :timeout)
        ORDER BY COALESCE(heartbeat_at, created_at), id
        LIMIT :batch_limit
        FOR UPDATE SKIP LOCKED
    """), {"org": organization_id, "timeout": stale_seconds,
           "batch_limit": limit}).mappings().all()

    settled = []
    for row in rows:
        # Yield the remainder on a slow database. A row's complete settlement
        # stays atomic; statement/lock timeouts bound operations inside it.
        if deadline is not None and time.monotonic() >= deadline:
            break
        budget_used = budget_used_for_row(row)
        detail = {"stop_condition": "agent_lost", "source": source,
                  "heartbeat_timeout_seconds": stale_seconds}
        db.execute(text("""
            UPDATE tensor_dev_missions
            SET status = 'failed', finished_at = clock_timestamp(),
                claim_token = NULL,
                fail_stage = COALESCE(fail_stage, 'agent_lost'),
                budget_used = CAST(:budget_used AS jsonb),
                result = result || CAST(:patch AS jsonb)
            WHERE id = :mid
        """), {"mid": row["id"], "budget_used": json.dumps(budget_used),
               "patch": json.dumps(detail)})
        db.execute(text("""
            INSERT INTO mission_lifecycle_log
                (mission_id, action, actor_user_id, detail)
            VALUES (:mid, 'reclaim', NULL, CAST(:detail AS jsonb))
        """), {"mid": row["id"], "detail": json.dumps(detail)})
        if row["session_id"]:
            db.execute(text("""
                UPDATE tensor_agent_sessions
                SET status = 'failed', closed_at = clock_timestamp()
                WHERE id = :sid
            """), {"sid": row["session_id"]})
            # The app injects its canonical session writer. It must not commit
            # or retry by rolling back this settlement transaction.
            event_writer(db, row["session_id"], {"status": "failed", **detail})
        settled.append({"id": int(row["id"]), "session_id": row["session_id"]})
    return settled


class MissionSupervisor:
    """One non-overlapping maintenance loop per application process.

    PostgreSQL row locks coordinate multiple application processes. A fresh
    grace period after a database failure gives live workers time to reconnect.
    No task IDs, credentials, or worker payloads are exposed in health status.
    """

    def __init__(self, session_factory: Any, *, enabled: bool = False,
                 poll_seconds: float = 15, batch_limit: int = 100,
                 boot_grace_seconds: float = BOOT_GRACE_SECONDS,
                 clock: Any = time.monotonic, event_writer: Any = None):
        if poll_seconds <= 0 or not 1 <= batch_limit <= 1000 or boot_grace_seconds < 0:
            raise ValueError("invalid mission supervisor configuration")
        self.session_factory = session_factory
        self.event_writer = event_writer
        self.enabled = enabled
        self.poll_seconds = poll_seconds
        self.batch_limit = batch_limit
        self.boot_grace_seconds = boot_grace_seconds
        self.clock = clock
        self._ready_after = clock() + boot_grace_seconds
        self._recovering = False
        self._stop = asyncio.Event()
        self.running = False
        self.completed_sweeps = 0
        self.reaped_count = 0
        self.consecutive_failures = 0
        self.last_success_at: str | None = None
        self.last_error: str | None = None

    @classmethod
    def from_environment(cls, session_factory: Any, *, event_writer: Any) -> "MissionSupervisor":
        raw = os.getenv("TP_MISSION_SUPERVISION_ENABLED", "false").lower()
        if raw not in {"true", "false", "1", "0"}:
            raise ValueError("TP_MISSION_SUPERVISION_ENABLED must be true or false")
        interval = int(os.getenv("TP_MISSION_SUPERVISION_POLL_SECONDS", "15"))
        if not 5 <= interval <= 300:
            raise ValueError("TP_MISSION_SUPERVISION_POLL_SECONDS must be 5..300")
        return cls(session_factory, enabled=raw in {"true", "1"},
                   poll_seconds=interval,
                   event_writer=event_writer,
                   batch_limit=int(os.getenv("TP_MISSION_SUPERVISION_BATCH_LIMIT", "100")))

    def status(self) -> dict[str, Any]:
        return {"enabled": self.enabled, "running": self.running,
                "warming_up": not self.reaping_ready(),
                "recovering_database": self._recovering,
                "poll_seconds": self.poll_seconds,
                "lease_timeout_seconds": CLAIM_TIMEOUT_SECONDS,
                "completed_sweeps": self.completed_sweeps,
                "reaped_count": self.reaped_count,
                "consecutive_failures": self.consecutive_failures,
                "last_success_at": self.last_success_at,
                "last_error": self.last_error}

    def reaping_ready(self) -> bool:
        """Shared recovery guard for background and request-triggered reaping."""
        return not self.enabled or (
            not self._recovering and self.clock() >= self._ready_after)

    def probe_connection(self) -> None:
        """Observe database recovery without settling claims during an outage."""
        with self.session_factory() as db:
            with db.begin():
                db.execute(text("SET LOCAL statement_timeout = '10s'"))
                db.execute(text("SELECT 1")).scalar_one()

    def sweep_once(self) -> int:
        """Run a transaction on the worker thread; API requests need not arrive."""
        if self.event_writer is None:
            raise RuntimeError("Mission supervision requires a transactional event writer")
        with self.session_factory() as db:
            with db.begin():
                # Bound each operation and fail the whole sweep if audit cannot
                # commit. SQL errors must not be swallowed in an aborted txn.
                db.execute(text("SET LOCAL statement_timeout = '10s'"))
                db.execute(text("SET LOCAL lock_timeout = '1s'"))
                rows = reap_stale_missions(db, organization_id=None,
                                          limit=self.batch_limit,
                                          source="resident_supervisor", batch_seconds=10,
                                          event_writer=self.event_writer)
        return len(rows)

    async def run(self) -> None:
        if not self.enabled:
            return
        self.running = True
        try:
            while not self._stop.is_set():
                if self._recovering or self.reaping_ready():
                    recovering = self._recovering
                    operation = self.probe_connection if recovering else self.sweep_once
                    # Shield the thread's transaction. On shutdown we wait for
                    # it to finish before declaring this generation stopped.
                    current = asyncio.create_task(asyncio.to_thread(operation))
                    try:
                        count = await asyncio.shield(current)
                    except asyncio.CancelledError:
                        await current
                        raise
                    except Exception as exc:
                        self.consecutive_failures += 1
                        self.last_error = type(exc).__name__
                        self._recovering = True
                        self._ready_after = self.clock() + self.boot_grace_seconds
                        logger.exception("Mission supervision sweep failed")
                    else:
                        if recovering:
                            # Start the full grace period only after a successful
                            # read, not at the last failure during a long outage.
                            self._ready_after = self.clock() + self.boot_grace_seconds
                            self._recovering = False
                        else:
                            self.completed_sweeps += 1
                            self.reaped_count += count
                            self.last_success_at = datetime.now(timezone.utc).isoformat()
                        self.consecutive_failures = 0
                        self.last_error = None
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll_seconds)
                except asyncio.TimeoutError:
                    pass
        finally:
            self.running = False

    def stop(self) -> None:
        self._stop.set()


@asynccontextmanager
async def mission_supervision_lifespan(app: Any, *, event_writer: Any):
    """Attach the same opt-in supervisor to the full and resident applications."""
    from database.config import SessionLocal, engine

    supervisor = MissionSupervisor.from_environment(SessionLocal, event_writer=event_writer)
    supervision_engine = None
    if supervisor.enabled:
        if engine.dialect.name != "postgresql":
            raise RuntimeError("Mission supervision requires PostgreSQL")
        # A separate one-connection pool bounds maintenance connection waits
        # without changing request-path pool settings or exposing its DSN.
        supervision_engine = create_engine(
            engine.url, pool_size=1, max_overflow=0, pool_timeout=5,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5,
                          "options": "-c timezone=utc -c client_encoding=UTF8"},
        )
        supervisor.session_factory = sessionmaker(bind=supervision_engine)
    app.state.mission_supervision = supervisor
    task = asyncio.create_task(supervisor.run(), name="mission-supervision")
    try:
        yield
    finally:
        supervisor.stop()
        try:
            await task
        finally:
            if supervision_engine is not None:
                supervision_engine.dispose()


def supervision_health(app: Any) -> dict[str, Any]:
    supervisor = getattr(app.state, "mission_supervision", None)
    return supervisor.status() if supervisor else {"enabled": False, "running": False}
