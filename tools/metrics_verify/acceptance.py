#!/usr/bin/env python3
"""Acceptance criteria verification for TensorPlatform metrics tools (pulse/chronicle/portrait).

This module runs the full acceptance suite against the exact parameters specified
in the task contract, producing a machine-checkable report with all seven criteria.

Acceptance criteria:
  (a) pulse heartbeat latency: mean <1s, P99 <5s (100 agents × 1000 heartbeats)
  (b) pulse heartbeat loss detection: inject 5% loss, detection rate >95%
  (c) chronicle event completeness: 10000 events, 0 loss, 100% order correct
  (d) chronicle disorder detection: inject 1% disorder, detection rate >99%
  (e) portrait profile consistency: success rate/mean wall/domain share error <5%
  (f) portrait drift detection: inject behavior change, drift latency <10 events
  (g) pytest ≥15 examples, API 3 endpoints, illegal input 422

Run: ``python -m tools.metrics_verify.acceptance``
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from tools.metrics_verify import suite
from tools.metrics_verify.sim import FleetConfig


def run_all(out_dir: Path) -> Dict[str, Any]:
    """Run all seven acceptance criteria and write report."""
    return suite.run_all(
        out_dir=out_dir,
        pulse_cfg=FleetConfig(n_agents=100, n_heartbeats=1000, seed=20261111),
        chronicle_events=10000,
        portrait_agents=8,
        portrait_missions=200,
        make_figures=True,
        pytest_probe=True,
    )


if __name__ == "__main__":
    out = Path("/tmp/metrics_verify_acceptance")
    out.mkdir(parents=True, exist_ok=True)
    report = run_all(out)
    print(f"\nOverall: {'PASS' if report['overall_pass'] else 'FAIL'}")
    for cid, c in report["criteria"].items():
        status = "✓" if c["pass"] else "✗"
        print(f"  {status} {cid}: {c['description']}")
    print(f"\nNegative controls:")
    for cid, c in report["negative_controls"].items():
        status = "✓" if c["pass"] else "✗"
        print(f"  {status} {cid}")
    print(f"\nReport written to {out / 'report.json'}")
    print(f"Figures written to {out / '*.png'}")
