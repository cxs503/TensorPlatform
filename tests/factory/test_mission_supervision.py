"""Real PostgreSQL lease settlement and resident-loop recovery checks."""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import threading

import pytest
from sqlalchemy import text

from mission_goals import regression_goal

from services.mission_supervision import MissionSupervisor, mission_supervision_lifespan


def _supervisor(factory, **kwargs):
    from api.tensor_missions import write_mission_supervision_event
    return MissionSupervisor(factory["sessions"], event_writer=write_mission_supervision_event,
                             **kwargs)


def _mission(factory, *, ident=2, worker=3):
    client, headers = factory["client"], factory["headers"]
    created = client.post("/api/v1/tensor/missions", headers=headers(ident), json={
        "goal": regression_goal(
            "Settle each expired claim once even with concurrent supervisors.",
            test_concurrent_supervisors_settle_each_claim_once,
        ),
        "repo": "factory-project", "runner": "native",
    })
    assert created.status_code == 200, created.text
    mid = created.json()["id"]
    claim = client.post("/api/v1/tensor/missions/claim", headers=headers(worker), json={
        "agent_id": f"supervision-test-{worker}", "mission_id": mid, "runner": "native",
    })
    assert claim.status_code == 200 and claim.json()["claimed"], claim.text
    token = claim.json()["mission"]["claim_token"]
    started = client.post(f"/api/v1/tensor/missions/{mid}/start", headers=headers(worker),
                          json={"claim_token": token})
    assert started.status_code == 200, started.text
    return mid, token


def _age(factory, mid):
    with factory["engine"].begin() as db:
        db.execute(text("""
            UPDATE tensor_dev_missions
            SET heartbeat_at=now()-interval '10 minutes',
                result=CAST(:result AS jsonb)
            WHERE id=:mid
        """), {"mid": mid, "result": json.dumps({
            "progress": {"tool_calls": 7, "tokens": 120, "wall_seconds": 90}})})


def _row(factory, mid):
    with factory["engine"].connect() as db:
        return dict(db.execute(text("SELECT * FROM tensor_dev_missions WHERE id=:mid"),
                               {"mid": mid}).mappings().one())


def test_idle_queue_is_supervised_without_another_claim_request(factory):
    mid, token = _mission(factory)
    _age(factory, mid)
    supervisor = _supervisor(factory)
    assert supervisor.sweep_once() == 1
    row = _row(factory, mid)
    assert row["status"] == "failed"
    assert row["claim_token"] is None
    assert row["fail_stage"] == "agent_lost"
    assert row["budget_used"]["tool_calls"] == 7
    assert row["result"]["source"] == "resident_supervisor"
    assert supervisor.sweep_once() == 0
    with factory["engine"].connect() as db:
        assert db.execute(text("SELECT count(*) FROM mission_lifecycle_log WHERE mission_id=:mid"),
                          {"mid": mid}).scalar_one() == 1
        assert db.execute(text("SELECT status FROM tensor_agent_sessions WHERE id=:sid"),
                          {"sid": row["session_id"]}).scalar_one() == "failed"
    # An old process cannot renew or complete the settled claim.
    for endpoint, payload in (("heartbeat", {}), ("complete", {"status": "failed"})):
        response = factory["client"].post(
            f"/api/v1/tensor/missions/{mid}/{endpoint}",
            headers=factory["headers"](3), json={"claim_token": token, **payload})
        assert response.status_code == 403


def test_supervisor_preserves_live_claims_and_human_decision_states(factory):
    active, _ = _mission(factory)
    suspended, _ = _mission(factory)
    paused = factory["client"].post(
        f"/api/v1/tensor/missions/{suspended}/suspend", headers=factory["headers"](1),
        json={"reason": "Wait for a maintainer decision"})
    assert paused.status_code == 200, paused.text
    awaiting, _ = _mission(factory)
    with factory["engine"].begin() as db:
        db.execute(text("""
            UPDATE tensor_dev_missions SET status='awaiting_acceptance', claim_token=NULL
            WHERE id=:mid
        """), {"mid": awaiting})
    _age(factory, suspended)
    _age(factory, awaiting)
    assert _supervisor(factory).sweep_once() == 0
    assert [_row(factory, mid)["status"] for mid in (active, suspended, awaiting)] == [
        "running", "suspended", "awaiting_acceptance"]


def test_concurrent_supervisors_settle_each_claim_once(factory):
    mid, _ = _mission(factory)
    _age(factory, mid)
    with ThreadPoolExecutor(max_workers=2) as pool:
        counts = list(pool.map(lambda _: _supervisor(factory).sweep_once(), range(2)))
    assert sum(counts) == 1
    with factory["engine"].connect() as db:
        assert db.execute(text("SELECT count(*) FROM mission_lifecycle_log WHERE mission_id=:mid"),
                          {"mid": mid}).scalar_one() == 1


