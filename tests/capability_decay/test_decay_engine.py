"""Tests for the capability decay monitoring & auto-revalidation engine (m34605).

Acceptance criteria under test (P9013W3-N02):
- (a) test_decay_detection_code_change        : detected + revalidated < 60 s
- (b) test_decay_detection_dependency_update  : detected + revalidated < 60 s
- (c) test_decay_detection_environment_drift  : detected + revalidated < 60 s
- (d) test_auto_revalidation_pass             : timestamp auto-refreshed
- (e) test_auto_revalidation_fail             : auto-marked DECAYED + repair task
- (f) test_decay_dashboard                    : real-time counts, accurate data
- (g) test_decay_detection_100_capabilities_under_10s : 100 caps scan < 10 s

The verification case is a *synthetic, domain-agnostic* numerical benchmark:
composite Simpson quadrature of exp(-x^2) on [0, 1] with a closed-form
reference sqrt(pi)/2 * erf(1). "Code change" means the case script file is
actually modified on disk; "dependency update" / "environment drift" are
simulated through the injectable environment-fingerprint provider.
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.capability_decay import (  # noqa: E402
    DecayEngine,
    code_hash,
    utcnow,
)

REF = math.sqrt(math.pi) / 2.0 * math.erf(1.0)  # = 0.7468241328124271
TOL = 1e-6
DETECT_TIMEOUT_S = 60.0  # acceptance: detection within 60 s of the change

CASE_TEMPLATE = '''import json, math

def simpson(f, a, b, n):
    if n % 2:
        n += 1
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += f(a + i * h) * (4 if i % 2 else 2)
    return s * h / 3.0

N = {n}
value = simpson(lambda x: math.exp(-x * x), 0.0, 1.0, N)
print(json.dumps({{"metrics": {{"value": value}}}}))
'''


class FakeEnv:
    """Injectable environment: tests mutate it to simulate upgrades/drift."""

    def __init__(self):
        self.python = "3.11.6"
        self.platform = "linux-x86_64"
        self.deps = {"case_lib": "1.0.0"}

    def provider(self):
        return {
            "python": self.python,
            "platform": self.platform,
            "deps": dict(self.deps),
        }


def write_case(path: Path, n: int = 1000) -> Path:
    path.write_text(CASE_TEMPLATE.format(n=n), encoding="utf-8")
    return path


def make_engine(tmp_path: Path, env: FakeEnv | None = None) -> DecayEngine:
    env = env or FakeEnv()
    return DecayEngine(
        tmp_path / "store",
        fingerprint_provider=env.provider,
        revalidate_cooldown_seconds=0.0,  # tests want immediate revalidation
    )


def register_case(
    engine: DecayEngine,
    tmp_path: Path,
    cap_id: str,
    level: str = "REAL",
    n: int = 1000,
    **kw,
) -> Path:
    case = write_case(tmp_path / f"{cap_id.replace('.', '_')}.py", n)
    engine.register(
        capability_id=cap_id,
        level=level,
        baseline={"value": REF},
        criteria={"value": {"tolerance": TOL}},
        revalidation={
            "kind": "command",
            "cmd": [sys.executable, str(case)],
            "timeout": 30,
        },
        code_files=[str(case)],
        artifact=str(case),
        artifact_sha256=code_hash([str(case)]),
        **kw,
    )
    return case


def wait_for_event(engine: DecayEngine, predicate, timeout_s: float = DETECT_TIMEOUT_S):
    """Poll the audit trail until an event matches; return (event, elapsed_s)."""
    t0 = time.monotonic()
    seen = set()
    while time.monotonic() - t0 < timeout_s:
        for ev in engine.events(limit=2000):
            key = json.dumps(ev, sort_keys=True, default=str)
            if key in seen:
                continue
            seen.add(key)
            if predicate(ev):
                return ev, time.monotonic() - t0
        time.sleep(0.2)
    raise AssertionError(f"no matching event within {timeout_s}s")


# ── (a) code change ─────────────────────────────────────────────────────────
def test_decay_detection_code_change(tmp_path):
    env = FakeEnv()
    engine = make_engine(tmp_path, env)
    case = register_case(engine, tmp_path, "cap.alpha")

    engine.start_watcher(interval=0.5)
    try:
        # cosmetic code change: same numerics, new source hash
        case.write_text(case.read_text() + "# cosmetic change\n", encoding="utf-8")
        ev, elapsed = wait_for_event(
            engine,
            lambda e: e.get("type") == "decay_detected"
            and e.get("capability_id") == "cap.alpha"
            and e.get("trigger") == "code_change",
        )
        assert elapsed < 60.0, f"detection took {elapsed:.1f}s >= 60s"

        # revalidation must have been triggered by the watcher
        rev, _ = wait_for_event(
            engine,
            lambda e: e.get("type") == "revalidation"
            and e.get("capability_id") == "cap.alpha",
        )
        assert rev["passed"] is True  # cosmetic change -> numerics unchanged
        assert engine.registry.get("cap.alpha")["status"] == "VERIFIED"
    finally:
        engine.stop_watcher()


# ── (b) dependency update ───────────────────────────────────────────────────
def test_decay_detection_dependency_update(tmp_path):
    env = FakeEnv()
    engine = make_engine(tmp_path, env)
    register_case(engine, tmp_path, "cap.beta")

    engine.start_watcher(interval=0.5)
    try:
        env.deps["case_lib"] = "1.1.0"  # simulate pip upgrade
        ev, elapsed = wait_for_event(
            engine,
            lambda e: e.get("type") == "decay_detected"
            and e.get("capability_id") == "cap.beta"
            and e.get("trigger") == "dependency_update",
        )
        assert "case_lib: 1.0.0 -> 1.1.0" in ev["detail"]
        assert elapsed < 60.0, f"detection took {elapsed:.1f}s >= 60s"

        rev, _ = wait_for_event(
            engine,
            lambda e: e.get("type") == "revalidation"
            and e.get("capability_id") == "cap.beta",
        )
        assert rev["passed"] is True
        assert engine.registry.get("cap.beta")["status"] == "VERIFIED"
    finally:
        engine.stop_watcher()


# ── (c) environment drift ───────────────────────────────────────────────────
def test_decay_detection_environment_drift(tmp_path):
    env = FakeEnv()
    engine = make_engine(tmp_path, env)
    register_case(engine, tmp_path, "cap.gamma")

    engine.start_watcher(interval=0.5)
    try:
        env.python = "3.12.0"  # simulate interpreter upgrade
        ev, elapsed = wait_for_event(
            engine,
            lambda e: e.get("type") == "decay_detected"
            and e.get("capability_id") == "cap.gamma"
            and e.get("trigger") == "environment_drift",
        )
        assert "python: 3.11.6 -> 3.12.0" in ev["detail"]
        assert elapsed < 60.0, f"detection took {elapsed:.1f}s >= 60s"

        rev, _ = wait_for_event(
            engine,
            lambda e: e.get("type") == "revalidation"
            and e.get("capability_id") == "cap.gamma",
        )
        assert rev["passed"] is True
    finally:
        engine.stop_watcher()


# ── (d) revalidation pass -> timestamp refreshed ───────────────────────────
def test_auto_revalidation_pass(tmp_path):
    engine = make_engine(tmp_path)
    case = register_case(engine, tmp_path, "cap.delta")
    rec = engine.registry.get("cap.delta")
    old_verified_at = rec["verification"]["verified_at"]
    old_code_hash = rec["verification"]["env_fingerprint"]["code_sha256"]

    case.write_text(case.read_text() + "# touch\n", encoding="utf-8")
    result = engine.run_cycle()

    assert any(r["capability_id"] == "cap.delta" and r["passed"] for r in result["revalidations"])
    rec = engine.registry.get("cap.delta")
    assert rec["status"] == "VERIFIED"
    assert rec["verification"]["verified_at"] > old_verified_at, "timestamp not refreshed"
    assert rec["verification"]["env_fingerprint"]["code_sha256"] != old_code_hash
    assert rec["verification"]["env_fingerprint"]["code_sha256"] == code_hash([str(case)])


# ── (e) revalidation fail -> DECAYED + repair task ──────────────────────────
def test_auto_revalidation_fail(tmp_path):
    engine = make_engine(tmp_path)
    case = register_case(engine, tmp_path, "cap.epsilon")

    # numeric code change: N=1000 -> N=4, quadrature error ~1e-4 >> tol 1e-6
    case.write_text(case.read_text().replace("N = 1000", "N = 4"), encoding="utf-8")
    result = engine.run_cycle()

    rev = next(r for r in result["revalidations"] if r["capability_id"] == "cap.epsilon")
    assert rev["passed"] is False
    assert rev["deviations"]["value"]["rel_dev"] > TOL

    rec = engine.registry.get("cap.epsilon")
    assert rec["status"] == "DECAYED"
    assert rec["decay_history"][-1]["outcome"] == "FAIL"
    assert "code_change" in rec["decay_history"][-1]["trigger"]

    tasks = engine.registry.repair_tasks(status="OPEN")
    assert len(tasks) == 1
    assert tasks[0]["capability_id"] == "cap.epsilon"
    assert tasks[0]["reason"] == "revalidation_failed"

    # repair: restore the code, next cycle re-verifies and resolves the task
    case.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
    result2 = engine.run_cycle()
    rev2 = next(r for r in result2["revalidations"] if r["capability_id"] == "cap.epsilon")
    assert rev2["passed"] is True
    assert engine.registry.get("cap.epsilon")["status"] == "VERIFIED"
    assert engine.registry.repair_tasks(status="OPEN") == []
    assert engine.registry.repair_tasks(status="RESOLVED")[0]["capability_id"] == "cap.epsilon"


# ── (f) dashboard: real-time counts, accurate data ──────────────────────────
def test_decay_dashboard(tmp_path):
    engine = make_engine(tmp_path)
    register_case(engine, tmp_path, "cap.r1")
    register_case(engine, tmp_path, "cap.r2")
    case_r3 = register_case(engine, tmp_path, "cap.r3")
    register_case(engine, tmp_path, "cap.mock1", level="MOCK")
    register_case(engine, tmp_path, "cap.stub1", level="STUB")
    register_case(engine, tmp_path, "cap.wh1", level="WITHHELD")

    # decay one REAL capability
    case_r3.write_text(case_r3.read_text().replace("N = 1000", "N = 4"), encoding="utf-8")
    engine.run_cycle()

    snap = engine.dashboard()

    # expected counts recomputed from the registry itself (zero hand-copy)
    records = engine.registry.all()
    expected_level, expected_status = {}, {}
    for r in records:
        expected_level[r["level"]] = expected_level.get(r["level"], 0) + 1
        expected_status[r["status"]] = expected_status.get(r["status"], 0) + 1

    assert snap["total"] == len(records) == 6
    assert snap["counts_by_level"]["REAL"] == expected_level.get("REAL", 0) == 3
    assert snap["counts_by_level"]["MOCK"] == expected_level.get("MOCK", 0) == 1
    assert snap["counts_by_level"]["STUB"] == expected_level.get("STUB", 0) == 1
    assert snap["counts_by_level"]["WITHHELD"] == expected_level.get("WITHHELD", 0) == 1
    assert snap["counts_by_level"]["NOT_SUPPORTED"] == 0
    assert snap["counts_by_status"]["VERIFIED"] == expected_status.get("VERIFIED", 0) == 5
    assert snap["counts_by_status"]["DECAYED"] == expected_status.get("DECAYED", 0) == 1
    assert snap["counts_by_level_status"]["REAL"] == {"VERIFIED": 2, "DECAYED": 1}

    assert [d["capability_id"] for d in snap["decayed"]] == ["cap.r3"]
    assert len(snap["alerts"]) == 1
    assert snap["alerts"][0]["capability_id"] == "cap.r3"
    assert snap["alerts"][0]["kind"] == "CAPABILITY_DECAYED"
    assert snap["open_repair_tasks"] == 1

    # real-time: after repair + one revalidation cycle the dashboard reflects
    # the new state on the very next call (no cache, no restart)
    case_r3.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
    engine.run_cycle()
    snap2 = engine.dashboard()
    assert snap2["counts_by_status"]["DECAYED"] == 0
    assert snap2["alerts"] == []
    assert snap2["open_repair_tasks"] == 0


# ── (g) performance: 100 capabilities, detection < 10 s ─────────────────────
def test_decay_detection_100_capabilities_under_10s(tmp_path):
    engine = make_engine(tmp_path)
    for i in range(100):
        register_case(engine, tmp_path, f"cap.bulk.{i:03d}")

    # flag all 100 at once: touch every case file
    for i in range(100):
        p = tmp_path / f"cap_bulk_{i:03d}.py"
        p.write_text(p.read_text() + "# touch\n", encoding="utf-8")

    t0 = time.monotonic()
    events = engine.scan()
    scan_s = time.monotonic() - t0
    assert len(events) == 100
    assert scan_s < 10.0, f"scan of 100 capabilities took {scan_s:.2f}s >= 10s"


# ── periodic trigger (30-day interval) ──────────────────────────────────────
def test_periodic_trigger_30_days(tmp_path):
    engine = make_engine(tmp_path)
    now = utcnow()
    register_case(engine, tmp_path, "cap.old", verified_at=now - timedelta(days=31))
    register_case(engine, tmp_path, "cap.fresh", verified_at=now - timedelta(days=29))

    events = engine.scan(now=now)
    caps = {e.capability_id for e in events if e.trigger == "periodic"}
    assert caps == {"cap.old"}, f"periodic fired for {caps}"


# ── persistence round-trip ───────────────────────────────────────────────────
def test_persistence_roundtrip(tmp_path):
    env = FakeEnv()
    engine_a = make_engine(tmp_path, env)
    case = register_case(engine_a, tmp_path, "cap.persist")
    case.write_text(case.read_text().replace("N = 1000", "N = 4"), encoding="utf-8")
    engine_a.run_cycle()
    assert engine_a.registry.get("cap.persist")["status"] == "DECAYED"

    engine_b = make_engine(tmp_path, env)  # fresh process view, same store
    rec = engine_b.registry.get("cap.persist")
    assert rec is not None
    assert rec["status"] == "DECAYED"
    assert rec["decay_history"][-1]["outcome"] == "FAIL"
    assert engine_b.registry.repair_tasks(status="OPEN")[0]["capability_id"] == "cap.persist"


# ── API surface ──────────────────────────────────────────────────────────────
def test_decay_dashboard_api(tmp_path, monkeypatch):
    monkeypatch.setenv("TENSOR_DECAY_STORE_DIR", str(tmp_path / "api_store"))
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api import capability_decay as decay_api

    decay_api.reset_engine_for_tests()
    engine = decay_api.get_engine()
    register_case(engine, tmp_path, "cap.api1")
    case = tmp_path / "cap_api1.py"
    case.write_text(case.read_text().replace("N = 1000", "N = 4"), encoding="utf-8")

    app = FastAPI()
    app.include_router(decay_api.router, prefix="/api/v1")
    app.dependency_overrides[decay_api.require_auth] = lambda: {}
    client = TestClient(app)

    r = client.post("/api/v1/tensor/capabilities/decay/cycle")
    assert r.status_code == 200
    body = r.json()
    assert body["dashboard"]["counts_by_status"]["DECAYED"] == 1

    r = client.get("/api/v1/tensor/capabilities/decay/dashboard")
    assert r.status_code == 200
    snap = r.json()
    assert snap["counts_by_level"]["REAL"] == 1
    assert snap["open_repair_tasks"] == 1

    r = client.get("/api/v1/tensor/capabilities/decay/events")
    assert r.status_code == 200
    types = {e["type"] for e in r.json()["events"]}
    assert {"decay_detected", "revalidation"} <= types

    decay_api.reset_engine_for_tests()
