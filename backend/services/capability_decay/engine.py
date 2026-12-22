"""DecayEngine — orchestrator for capability decay monitoring (m34605).

Wires together: evidence registry (JSON store) + four decay triggers +
auto-revalidator + dashboard. The engine is domain-agnostic: capabilities,
baselines and criteria are injected at registration; nothing ship-specific
lives here.

Usage
-----
    engine = DecayEngine(store_dir)
    engine.register("cap.alpha", level="REAL",
                    baseline={"value": 0.7468241328124271},
                    criteria={"value": {"tolerance": 1e-6}},
                    revalidation={"kind": "command",
                                  "cmd": [sys.executable, "case.py"]},
                    code_files=["case.py"])
    engine.run_cycle()          # scan -> revalidate flagged -> dashboard
    engine.start_watcher(1.0)   # background loop (daemon thread)

Threading: the registry is guarded by an RLock; the watcher is a daemon
thread that never dies on a cycle error.
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .dashboard import build_snapshot
from .fingerprint import code_hash, default_env_provider, merge_code_hash
from .registry import (
    PERIODIC_INTERVAL_DAYS,
    CapabilityRegistry,
    iso,
    utcnow,
)
from .revalidator import (
    DecayEvent,
    RevalidationResult,
    compare_metrics,
    run_command_case,
)
from .triggers import scan_all


class DecayEngine:
    def __init__(
        self,
        store_dir: Path | str,
        fingerprint_provider: Optional[Callable[[], Dict[str, Any]]] = None,
        periodic_interval_days: float = PERIODIC_INTERVAL_DAYS,
        revalidate_cooldown_seconds: float = 60.0,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self.registry = CapabilityRegistry(Path(store_dir))
        self.provider = fingerprint_provider or default_env_provider()
        self.periodic_interval_days = float(periodic_interval_days)
        self.revalidate_cooldown_seconds = float(revalidate_cooldown_seconds)
        self._clock = clock or utcnow
        self._watcher: Optional[threading.Thread] = None
        self._stop = threading.Event()

    # ── time ───────────────────────────────────────────────────────
    def _now(self) -> datetime:
        return self._clock()

    # ── fingerprint ────────────────────────────────────────────────
    def current_fingerprint(self, record: Dict[str, Any]) -> Dict[str, Any]:
        env = dict(self.provider())
        code_files = record.get("code_files") or []
        env["code_sha256"] = code_hash(code_files) if code_files else None
        return env

    # ── registration ───────────────────────────────────────────────
    def register(
        self,
        capability_id: str,
        level: str,
        baseline: Dict[str, float],
        criteria: Dict[str, Dict[str, float]],
        revalidation: Dict[str, Any],
        code_files: Optional[List[str]] = None,
        artifact: Optional[str] = None,
        artifact_sha256: Optional[str] = None,
        verified_at: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        fp = self.current_fingerprint({"code_files": code_files or []})
        return self.registry.register(
            capability_id=capability_id,
            level=level,
            baseline=baseline,
            criteria=criteria,
            revalidation=revalidation,
            env_fingerprint=fp,
            code_files=code_files,
            artifact=artifact,
            artifact_sha256=artifact_sha256,
            verified_at=verified_at,
        )

    # ── detection ──────────────────────────────────────────────────
    def scan(self, now: Optional[datetime] = None) -> List[DecayEvent]:
        now = now or self._now()
        records = self.registry.all()
        fps = {rec["capability_id"]: self.current_fingerprint(rec) for rec in records}
        events = scan_all(records, fps, now, self.periodic_interval_days)
        for e in events:
            self.registry.append_event({"type": "decay_detected", **e.to_dict()})
        return events

    # ── revalidation ───────────────────────────────────────────────
    def _in_cooldown(self, record: Dict[str, Any], now: datetime) -> bool:
        last = record.get("last_revalidated_at")
        if not last:
            return False
        try:
            from .registry import parse_iso

            last_dt = parse_iso(last)
        except Exception:
            return False
        return last_dt is not None and (now - last_dt) < timedelta(
            seconds=self.revalidate_cooldown_seconds
        )

    def revalidate(
        self, capability_id: str, now: Optional[datetime] = None
    ) -> RevalidationResult:
        now = now or self._now()
        rec = self.registry.get(capability_id)
        if rec is None:
            raise KeyError(f"capability not registered: {capability_id}")

        # Re-scan this capability so the revalidation record carries the
        # triggers that are actually firing right now.
        from .triggers import scan_capability

        fp = self.current_fingerprint(rec)
        triggers = sorted(
            {e.trigger for e in scan_capability(rec, fp, now, self.periodic_interval_days)}
        )

        try:
            metrics = run_command_case(rec["revalidation"], cwd=str(self.registry.store_dir))
            passed, deviations, detail = compare_metrics(
                metrics, rec["baseline"], rec["criteria"]
            )
        except Exception as exc:  # execution error == failed revalidation
            metrics, passed, deviations = {}, False, {}
            detail = f"verification case execution failed: {exc}"

        result = RevalidationResult(
            capability_id=capability_id,
            passed=passed,
            metrics=metrics,
            baseline=dict(rec["baseline"]),
            deviations=deviations,
            detail=detail,
            finished_at=now,
        )

        fp = self.current_fingerprint(rec)
        if passed:
            rec["status"] = "VERIFIED"
            rec["verification"]["verified_at"] = iso(now)
            rec["verification"]["env_fingerprint"] = fp
            rec["last_revalidated_at"] = iso(now)
            rec.setdefault("decay_history", []).append(
                {"at": iso(now), "trigger": triggers, "outcome": "PASS", "detail": detail}
            )
            self.registry.resolve_repair_tasks(capability_id, now)
        else:
            rec["status"] = "DECAYED"
            # The fingerprint tracks *the world the last revalidation attempt
            # ran in* (not the last successful one): a subsequent fix must
            # re-trigger detection, and a permanently broken capability must
            # not hot-loop revalidation. ``verified_at`` is deliberately NOT
            # touched — it stays at the last *successful* verification.
            rec["verification"]["env_fingerprint"] = fp
            rec["last_revalidated_at"] = iso(now)
            rec.setdefault("decay_history", []).append(
                {"at": iso(now), "trigger": triggers, "outcome": "FAIL", "detail": detail}
            )
            self.registry.open_repair_task(
                capability_id, "revalidation_failed", triggers, detail, now
            )
        self.registry.save()
        self.registry.append_event({"type": "revalidation", **result.to_dict()})
        return result

    # ── cycle / dashboard ──────────────────────────────────────────
    def run_cycle(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        now = now or self._now()
        events = self.scan(now)
        flagged: List[str] = []
        for e in events:
            if e.capability_id not in flagged:
                flagged.append(e.capability_id)
        results: List[RevalidationResult] = []
        for cap_id in flagged:
            rec = self.registry.get(cap_id)
            if rec is None or self._in_cooldown(rec, now):
                continue
            results.append(self.revalidate(cap_id, now))
        return {
            "events": [e.to_dict() for e in events],
            "revalidations": [r.to_dict() for r in results],
            "dashboard": self.dashboard(now),
        }

    def dashboard(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        return build_snapshot(
            self.registry.all(), self.registry.repair_tasks(), now or self._now()
        )

    def events(self, limit: int = 500) -> List[Dict[str, Any]]:
        return self.registry.read_events(limit)

    # ── watcher ────────────────────────────────────────────────────
    def start_watcher(self, interval: float = 1.0) -> None:
        if self._watcher is not None and self._watcher.is_alive():
            return
        self._stop.clear()

        def _loop() -> None:
            while not self._stop.is_set():
                try:
                    self.run_cycle()
                except Exception:  # the watcher must never die
                    pass
                self._stop.wait(interval)

        self._watcher = threading.Thread(
            target=_loop, daemon=True, name="decay-watcher"
        )
        self._watcher.start()

    def stop_watcher(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._watcher is not None:
            self._watcher.join(timeout)
            self._watcher = None
