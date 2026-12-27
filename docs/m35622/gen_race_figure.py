"""m35622 A/B race demonstration: pre-fix vs post-fix scheduler dispatch.

Runs the *identical* concurrent load (8 due schedules, 16 dispatch threads,
50 ms inter-tick scheduler latency) against:

  * ``OldRacyService`` — the pre-fix ``dispatch_due_schedules`` logic,
    verbatim from git HEAD, with a documented latency hook between the due
    decision and the claim (the real-world condition that widens the race
    window: a slow scheduler tick);
  * ``FixedService`` — the patched module (due decision and running-set
    reservation in one critical section).

Outputs:
  * ``race_ab_results.json`` — per-schedule execution counts (zero-hand-copy
    source for the mission report);
  * ``race_ab_figure.png``   — grouped bar chart, old vs new.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def _install_croniter_stub() -> None:
    try:
        import croniter  # noqa: F401
        return
    except ImportError:
        pass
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


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_install_croniter_stub()

# Pre-fix module straight from git HEAD (the fix is uncommitted in the worktree).
subprocess.run(
    ["git", "show", f"HEAD:backend/services/scheduler_service.py"],
    cwd=REPO, check=True, stdout=open(HERE / "_ss_old.py", "w", encoding="utf-8"),
)
ss_old = _load("ss_old", HERE / "_ss_old.py")
ss_new = _load("ss_new", REPO / "backend" / "services" / "scheduler_service.py")

N_SCHEDULES = 8
N_THREADS = 16
TICKS = 3
LATENCY = 0.05  # scheduler latency between due decision and claim (s)


class OldRacyService(ss_old.SchedulerService):
    """Pre-fix dispatch logic verbatim + documented latency hook."""

    def __init__(self, storage: Path):
        storage.mkdir(parents=True, exist_ok=True)
        ss_old.SCHEDULE_FILE = storage / "schedules.json"
        ss_old.EXECUTION_FILE = storage / "executions.json"
        super().__init__()

    def _execute_task(self, schedule):
        return {"ok": True, "name": schedule.name}  # instant task

    def dispatch_due_schedules(self) -> int:
        # ── pre-fix logic (git HEAD), latency hook marked ──────────────
        now = ss_old._now()
        due: list[str] = []
        with self._lock:
            for schedule in self.schedules.values():
                if not schedule.enabled or schedule.id in self._running or not schedule.next_run:
                    continue
                try:
                    if datetime.fromisoformat(schedule.next_run) <= now:
                        due.append(schedule.id)
                except ValueError:
                    schedule.next_run = schedule._calculate_next_run()
            self._save_locked()
        for schedule_id in due:
            time.sleep(LATENCY)  # ← scheduler latency hook (widens race window)
            self.trigger_schedule(schedule_id)
        return len(due)


class FixedService(ss_new.SchedulerService):
    def __init__(self, storage: Path):
        storage.mkdir(parents=True, exist_ok=True)
        ss_new.SCHEDULE_FILE = storage / "schedules.json"
        ss_new.EXECUTION_FILE = storage / "executions.json"
        super().__init__()

    def _execute_task(self, schedule):
        return {"ok": True, "name": schedule.name}  # instant task


def _make_due(service, module, i: int):
    schedule = service.create_schedule(
        f"load{i}", "batch_inference", "0 0 * * *",
        {"model_id": 1, "dataset_id": 1},
    )
    schedule.next_run = (module._now() - timedelta(seconds=1)).isoformat()
    return schedule


def _wait_quiescent(service, module, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    terminal = {module.TaskStatus.COMPLETED, module.TaskStatus.FAILED, module.TaskStatus.CANCELLED}
    while time.monotonic() < deadline:
        with service._lock:
            running = bool(service._running)
            pending = any(
                r.status not in terminal
                for records in service.executions.values()
                for r in records
            )
        if not running and not pending:
            return
        time.sleep(0.005)
    raise RuntimeError("not quiescent")


def run_load(service_cls, module, storage: Path) -> dict:
    storage.mkdir(parents=True, exist_ok=True)
    for name in ("schedules.json", "executions.json"):  # no stale state between A/B runs
        (storage / name).unlink(missing_ok=True)
    service = service_cls(storage)
    schedules = [_make_due(service, module, i) for i in range(N_SCHEDULES)]
    barrier = threading.Barrier(N_THREADS)

    def worker():
        barrier.wait()
        for _ in range(TICKS):
            service.dispatch_due_schedules()
            time.sleep(0.001)

    threads = [threading.Thread(target=worker) for _ in range(N_THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    _wait_quiescent(service, module)
    counts = {f"load{i}": len(service.executions[s.id]) for i, s in enumerate(schedules)}
    return {
        "per_schedule": counts,
        "total_dispatches": sum(counts.values()),
        "double_dispatched": sum(1 for v in counts.values() if v > 1),
        "completed": sum(
            1 for records in service.executions.values() for r in records
            if r.status == module.TaskStatus.COMPLETED
        ),
    }


def main() -> None:
    old = run_load(OldRacyService, ss_old, HERE / "_ab_old")
    new = run_load(FixedService, ss_new, HERE / "_ab_new")
    results = {
        "mission_id": 35622,
        "load": {"schedules": N_SCHEDULES, "threads": N_THREADS, "ticks_per_thread": TICKS,
                 "latency_seconds": LATENCY},
        "pre_fix": old,
        "post_fix": new,
    }
    (HERE / "race_ab_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))

    names = list(old["per_schedule"].keys())
    x = range(len(names))
    width = 0.38
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
    b1 = ax.bar([i - width / 2 for i in x], [old["per_schedule"][n] for n in names],
                width, label="pre-fix (racy)", color="#d6604d")
    b2 = ax.bar([i + width / 2 for i in x], [new["per_schedule"][n] for n in names],
                width, label="post-fix (atomic claim)", color="#4d8fd6")
    for rect in list(b1) + list(b2):
        h = rect.get_height()
        if h > 1:
            rect.set_facecolor("#a33")
    ax.axhline(1, color="k", lw=0.8, ls="--", alpha=0.6)
    ax.text(len(names) - 0.4, 1.06, "expected: exactly 1", ha="right", fontsize=8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(names, fontsize=8)
    ax.set_ylabel("dispatches per schedule")
    ax.set_title(
        f"Concurrent dispatch: {N_THREADS} threads x {TICKS} ticks, {LATENCY * 1000:.0f} ms tick latency\n"
        f"pre-fix double-dispatched {old['double_dispatched']}/{N_SCHEDULES} schedules "
        f"({old['total_dispatches']} dispatches); post-fix {new['double_dispatched']}/{N_SCHEDULES} "
        f"({new['total_dispatches']} dispatches)")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "race_ab_figure.png")
    print("figure written:", HERE / "race_ab_figure.png")

    # self-clean scratch state (regenerated on every run)
    (HERE / "_ss_old.py").unlink(missing_ok=True)
    for d in (HERE / "_ab_old", HERE / "_ab_new"):
        for f in d.glob("*.json"):
            f.unlink(missing_ok=True)
        d.rmdir(ignore_errors=True)


if __name__ == "__main__":
    main()
