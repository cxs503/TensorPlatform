"""m34564 — mission-lifecycle state machine (LSM) formal verification gate.

Machine-checkable acceptance criteria (all numbers land in
``tools/m34564/lsm/verdict.json``):

  C1  deadlock-freedom: every state reachable from the initial state reaches a
      terminal state, shortest path <= 10 steps; the core graph (audited refill
      exemptions removed) has no deadlock and no non-terminal cycle.
  C2  illegal-transition interception: the guard accepts exactly the contract
      edges over the full 12x12 status matrix and rejects unknown statuses.
  C3  budget-exhaustion safe termination: from every workable state the
      terminal state ``failed`` is reachable within <= 2 steps; the budget
      detector classifies an exhausted record as ``exhausted``.
  C4  table completeness: the explicit transition table covers >= 95% of the
      mission-table status write sites in the lifecycle code.
  C5  counterexample generation: an injected out-of-spec edge yields a minimal
      witness path whose prefix is a valid contract path.

Zero domain semantics: synthetic task IDs / vocabulary only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
for _p in (str(ROOT), str(BACKEND)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.m34564.lsm import checker, extract  # noqa: E402
from api.domain import mission_state_machine as msm  # noqa: E402
from api.domain import terminal_state as tstate  # noqa: E402

LSM_DIR = ROOT / "tools" / "m34564" / "lsm"


@pytest.fixture(scope="module")
def g():
    return checker.graph()


@pytest.fixture(scope="module")
def contract_edges(g):
    return {(s, t) for s, dsts in g["edges"].items() for t in dsts}


# ── C1: deadlock-freedom ─────────────────────────────────────────────────────
def test_c1_all_reachable_states_reach_terminal_within_bound(g):
    c1 = checker.check_deadlock_free(g)
    assert c1["pass"], c1
    assert c1["deadlocked_states"] == []
    assert c1["states_over_bound"] == []
    assert c1["max_min_terminal_distance"] <= checker.DEADLOCK_BOUND
    # every reachable state has a finite terminal distance
    for s, d in c1["per_state_min_terminal_distance"].items():
        assert d is not None and d <= checker.DEADLOCK_BOUND, (s, d)


def test_c1_core_graph_has_no_deadlock_or_cycle(g):
    c1 = checker.check_deadlock_free(g)
    note = c1["universal_path_note"]
    assert note["core_graph_deadlocked_states"] == []
    assert note["core_graph_nonterminal_cycle_states"] == []
    assert note["core_graph_pass"] is True


def test_c1_initial_is_queued_and_terminal_set(g):
    assert g["initial"] == "queued"
    assert set(g["terminal"]) == {"succeeded", "failed", "stopped", "revoked", "orphan"}
    # terminal states have no path back into the workable set except the
    # declared audited refill edges + the formal reopen path
    workable = set(g["workable"])
    for t in g["terminal"]:
        for dst in g["edges"].get(t, ()):
            if dst in workable:
                assert f"{t}->{dst}" in g["audited_retry_edges"], (t, dst)


# ── C2: illegal-transition interception ─────────────────────────────────────
def test_c2_guard_accepts_exactly_contract_edges(g, contract_edges):
    c2 = checker.check_illegal_interception(g)
    assert c2["pass"], c2
    assert c2["guard_accepts_exactly_contract_edges"] is True
    assert c2["guard_accepted_count"] == len(contract_edges)
    assert c2["guard_rejected_count"] == len(g["states"]) ** 2 - len(contract_edges)
    assert c2["table_out_of_spec_edges"] == []


def test_c2_known_illegal_edges_rejected():
    for src, dst in [("succeeded", "running"), ("failed", "running"),
                     ("queued", "succeeded"), ("stopped", "running")]:
        with pytest.raises(msm.InvalidTransition):
            msm.assert_transition(src, dst)


def test_c2_unknown_status_pairs_rejected():
    for bad in ("bogus_state", "PENDING", "completed", "pending"):
        for t in ("queued", "running", "succeeded"):
            with pytest.raises(msm.InvalidTransition):
                msm.assert_transition(bad, t)
            with pytest.raises(msm.InvalidTransition):
                msm.assert_transition(t, bad)


# ── C3: budget-exhaustion safe termination ──────────────────────────────────
def test_c3_workable_states_reach_failed_within_bound(g):
    c3 = checker.check_budget_exhaustion(g)
    assert c3["pass"], c3
    assert c3["hanging_states"] == []
    assert c3["states_over_bound"] == []
    assert c3["max_min_failed_distance"] <= checker.BUDGET_FAILED_BOUND
    assert c3["failed_is_terminal"] is True


def test_c3_budget_detector_classifies_exhausted():
    # evidence hook: an exhausted record (tool cap hit) is classified exhausted
    rec = {"budget": {"max_tool_calls": 100}, "result": {"tool_calls": 100}}
    status, util = tstate.budget_status(rec)
    assert status == "exhausted"
    assert util >= 1.0
    # a marker-only exhaustion (wall) is also exhausted
    rec2 = {"budget": {"max_tool_calls": 100},
            "result": {"tool_calls": 20,
                       "fail_stage": "budget_exhausted+forced_finish"}}
    assert tstate.budget_status(rec2)[0] == "exhausted"
    # a normal record is not exhausted -> no premature termination
    rec3 = {"budget": {"max_tool_calls": 100}, "result": {"tool_calls": 10}}
    assert tstate.budget_status(rec3)[0] == "normal"


# ── C4: table completeness ───────────────────────────────────────────────────
def test_c4_code_path_coverage_at_least_95(g, contract_edges):
    cov = extract.build_provenance(contract_edges, g["states"])
    assert cov["pass"], cov
    assert cov["coverage"] >= 0.95
    assert cov["write_sites_total"] > 0
    assert cov["uncovered_sites"] == []


def test_c4_scanner_ignores_other_tables():
    # session writes (tensor_agent_sessions) are a different state machine and
    # must not be counted as mission-table sites
    sites = extract.extract_sites("api/tensor_missions.py")
    for s in sites:
        assert "tensor_agent_sessions" not in s["snippet"]


# ── C5: counterexample generation ───────────────────────────────────────────
def test_c5_illegal_edge_counterexample_is_minimal(g, contract_edges):
    ce = checker.counterexample_illegal_edge(g, "succeeded", "running")
    assert ce["illegal"] is True
    assert ce["reachable"] is True
    path = ce["path"]
    # the prefix (up to the source state) must be a valid contract path
    prefix = path[: ce["illegal_step"] + 1]
    assert prefix[0] == g["initial"]
    assert prefix[-1] == "succeeded"
    for a, b in zip(prefix, prefix[1:]):
        assert (a, b) in contract_edges, (a, b)
    # the final step is the injected illegal edge
    assert (path[-2], path[-1]) == ("succeeded", "running")
    assert ("succeeded", "running") not in contract_edges
    # minimality: the prefix length equals the BFS distance initial->succeeded
    assert ce["illegal_step"] == len(
        checker.shortest_path(g["edges"], g["initial"], "succeeded")) - 1


def test_c5_deadlock_injection_reports_reachability(g):
    ce = checker.counterexample_deadlock(g, "awaiting_acceptance")
    assert ce["reachable"] is True
    assert ce["deadlock"] is False  # this state is NOT a deadlock
    assert ce["terminal_distance"] is not None
    # a genuinely terminal state has distance 0
    ce2 = checker.counterexample_deadlock(g, "failed")
    assert ce2["terminal_distance"] == 0


# ── table / contract consistency + zero domain semantics ────────────────────
def test_table_derived_from_contract(g):
    table = checker.build_table()
    assert set(table["states"]) == set(g["states"])
    assert set(table["terminal"]) == set(g["terminal"])
    table_edges = {(e["from"], e["to"]) for e in table["edges"]}
    contract_edges = {(s, t) for s, dsts in g["edges"].items() for t in dsts}
    assert table_edges == contract_edges
    assert table["edge_count"] == len(contract_edges)


def test_zero_domain_semantics_in_table():
    table = checker.build_table()
    vocab = set(g_states())
    for e in table["edges"]:
        assert e["from"] in vocab and e["to"] in vocab
    # no physics/domain vocabulary leaks into the table
    blob = json.dumps(table).lower()
    for word in ("resistance", "propeller", "ship", "hull", "ice", "wave"):
        assert word not in blob, word


def g_states():
    return checker.graph()["states"]


def test_verdict_artifact_all_pass():
    # regenerate and assert the on-disk verdict is all-green
    v = checker.run_all()
    assert v["all_pass"] is True
    for k in ("c1_deadlock_free", "c2_illegal_transition_interception",
              "c3_budget_exhaustion_safe_termination",
              "c4_table_completeness", "c5_counterexample_generation"):
        assert v[k]["pass"] is True, k


# ── C7: capability bit platform.mission_lsm = REAL ──────────────────────────
def test_c7_capability_bit_is_real_and_consistent():
    reg_path = (ROOT / "artifacts" / "capability_ledger"
                / "platform_capability_registry.json")
    assert reg_path.exists(), "platform capability registry missing"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    caps = {c["id"]: c for c in reg["capabilities"]}
    assert "platform.mission_lsm" in caps
    cap = caps["platform.mission_lsm"]
    # the bit must be REAL
    assert cap["claimed_level"] == "REAL"
    # and REAL must be consistent with the on-disk evidence (fail-closed):
    # verdict all_pass AND every criterion green AND pytest green
    v = checker.run_all()
    assert v["all_pass"] is True
    for k, ok in cap["criteria"].items():
        assert ok is True, k
    # evidence artifacts must exist and agree
    verdict = json.loads((LSM_DIR / "verdict.json").read_text(encoding="utf-8"))
    assert verdict["all_pass"] is True
    for ev in cap["evidence"]:
        p = ROOT / ev["path"]
        assert p.exists(), ev["path"]
