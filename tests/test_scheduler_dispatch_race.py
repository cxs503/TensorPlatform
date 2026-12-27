"""Race-condition regression tests for the persistent platform scheduler.

Anchor: m35622 — TensorPlatform 任务调度竞态修复（running 态任务不被重复派发）。

Defect fixed: ``SchedulerService.dispatch_due_schedules`` collected the due
list under the service lock but called ``trigger_schedule`` *outside* it.  A
stale due-list could therefore re-claim a schedule that a concurrent caller
had already dispatched and finished — the same running task dispatched twice.
The fix moves the running-set reservation into the same critical section as
the due decision (``_claim_locked``).

Coverage:
  * unit: concurrent ``dispatch_due_schedules`` callers dispatch a due
    schedule exactly once;
  * unit: ``trigger_schedule`` racing ``dispatch_due_schedules`` yields one
    execution;
  * unit: a running schedule is never re-dispatched, and the slot is
    released after completion (no permanent lockout);
  * integration: many schedules x many concurrent dispatch/trigger callers —
    every schedule runs exactly once, all executions complete, and the
    running set drains to empty.

The service is exercised through a subclass that overrides ``_execute_task``
with a sleep, so no database or model assets are required.
"""
from __future__ import annotations

import importlib.util
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_MODULE_PATH = _REPO_ROOT / "backend" / "services" / "scheduler_service.py"


def _install_croniter_stub() -> None:
    """Provide a minimal croniter double when the real package is absent.

    The race fix is independent of cron semantics; the stub only needs to
    satisfy ``croniter.croniter(expr, start).get_next(datetime)`` and
    ``croniter.croniter.is_valid(expr)``.  Real croniter is preferred when
    installed (e.g. inside the backend container).
    """
    try:
        import croniter  # noqa: F401
        return
    except ImportError:
        pass

    import sys
    from types import ModuleType

    class _FakeCroniter:
        @classmethod
        def is_valid(cls, expression: str) -> bool:
            return len(str(expression).split()) == 5

        def __init__(self, expression: str, start=None):
            self._start = start or datetime.now()

        def get_next(self, kind):
            return self._start + timedelta(minutes=1)

    module = ModuleType("croniter")
    module.croniter = _FakeCroniter
    sys.modules["croniter"] = module


