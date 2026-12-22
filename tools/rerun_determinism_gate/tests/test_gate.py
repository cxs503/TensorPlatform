"""pytest suite for the rerun determinism gate (p9033w3-n05).

Asserts the three machine-verifiable acceptance criteria on a zero-domain-
semantics synthetic suite, plus edge cases and evidence-chain integrity.

Run::

    python3 -m pytest tools/rerun_determinism_gate/tests -q
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.rerun_determinism_gate.core import (
    DEFAULT_K,
    DEFAULT_THRESHOLD,
    UNSTABLE_LEVEL,
    QuarantineRegistry,
    build_gate_chain,
    run_gate,
    validate_gate_chain,
)
from tools.rerun_determinism_gate.synth import make_synthetic_test

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "configs" / "synthetic.json"


def _load_suite():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# AC1 -- K=5 rerun result consistency > 95%
# ---------------------------------------------------------------------------


def test_ac1_deterministic_tests_are_stable():
    cfg = _load_suite()
    meta = cfg["meta"]
    k, thr = int(meta["k"]), float(meta["threshold"])
    det_cons, flk_cons = [], []
    for spec in cfg["tests"]:
        v = run_gate(make_synthetic_test(spec), test_id=spec["test_id"],
                     k=k, threshold=thr, mode=meta["mode"])
        (det_cons if v.deterministic else flk_cons).append(v.consistency)
    # every deterministic test strictly above the 95% threshold
    assert det_cons, "suite must contain deterministic tests"
    assert all(c > thr for c in det_cons), det_cons
    # with K=5 the only value > 0.95 is 1.0 -> full determinism
    assert all(c == 1.0 for c in det_cons), det_cons
    # every flaky test at or below the threshold
    assert flk_cons, "suite must contain flaky tests"
    assert all(c <= thr for c in flk_cons), flk_cons


def test_ac1_k5_threshold_is_strict():
    # K=5 attainable consistencies are {1,.8,.6,.4,.2}; >0.95 == all agree.
    stable = {"n": 0}

    def runner():
        stable["n"] += 1
        return {"v": 1.0}

    v = run_gate(runner, test_id="t", k=5, threshold=0.95)
    assert v.consistency == 1.0 and v.deterministic


# ---------------------------------------------------------------------------
# AC2 -- flaky-test auto-quarantine accuracy = 100%
# ---------------------------------------------------------------------------


def test_ac2_quarantine_set_equals_flaky_set(tmp_path):
    cfg = _load_suite()
    meta = cfg["meta"]
    k, thr = int(meta["k"]), float(meta["threshold"])
    q = QuarantineRegistry(path=tmp_path / "quarantine.json")
    flaky_ids, det_ids = set(), set()
    for spec in cfg["tests"]:
        v = run_gate(make_synthetic_test(spec), test_id=spec["test_id"],
                     k=k, threshold=thr, mode=meta["mode"], quarantine=q)
        (flaky_ids if not v.deterministic else det_ids).add(spec["test_id"])
    quar_ids = set(q.entries().keys())
    # precision: nothing deterministic quarantined
    assert quar_ids & det_ids == set(), quar_ids & det_ids
    # recall: every flaky test quarantined
    assert flaky_ids <= quar_ids, flaky_ids - quar_ids
    # exact equality -> 100% accuracy
    assert quar_ids == flaky_ids
    # durable: a fresh registry on the same path sees the same quarantine
    q2 = QuarantineRegistry(path=tmp_path / "quarantine.json")
    assert set(q2.entries().keys()) == flaky_ids


def test_ac2_reinstate_on_stable_rerun(tmp_path):
    # a test that was quarantined, then reruns stably, is removed from quarantine
    q = QuarantineRegistry(path=tmp_path / "q.json")
    flaky = {"n": 0}

    def flaky_runner():
        flaky["n"] += 1
        return {"v": 1.0 if flaky["n"] % 2 else 2.0}

    run_gate(flaky_runner, test_id="t", k=5, threshold=0.95, quarantine=q)
    assert q.is_quarantined("t")

    def stable_runner():
        return {"v": 1.0}

    run_gate(stable_runner, test_id="t", k=5, threshold=0.95, quarantine=q)
    assert not q.is_quarantined("t")


# ---------------------------------------------------------------------------
# AC3 -- WITHHELD(UNSTABLE_TEST) downgrade accuracy = 100%
# ---------------------------------------------------------------------------


def test_ac3_downgrade_only_flaky_tests():
    cfg = _load_suite()
    meta = cfg["meta"]
    k, thr = int(meta["k"]), float(meta["threshold"])
    prior = meta["prior_level"]
    for spec in cfg["tests"]:
        v = run_gate(make_synthetic_test(spec), test_id=spec["test_id"],
                     k=k, threshold=thr, mode=meta["mode"], prior_level=prior)
        if v.deterministic:
            assert v.decided_level == prior, spec["test_id"]
            assert not v.downgraded, spec["test_id"]
            assert not v.quarantined, spec["test_id"]
        else:
            assert v.decided_level == UNSTABLE_LEVEL, spec["test_id"]
            assert v.downgraded is True, spec["test_id"]
            assert v.quarantined is True, spec["test_id"]


def test_ac3_no_prior_level_not_a_downgrade():
    # flaky but no prior level -> quarantined, level set, but not a "downgrade"
    flaky = {"n": 0}

    def runner():
        flaky["n"] += 1
        return {"v": 1.0 if flaky["n"] % 2 else 9.0}

    v = run_gate(runner, test_id="t", k=5, threshold=0.95, prior_level=None)
    assert v.decided_level == UNSTABLE_LEVEL
    assert v.downgraded is False  # nothing to downgrade from


# ---------------------------------------------------------------------------
# tolerance mode
# ---------------------------------------------------------------------------


def test_tolerance_mode_accepts_bounded_jitter():
    # jitter of 1e-12 is within rel_tol=1e-9 -> deterministic under tolerance
    seq = [1.0, 1.0 + 1e-12, 1.0 - 1e-12, 1.0 + 1e-13, 1.0]
    it = iter(seq)

    def runner():
        return {"v": next(it)}

    v = run_gate(runner, test_id="t", k=5, threshold=0.95,
                 mode="tolerance", rel_tol=1e-9)
    assert v.deterministic, v.reason


def test_tolerance_mode_rejects_large_drift():
    seq = [1.0, 1.0, 1.5, 1.0, 1.0]  # one run drifts by 50%
    it = iter(seq)

    def runner():
        return {"v": next(it)}

    v = run_gate(runner, test_id="t", k=5, threshold=0.95,
                 mode="tolerance", rel_tol=1e-9)
    assert not v.deterministic
    assert v.decided_level == UNSTABLE_LEVEL


# ---------------------------------------------------------------------------
# error runs are deviations
# ---------------------------------------------------------------------------


def test_error_run_counts_as_deviation():
    seq = [1.0, 1.0, None, 1.0, 1.0]  # None -> raise
    it = iter(seq)

    def runner():
        x = next(it)
        if x is None:
            raise ValueError("synthetic transient")
        return {"v": x}

    v = run_gate(runner, test_id="t", k=5, threshold=0.95)
    assert v.consistency == 0.8  # 4 stable + 1 error
    assert not v.deterministic


# ---------------------------------------------------------------------------
# evidence-chain integrity (tamper detection)
# ---------------------------------------------------------------------------


def test_chain_valid_and_tamper_detected():
    v = run_gate(lambda: {"v": 1.0}, test_id="t", k=5, threshold=0.95,
                 prior_level="REAL")
    chain = build_gate_chain(v, mission_id=34501,
                             runner_source_sha256="a" * 64)
    assert validate_gate_chain(chain)["valid"]
    # tamper with a measurement (1.0 -> 0.0) -> digest mismatch
    tampered = json.loads(json.dumps(chain))
    tampered["consistency"] = 0.0
    res = validate_gate_chain(tampered)
    assert not res["valid"]
    assert any("gate_digest" in p for p in res["problems"])


def test_chain_rejects_inconsistent_decision():
    v = run_gate(lambda: {"v": 1.0}, test_id="t", k=5, threshold=0.95,
                 prior_level="REAL")
    chain = build_gate_chain(v, mission_id=34501,
                             runner_source_sha256="b" * 64)
    bad = json.loads(json.dumps(chain))
    bad["quarantined"] = True  # deterministic but quarantined -> invalid
    assert not validate_gate_chain(bad)["valid"]


# ---------------------------------------------------------------------------
# argument validation
# ---------------------------------------------------------------------------


def test_invalid_arguments_rejected():
    with pytest.raises(ValueError):
        run_gate(lambda: 1, test_id="t", k=0)
    with pytest.raises(ValueError):
        run_gate(lambda: 1, test_id="t", k=5, threshold=0.0)
    with pytest.raises(ValueError):
        run_gate(lambda: 1, test_id="t", k=5, threshold=1.5)


def test_defaults():
    assert DEFAULT_K == 5
    assert DEFAULT_THRESHOLD == 0.95
    v = run_gate(lambda: {"v": 1.0}, test_id="t")
    assert v.k == 5 and v.threshold == 0.95 and v.deterministic
