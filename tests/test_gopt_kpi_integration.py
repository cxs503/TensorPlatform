"""G-OPT optimization library wired into the KPI tool (external_tools).

The anchor for this work is "KPI 工具接入 80%，缺优化库": the platform's *own*
multi-objective optimizer (``optimizer.gopt`` NSGA-II) was not represented in
the tool-integration ledger, whose ``blackbox_optimization`` class probed the
external ``optuna`` distribution instead.  This test pins the new
``gopt_optimization_library`` class end-to-end:

1. **Registration** -- the adapter is in the registry and the spec declares the
   class with a closed-form-front invariant set (GD / IGD / spread).
2. **Convergence** -- running the adapter drives the platform's own NSGA-II on
   ZDT1 (closed-form front ``f2 = 1 - sqrt(f1)``) and the observed GD / IGD /
   spread satisfy the spec invariants, so the class can claim ``REAL``.
3. **Fail-closed** -- the invariants are real thresholds (not ``le 1e9``), so a
   regressed optimizer shows up as a failed run, not a silent green.

The test is domain-free: it only speaks about objective vectors and a
closed-form Pareto front, never about ships.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.external_tools import adapters, spec as spec_mod  # noqa: E402

SPEC_PATH = ROOT / "data" / "external_tools" / "classes.json"
TOOL_ID = "gopt_optimization_library"


def _suite():
    return spec_mod.load_suite(SPEC_PATH)


def _cls():
    suite = _suite()
    return suite.by_id()[TOOL_ID]


# ── Registration ─────────────────────────────────────────────────────────────
def test_adapter_is_registered():
    assert TOOL_ID in adapters.ADAPTERS
    assert adapters.get(TOOL_ID) is adapters.gopt_optimization_library


def test_spec_declares_gopt_class():
    cls = _cls()
    assert cls.adapter == TOOL_ID
    assert cls.category == "optimization"
    # probe targets the platform's own library, not an external distribution
    assert cls.probe.get("name") == "optimizer.gopt"
    metrics = {inv.metric for inv in cls.invariants}
    assert {"gd", "igd", "spread"} <= metrics


def test_invariants_are_real_thresholds():
    """A ``le 1e9`` invariant would let a broken optimizer pass silently."""
    cls = _cls()
    for inv in cls.invariants:
        if inv.op == "le":
            assert inv.limit < 1.0, f"{inv.metric} limit {inv.limit} is not binding"
        if inv.op == "ge":
            assert inv.limit > 0.0, f"{inv.metric} floor {inv.limit} is not binding"


# ── Convergence (the number the class can defend) ────────────────────────────
def test_nsga2_converges_to_closed_form_front():
    result = adapters.gopt_optimization_library({})
    assert result["evidence"] == "REAL"
    m = result["metrics"]
    # the spec invariants, re-checked here so a spec/adapter drift is loud
    assert m["gd"] <= 0.05
    assert m["igd"] <= 0.10
    assert m["spread"] >= 0.5
    assert m["n_pareto"] >= 1.0
    # the entry point is the platform's own library, not optuna
    assert result["call"]["entry"].startswith("optimizer.gopt")


def test_adapter_satisfies_spec_invariants():
    """Run the adapter, then let the *spec* (not this test) judge the numbers."""
    cls = _cls()
    result = adapters.gopt_optimization_library({})
    for inv in cls.invariants:
        value = result["metrics"][inv.metric]
        ok = (value <= inv.limit) if inv.op == "le" else (value >= inv.limit)
        assert ok, f"invariant {inv.metric} {inv.op} {inv.limit} failed: got {value}"


# ── Fail-closed: a non-convergent front must not claim REAL ──────────────────
def test_invariant_rejects_bad_front():
    """A front collapsed to a single point has spread ~0 -> the 'ge' invariant
    must reject it.  We simulate the decision, not the optimizer."""
    cls = _cls()
    spread_inv = next(inv for inv in cls.invariants if inv.metric == "spread")
    collapsed_spread = 0.0
    ok = collapsed_spread >= spread_inv.limit
    assert not ok, "a collapsed front (spread=0) must fail the spread floor"