def _load_scheduler_module():
    _install_croniter_stub()
    spec = importlib.util.spec_from_file_location("scheduler_service_under_test", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ss = _load_scheduler_module()


class _TestSchedulerService(ss.SchedulerService):
    """Scheduler whose task body is a sleep — no DB, no model assets."""

    def __init__(self, work_seconds: float = 0.02):
        super().__init__()
        self.work_seconds = work_seconds
        self.task_starts = 0
        self._starts_lock = threading.Lock()

    def _execute_task(self, schedule):  # noqa: D401 - test double
        with self._starts_lock:
            self.task_starts += 1
        if self.work_seconds:
            time.sleep(self.work_seconds)
        return {"ok": True, "name": schedule.name}


@pytest.fixture()
def service(tmp_path, monkeypatch):
    monkeypatch.setattr(ss, "SCHEDULE_FILE", tmp_path / "schedules.json")
    monkeypatch.setattr(ss, "EXECUTION_FILE", tmp_path / "executions.json")
    return _TestSchedulerService()


def _make_due(service, name: str = "t") -> ss.Schedule:
    schedule = service.create_schedule(
        name, ss.TaskType.BATCH_INFERENCE.value, "0 0 * * *",
        {"model_id": 1, "dataset_id": 1},
    )
    # Force the schedule to be immediately due.
    schedule.next_run = (ss._now() - timedelta(seconds=1)).isoformat()
    return schedule


def _wait_quiescent(service, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    terminal = {ss.TaskStatus.COMPLETED, ss.TaskStatus.FAILED, ss.TaskStatus.CANCELLED}
    while time.monotonic() < deadline:
        with service._lock:
            running = bool(service._running)
            pending = any(
                record.status not in terminal
                for records in service.executions.values()
                for record in records
            )
        if not running and not pending:
            return
        time.sleep(0.005)
    pytest.fail("scheduler did not reach a quiescent state in time")


def _execution_counts(service) -> dict:
    return {sid: len(records) for sid, records in service.executions.items()}


# ── unit: concurrent dispatch_due_schedules ────────────────────────────────

def test_concurrent_dispatch_due_dispatches_each_schedule_once(service):
    schedules = [_make_due(service, name=f"s{i}") for i in range(4)]
    barrier = threading.Barrier(16)

    def worker():
        barrier.wait()
        service.dispatch_due_schedules()

    threads = [threading.Thread(target=worker) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    _wait_quiescent(service)

    counts = _execution_counts(service)
    assert counts == {s.id: 1 for s in schedules}, f"double dispatch detected: {counts}"
    assert service.task_starts == 4
    assert not service._running


def test_dispatch_and_manual_trigger_race_yields_single_execution(service):
    schedule = _make_due(service)
    barrier = threading.Barrier(2)
    results = []
    results_lock = threading.Lock()

    def dispatch_worker():
        barrier.wait()
        results_lock.acquire()
        results.append(service.dispatch_due_schedules())
        results_lock.release()

    def trigger_worker():
        barrier.wait()
        for _ in range(5):
            service.trigger_schedule(schedule.id)

    t1 = threading.Thread(target=dispatch_worker)
    t2 = threading.Thread(target=trigger_worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    _wait_quiescent(service)

    assert len(service.executions[schedule.id]) == 1
    assert service.task_starts == 1


def test_running_schedule_not_redispatched_and_slot_released(service):
    service.work_seconds = 0.25
    schedule = _make_due(service)

    started = service.dispatch_due_schedules()
    assert started == 1
    # While the task is running, repeated dispatch ticks must not re-dispatch.
    for _ in range(5):
        assert service.dispatch_due_schedules() == 0
        service.trigger_schedule(schedule.id)
    assert len(service.executions[schedule.id]) == 1

    _wait_quiescent(service)
    assert service.executions[schedule.id][0].status == ss.TaskStatus.COMPLETED
    assert not service._running

    # Slot released: once finished, the schedule may be dispatched again.
    schedule.next_run = (ss._now() - timedelta(seconds=1)).isoformat()
    assert service.dispatch_due_schedules() == 1
    _wait_quiescent(service)
    assert len(service.executions[schedule.id]) == 2
    assert service.task_starts == 2


def test_trigger_unknown_schedule_returns_error(service):
    result = service.trigger_schedule("schedule_does_not_exist")
    assert result == {"error": "Schedule not found"}


def test_stale_due_list_cannot_redispatch_completed_task(service):
    """A due decision made before a concurrent dispatch must not re-claim.

    Simulates scheduler latency between the due decision and the claim by
    wrapping ``trigger_schedule``: the first dispatch tick claims X and
    finishes instantly, the second tick (delayed 0.1 s, i.e. its due decision
    was made while X was still unclaimed) then re-claims X from its stale
    due-list.  The fixed code claims inside the same critical section as the
    due decision, so the second tick's scan sees X reserved (or already
    advanced past its due time) and skips it.
    """
    service.work_seconds = 0.0
    schedule = _make_due(service)
    original = service.trigger_schedule
    call_state = {"n": 0}
    call_lock = threading.Lock()

    def slow_trigger(schedule_id):
        with call_lock:
            call_state["n"] += 1
            n = call_state["n"]
        if n == 1:
            # First tick: its due decision is made, then latency before the
            # claim.  The second tick collects its (stale) due-list while the
            # first is still sleeping and claims X first; when the first
            # tick's delayed claim lands, X has already finished -> re-claim.
            time.sleep(0.1)
        return original(schedule_id)

    service.trigger_schedule = slow_trigger  # instance attr shadows the method

    barrier = threading.Barrier(2)

    def worker():
        barrier.wait()
        service.dispatch_due_schedules()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    _wait_quiescent(service)

    assert len(service.executions[schedule.id]) == 1, (
        "stale due-list re-dispatched an already-completed task"
    )
    assert service.task_starts == 1


# ── integration: concurrent scheduling under load ──────────────────────────

def test_concurrent_scheduling_many_schedules_each_exactly_once(service):
    n_schedules = 8
    n_threads = 24
    schedules = [_make_due(service, name=f"load{i}") for i in range(n_schedules)]
    barrier = threading.Barrier(n_threads)
    stop = threading.Event()

    def dispatch_worker():
        barrier.wait()
        while not stop.is_set():
            service.dispatch_due_schedules()
            time.sleep(0.002)

    def trigger_worker():
        # Manual trigger is a one-shot "run now" semantic (not cron-gated);
        # fire it once per schedule so it races the cron dispatch path.
        barrier.wait()
        for schedule in schedules:
            service.trigger_schedule(schedule.id)

    threads = []
    for i in range(n_threads):
        target = dispatch_worker if i % 2 == 0 else trigger_worker
        threads.append(threading.Thread(target=target))
    for t in threads:
        t.start()
    time.sleep(0.4)  # hammer the scheduler while tasks are in flight
    stop.set()
    for t in threads:
        t.join()
    _wait_quiescent(service)

    counts = _execution_counts(service)
    assert counts == {s.id: 1 for s in schedules}, f"double dispatch detected: {counts}"
    assert service.task_starts == n_schedules
    for records in service.executions.values():
        assert all(r.status == ss.TaskStatus.COMPLETED for r in records)
    assert not service._running