def test_sweep_skips_a_claim_being_renewed(factory):
    mid, _ = _mission(factory)
    _age(factory, mid)
    with factory["sessions"]() as heartbeat:
        heartbeat.execute(text("SELECT id FROM tensor_dev_missions WHERE id=:mid FOR UPDATE"),
                          {"mid": mid})
        assert _supervisor(factory).sweep_once() == 0
        heartbeat.execute(text("UPDATE tensor_dev_missions SET heartbeat_at=now() WHERE id=:mid"),
                          {"mid": mid})
        heartbeat.commit()
    assert _supervisor(factory).sweep_once() == 0
    assert _row(factory, mid)["status"] == "running"


def test_failed_audit_rolls_back_lease_settlement(factory, monkeypatch):
    from api import tensor_missions

    mid, token = _mission(factory)
    _age(factory, mid)

    def unavailable(*args, **kwargs):
        raise RuntimeError("simulated audit outage")

    monkeypatch.setattr(tensor_missions, "insert_event_row", unavailable)
    with pytest.raises(RuntimeError, match="audit outage"):
        _supervisor(factory).sweep_once()
    row = _row(factory, mid)
    assert row["status"] == "running" and str(row["claim_token"]) == token
    with factory["engine"].connect() as db:
        assert db.execute(text("SELECT count(*) FROM mission_lifecycle_log WHERE mission_id=:mid"),
                          {"mid": mid}).scalar_one() == 0


def test_claim_reaping_keeps_startup_grace_and_tenant_scope(factory, monkeypatch):
    from api import tensor_missions

    mid, _ = _mission(factory, ident=7, worker=6)
    _age(factory, mid)
    monkeypatch.setattr(tensor_missions, "_CLAIM_REAP_BOOT_AT", datetime.now(timezone.utc))
    client, headers = factory["client"], factory["headers"]
    claim = lambda ident: client.post("/api/v1/tensor/missions/claim", headers=headers(ident),
                                     json={"agent_id": "idle-observer", "runner": "native"}).json()
    assert claim(6)["reaped"] == []
    monkeypatch.setattr(tensor_missions, "_CLAIM_REAP_BOOT_AT",
                        datetime.now(timezone.utc) - timedelta(minutes=6))
    assert claim(3)["reaped"] == []
    assert _row(factory, mid)["status"] == "running"
    assert claim(6)["reaped"] == [mid]


def test_batch_limit_and_missing_legacy_heartbeat(factory):
    first, _ = _mission(factory)
    second, _ = _mission(factory)
    for mid in (first, second):
        _age(factory, mid)
    with factory["engine"].begin() as db:
        db.execute(text("""
            UPDATE tensor_dev_missions SET heartbeat_at=NULL,
                created_at=now()-interval '20 minutes' WHERE id=:mid
        """), {"mid": first})
    supervisor = _supervisor(factory, batch_limit=1)
    assert supervisor.sweep_once() == 1
    assert supervisor.sweep_once() == 1
    assert supervisor.sweep_once() == 0


def test_claim_respects_supervisor_recovery_grace_after_database_failure(factory, monkeypatch):
    from api import tensor_missions

    mid, _ = _mission(factory)
    _age(factory, mid)
    monkeypatch.setattr(tensor_missions, "_CLAIM_REAP_BOOT_AT",
                        datetime.now(timezone.utc) - timedelta(minutes=6))
    clock = [0.0]
    supervisor = _supervisor(factory, enabled=True, poll_seconds=0.01,
                                   boot_grace_seconds=10, clock=lambda: clock[0])
    database_up = threading.Event()
    actual_probe = supervisor.probe_connection

    def unavailable():
        raise RuntimeError("simulated database outage")

    monkeypatch.setattr(supervisor, "sweep_once", unavailable)
    def probe():
        if not database_up.is_set():
            raise RuntimeError("database still unavailable")
        actual_probe()

    monkeypatch.setattr(supervisor, "probe_connection", probe)
    monkeypatch.setattr(factory["client"].app.state, "mission_supervision", supervisor)
    def claim():
        response = factory["client"].post(
            "/api/v1/tensor/missions/claim", headers=factory["headers"](3),
            json={"agent_id": "recovery-observer", "runner": "native"})
        assert response.status_code == 200, response.text
        return response.json()

    async def observe_failure():
        clock[0] = 10
        task = asyncio.create_task(supervisor.run())
        try:
            async def wait_until(predicate):
                while not predicate():
                    await asyncio.sleep(0.01)
            await asyncio.wait_for(wait_until(lambda: supervisor.consecutive_failures), 2)
            # Even a long outage must not consume the reconnect grace period.
            clock[0] = 1000
            assert supervisor.status()["recovering_database"] is True
            assert claim()["reaped"] == []
            database_up.set()
            await asyncio.wait_for(wait_until(
                lambda: not supervisor.status()["recovering_database"]), 2)
            assert supervisor.status()["warming_up"] is True
            assert claim()["reaped"] == []
            clock[0] = 1009
            assert claim()["reaped"] == []
            assert _row(factory, mid)["status"] == "running"
        finally:
            supervisor.stop()
            await task

    asyncio.run(observe_failure())
    clock[0] = 1010
    assert claim()["reaped"] == [mid]


