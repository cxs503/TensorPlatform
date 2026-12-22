#!/usr/bin/env python3
"""m34605 / P9013W3-N02 — one-click reproducible demo of the capability
decay monitoring & auto-revalidation engine.

Runs the full lifecycle on a synthetic, domain-agnostic verification case
(composite Simpson quadrature of exp(-x^2) on [0,1], closed-form reference
sqrt(pi)/2*erf(1)) and writes ``results.json`` with every number used in the
report (zero hand-copy).

Usage:  python runs/m34605/run_demo.py
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from services.capability_decay import DecayEngine, code_hash, utcnow  # noqa: E402

REF = math.sqrt(math.pi) / 2.0 * math.erf(1.0)
TOL = 1e-6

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
    def __init__(self):
        self.python = "3.11.6"
        self.platform = "linux-x86_64"
        self.deps = {"case_lib": "1.0.0"}

    def provider(self):
        return {"python": self.python, "platform": self.platform, "deps": dict(self.deps)}


def main() -> None:
    out = REPO / "runs" / "m34605"
    out.mkdir(parents=True, exist_ok=True)
    store = out / "demo_store"
    work = out / "demo_work"
    for p in (store, work):
        if p.exists():
            import shutil

            shutil.rmtree(p)
        p.mkdir(parents=True)

    env = FakeEnv()
    engine = DecayEngine(store, fingerprint_provider=env.provider,
                         revalidate_cooldown_seconds=0.0)

    results: dict = {
        "mission": "m34605",
        "node": "P9013W3-N02",
        "case": {
            "description": "composite Simpson quadrature of exp(-x^2) on [0,1]",
            "reference": REF,
            "reference_formula": "sqrt(pi)/2 * erf(1)",
            "tolerance_relative": TOL,
            "n_nodes_ok": 1000,
            "n_nodes_bad": 4,
        },
        "stages": [],
        "criteria": {},
    }

    def stage(name: str, **kw) -> None:
        snap = engine.dashboard()
        results["stages"].append(
            {"name": name, "dashboard": snap, **kw}
        )

    # ── stage 0: register ───────────────────────────────────────────
    case = work / "cap_alpha.py"
    case.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
    engine.register(
        capability_id="cap.alpha",
        level="REAL",
        baseline={"value": REF},
        criteria={"value": {"tolerance": TOL}},
        revalidation={"kind": "command", "cmd": [sys.executable, str(case)], "timeout": 30},
        code_files=[str(case)],
        artifact=str(case),
        artifact_sha256=code_hash([str(case)]),
    )
    stage("S0_registered", verified_at=engine.registry.get("cap.alpha")["verification"]["verified_at"])

    # ── stage 1: cosmetic code change -> detect -> revalidate PASS ──
    t0 = time.monotonic()
    case.write_text(case.read_text() + "# cosmetic change\n", encoding="utf-8")
    r1 = engine.run_cycle()
    detect_s_cosmetic = time.monotonic() - t0
    stage(
        "S1_code_change_cosmetic",
        events=r1["events"],
        revalidations=r1["revalidations"],
        detection_seconds=detect_s_cosmetic,
    )

    # ── stage 2: numeric code change -> detect -> revalidate FAIL ──
    case.write_text(CASE_TEMPLATE.format(n=4), encoding="utf-8")
    r2 = engine.run_cycle()
    stage(
        "S2_code_change_numeric",
        events=r2["events"],
        revalidations=r2["revalidations"],
    )
    rev2 = r2["revalidations"][0]
    results["criteria"]["c_e_revalidation_fail"] = {
        "status": "DECAYED" if engine.registry.get("cap.alpha")["status"] == "DECAYED" else "NOT_DECAYED",
        "rel_dev": rev2["deviations"]["value"]["rel_dev"],
        "tolerance": TOL,
        "repair_task": engine.registry.repair_tasks(status="OPEN")[0]["task_id"],
    }

    # ── stage 3: repair -> revalidate PASS -> task resolved ────────
    case.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
    r3 = engine.run_cycle()
    stage(
        "S3_repaired",
        events=r3["events"],
        revalidations=r3["revalidations"],
    )
    results["criteria"]["c_d_revalidation_pass"] = {
        "status": engine.registry.get("cap.alpha")["status"],
        "verified_at": engine.registry.get("cap.alpha")["verification"]["verified_at"],
        "open_repair_tasks": len(engine.registry.repair_tasks(status="OPEN")),
        "resolved_repair_tasks": len(engine.registry.repair_tasks(status="RESOLVED")),
    }

    # ── stage 4: dependency update -> detect -> revalidate PASS ────
    t0 = time.monotonic()
    env.deps["case_lib"] = "1.1.0"
    r4 = engine.run_cycle()
    stage(
        "S4_dependency_update",
        events=r4["events"],
        revalidations=r4["revalidations"],
        detection_seconds=time.monotonic() - t0,
    )

    # ── stage 5: environment drift -> detect -> revalidate PASS ────
    t0 = time.monotonic()
    env.python = "3.12.0"
    r5 = engine.run_cycle()
    stage(
        "S5_environment_drift",
        events=r5["events"],
        revalidations=r5["revalidations"],
        detection_seconds=time.monotonic() - t0,
    )

    # ── stage 6: mixed-level dashboard ─────────────────────────────
    for cid, level in (("cap.mock1", "MOCK"), ("cap.stub1", "STUB"),
                       ("cap.wh1", "WITHHELD"), ("cap.r2", "REAL")):
        c = work / f"{cid.replace('.', '_')}.py"
        c.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
        engine.register(
            capability_id=cid, level=level,
            baseline={"value": REF}, criteria={"value": {"tolerance": TOL}},
            revalidation={"kind": "command", "cmd": [sys.executable, str(c)], "timeout": 30},
            code_files=[str(c)],
        )
    # decay cap.r2 for the dashboard picture
    c2 = work / "cap_r2.py"
    c2.write_text(CASE_TEMPLATE.format(n=4), encoding="utf-8")
    engine.run_cycle()
    stage("S6_dashboard_mixed")
    snap6 = results["stages"][-1]["dashboard"]
    results["criteria"]["c_f_dashboard"] = {
        "counts_by_level": snap6["counts_by_level"],
        "counts_by_status": snap6["counts_by_status"],
        "counts_by_level_status": snap6["counts_by_level_status"],
        "alerts": snap6["alerts"],
        "open_repair_tasks": snap6["open_repair_tasks"],
    }

    # ── stage 7: performance — 100 capabilities ─────────────────────
    for i in range(100):
        c = work / f"cap_bulk_{i:03d}.py"
        c.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
        engine.register(
            capability_id=f"cap.bulk.{i:03d}", level="REAL",
            baseline={"value": REF}, criteria={"value": {"tolerance": TOL}},
            revalidation={"kind": "command", "cmd": [sys.executable, str(c)], "timeout": 30},
            code_files=[str(c)],
        )
    for i in range(100):
        c = work / f"cap_bulk_{i:03d}.py"
        c.write_text(c.read_text() + "# touch\n", encoding="utf-8")
    t0 = time.monotonic()
    events100 = engine.scan()
    scan100_s = time.monotonic() - t0
    results["criteria"]["c_g_perf_100"] = {
        "n_capabilities": 100,
        "n_events": len(events100),
        "scan_seconds": scan100_s,
        "budget_seconds": 10.0,
        "pass": scan100_s < 10.0,
    }
    stage("S7_perf_100", scan_seconds=scan100_s, n_events=len(events100))

    # ── stage 8: periodic trigger (30-day rule) ────────────────────
    now = utcnow()
    c_old = work / "cap_old.py"
    c_old.write_text(CASE_TEMPLATE.format(n=1000), encoding="utf-8")
    engine.register(
        capability_id="cap.old", level="REAL",
        baseline={"value": REF}, criteria={"value": {"tolerance": TOL}},
        revalidation={"kind": "command", "cmd": [sys.executable, str(c_old)], "timeout": 30},
        code_files=[str(c_old)],
        verified_at=now - timedelta(days=31),
    )
    ev_old = engine.scan(now=now)
    results["criteria"]["c_periodic"] = {
        "periodic_fired_for": sorted({e.capability_id for e in ev_old if e.trigger == "periodic"}),
        "interval_days": 30,
    }

    # ── detection-latency criteria (a/b/c): watcher-based, 60 s budget ─
    # The pytest suite measures these with a live watcher thread; here we
    # record the synchronous-cycle latencies measured above (same code path,
    # no polling overhead) as the demo evidence.
    results["criteria"]["c_a_code_change"] = {
        "detection_seconds": results["stages"][1]["detection_seconds"],
        "budget_seconds": 60.0,
        "pass": results["stages"][1]["detection_seconds"] < 60.0,
        "revalidation_triggered": bool(results["stages"][1]["revalidations"]),
    }
    results["criteria"]["c_b_dependency_update"] = {
        "detection_seconds": results["stages"][4]["detection_seconds"],
        "budget_seconds": 60.0,
        "pass": results["stages"][4]["detection_seconds"] < 60.0,
        "revalidation_triggered": bool(results["stages"][4]["revalidations"]),
    }
    results["criteria"]["c_c_environment_drift"] = {
        "detection_seconds": results["stages"][5]["detection_seconds"],
        "budget_seconds": 60.0,
        "pass": results["stages"][5]["detection_seconds"] < 60.0,
        "revalidation_triggered": bool(results["stages"][5]["revalidations"]),
    }

    results["events_audit_trail"] = engine.events(limit=200)
    (out / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(results["criteria"], ensure_ascii=False, indent=1))
    print(f"results -> {out / 'results.json'}")


if __name__ == "__main__":
    main()