def test_resident_health_and_lifecycle_routes_are_connected(factory):
    client, headers = factory["client"], factory["headers"]
    health = client.get("/api/v1/health").json()["mission_supervision"]
    assert health["enabled"] is False and health["running"] is False
    assert health["lease_timeout_seconds"] == 240
    assert client.get("/api/v1/tensor/missions/suspended", headers=headers(1)).status_code == 200


def test_enabled_lifespan_supervises_idle_work_and_shuts_down(factory, monkeypatch):
    from fastapi import FastAPI
    from api.tensor_missions import write_mission_supervision_event

    mid, _ = _mission(factory)
    _age(factory, mid)
    monkeypatch.setenv("TP_MISSION_SUPERVISION_ENABLED", "true")
    app = FastAPI()

    async def exercise():
        async with mission_supervision_lifespan(app, event_writer=write_mission_supervision_event):
            supervisor = app.state.mission_supervision
            # Advance the monotonic clock instead of waiting five minutes.
            supervisor.clock = lambda: float("inf")
            supervisor.poll_seconds = 0.01
            async def wait_for_sweep():
                while not supervisor.completed_sweeps:
                    await asyncio.sleep(0.01)
            await asyncio.wait_for(wait_for_sweep(), 5)
            assert supervisor.reaped_count == 1
            assert _row(factory, mid)["status"] == "failed"
        assert not app.state.mission_supervision.running

    asyncio.run(exercise())


def test_loop_retries_after_failure_without_overlapping_or_losing_shutdown(monkeypatch):
    clock = [0.0]
    entered = threading.Event()
    release = threading.Event()
    connection_available = threading.Event()
    supervisor = MissionSupervisor(None, enabled=True, poll_seconds=0.01,
                                   boot_grace_seconds=10, clock=lambda: clock[0])
    calls = []

    def sweep():
        calls.append(len(calls))
        if len(calls) == 1:
            raise RuntimeError("temporary database outage")
        entered.set()
        assert release.wait(3)
        return 2

    monkeypatch.setattr(supervisor, "sweep_once", sweep)
    def probe():
        if not connection_available.is_set():
            raise RuntimeError("temporary database outage")

    monkeypatch.setattr(supervisor, "probe_connection", probe)

    async def exercise():
        task = asyncio.create_task(supervisor.run())
        try:
            await asyncio.sleep(0.03)
            assert calls == []  # startup grace protects reconnecting workers
            clock[0] = 10
            for _ in range(100):
                if supervisor.consecutive_failures:
                    break
                await asyncio.sleep(0.01)
            assert supervisor.last_error == "RuntimeError"
            await asyncio.sleep(0.03)
            assert len(calls) == 1  # outage probes cannot settle claims
            clock[0] = 1000
            connection_available.set()
            for _ in range(100):
                if not supervisor.status()["recovering_database"]:
                    break
                await asyncio.sleep(0.01)
            assert supervisor.status()["warming_up"] is True
            assert len(calls) == 1
            clock[0] = 1009
            await asyncio.sleep(0.03)
            assert len(calls) == 1  # full grace after observed recovery
            clock[0] = 1010
            assert await asyncio.to_thread(entered.wait, 2)
            await asyncio.sleep(0.03)
            assert len(calls) == 2  # a slow sweep does not start another sweep
            supervisor.stop()
            assert not task.done()  # shutdown waits for the current transaction
            release.set()
            await asyncio.wait_for(task, 2)
            assert not supervisor.running
            assert supervisor.completed_sweeps == 1 and supervisor.reaped_count == 2
            assert supervisor.last_error is None and supervisor.consecutive_failures == 0
        finally:
            release.set()
            supervisor.stop()
            await task

    asyncio.run(exercise())
