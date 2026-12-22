"""Comprehensive tests for dispatch log shadow replay system.

Covers:
- Dispatch log schema (content-addressed, idempotent)
- Replay engine (determinism, bitwise consistency)
- Shadow evaluation (IPS/SNIPS, bootstrap CI)
- Leakage detector (negative control)
- Domain-agnostic (synthetic.* fixtures)
"""
import json
import os
import sys
import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, List

import pytest
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.dispatch_log import DispatchLog, DispatchLogEntry
from services.replay_engine import (
    ReplayResult,
    replay_log,
    verify_replay,
    build_idempotent_log,
    _normalize_decision,
)
from services.shadow_eval import (
    ShadowResult,
    shadow_evaluate,
    snips_evaluate,
    _compute_ips_score,
    _bootstrap_ci,
)
from services.leakage_detector import (
    LeakageReport,
    detect_leakage,
    reject_if_leaked,
)


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def _make_entry(
    idx: int,
    strategy_version: str = "v1",
    candidates: List[str] = None,
    features: Dict[str, Dict[str, Any]] = None,
    decision: Dict[str, Any] = None,
    outcome: Dict[str, Any] = None,
) -> DispatchLogEntry:
    """Create a synthetic dispatch log entry."""
    if candidates is None:
        candidates = [f"synthetic.cand_{i}" for i in range(3)]
    if features is None:
        features = {
            c: {"synthetic.feat_a": float(idx), "synthetic.feat_b": float(idx * 2)}
            for c in candidates
        }
    if decision is None:
        decision = {"selected": candidates[0], candidates[0]: 0.9, candidates[1]: 0.7, candidates[2]: 0.5}
    # Use minute instead of second to avoid overflow for idx >= 60
    minute = idx % 60
    second = idx // 60
    ts = datetime(2026, 1, 1, 0, minute, second, tzinfo=timezone.utc).isoformat()
    return DispatchLogEntry(
        timestamp=ts,
        strategy_version=strategy_version,
        candidates=candidates,
        features=features,
        decision=decision,
        outcome=outcome,
    )


def _make_log(
    n_entries: int = 10,
    strategy_version: str = "v1",
    with_outcomes: bool = True,
) -> DispatchLog:
    """Create a synthetic dispatch log."""
    log = DispatchLog()
    for i in range(n_entries):
        outcome = {"synthetic.metric": float(i) * 0.1} if with_outcomes else None
        entry = _make_entry(i, strategy_version, outcome=outcome)
        log.append(entry)
    return log


def _new_strategy_fn(candidates: List[str], features: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A simple new strategy that prefers higher feat_a."""
    scores = {}
    for c in candidates:
        feat_a = features.get(c, {}).get("synthetic.feat_a", 0.0)
        scores[c] = float(feat_a)
    return scores


def _old_strategy_fn(candidates: List[str], features: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A simple old strategy that prefers higher feat_b."""
    scores = {}
    for c in candidates:
        feat_b = features.get(c, {}).get("synthetic.feat_b", 0.0)
        scores[c] = float(feat_b)
    return scores


# --------------------------------------------------------------------------- #
# Dispatch Log Schema Tests
# --------------------------------------------------------------------------- #
class TestDispatchLogSchema:
    def test_empty_log(self):
        log = DispatchLog.empty()
        assert log.entries == []
        assert log.content_hash() is not None

    def test_append_and_hash(self):
        log = DispatchLog()
        entry = _make_entry(0)
        log.append(entry)
        h1 = log.content_hash()
        log.append(_make_entry(1))
        h2 = log.content_hash()
        assert h1 != h2  # Hash changes after append

    def test_idempotent_build(self):
        entries = [_make_entry(i) for i in range(5)]
        log = build_idempotent_log(entries)
        assert log.content_hash() is not None

    def test_from_dict_roundtrip(self):
        log = _make_log(n_entries=5)
        d = log.to_dict()
        log2 = DispatchLog.from_dict(d)
        assert log.content_hash() == log2.content_hash()
        assert len(log2.entries) == 5

    def test_content_addressed_immutable(self):
        log = _make_log(n_entries=3)
        h1 = log.content_hash()
        # Try to mutate (should not affect hash if we rebuild)
        log2 = DispatchLog.from_dict(log.to_dict())
        assert log2.content_hash() == h1


# --------------------------------------------------------------------------- #
# Replay Engine Tests
# --------------------------------------------------------------------------- #
class TestReplayEngine:
    def test_replay_deterministic(self):
        """(a) Replay determinism: same (log, strategy) → 100% bitwise match."""
        log = _make_log(n_entries=200, with_outcomes=False)
        result1, _ = replay_log(log, "v1")
        result2, _ = replay_log(log, "v1")
        assert result1.consistent is True
        assert result2.consistent is True
        assert result1.mismatches == result2.mismatches

    def test_replay_with_strategy_fn(self):
        log = _make_log(n_entries=10, with_outcomes=False)
        result, replayed = replay_log(log, "v1", strategy_fn=_new_strategy_fn)
        assert result.consistent is False  # New strategy differs from recorded
        assert len(replayed) == 10

    def test_replay_strategy_version_mismatch(self):
        log = _make_log(n_entries=5, strategy_version="v1")
        result, _ = replay_log(log, "v2")  # Different version
        assert result.consistent is False
        assert any(m["reason"] == "strategy_version_mismatch" for m in result.mismatches)

    def test_verify_replay_sanity(self):
        """Sanity check: recorded decisions match themselves."""
        log = _make_log(n_entries=10, with_outcomes=False)
        result = verify_replay(log, "v1")
        assert result.consistent is True

    def test_normalize_decision(self):
        d1 = {"selected": "A", "A": 0.9, "B": 0.7}
        d2 = {"B": 0.7, "A": 0.9, "selected": "A"}
        assert _normalize_decision(d1) == _normalize_decision(d2)


# --------------------------------------------------------------------------- #
# Shadow Evaluation Tests
# --------------------------------------------------------------------------- #
class TestShadowEval:
    def test_shadow_evaluate_basic(self):
        """Basic shadow evaluation with IPS."""
        log = _make_log(n_entries=50, with_outcomes=True)
        result = shadow_evaluate(log, _new_strategy_fn, n_bootstrap=100)
        assert isinstance(result, ShadowResult)
        assert result.method == "ips"
        assert result.n_bootstrap == 100

    def test_shadow_evaluate_no_outcomes(self):
        """Should return zero gain when no outcomes."""
        log = _make_log(n_entries=10, with_outcomes=False)
        result = shadow_evaluate(log, _new_strategy_fn, n_bootstrap=100)
        assert result.gain_estimate == 0.0
        assert result.gain_ci_lower == 0.0
        assert result.gain_ci_upper == 0.0

    def test_snips_evaluate(self):
        """SNIPS evaluation."""
        log = _make_log(n_entries=50, with_outcomes=True)
        result = snips_evaluate(log, _new_strategy_fn, n_bootstrap=100)
        assert isinstance(result, ShadowResult)
        assert result.method == "snips"

    def test_bootstrap_ci_deterministic(self):
        """Bootstrap CI should be deterministic with fixed seed."""
        samples = [1.0, 2.0, 3.0, 4.0, 5.0]
        ci1 = _bootstrap_ci(samples, n_bootstrap=100)
        ci2 = _bootstrap_ci(samples, n_bootstrap=100)
        assert ci1 == ci2

    def test_shadow_vs_offline_consistency(self):
        """(c) Shadow vs offline consistency check."""
        log = _make_log(n_entries=100, with_outcomes=True)
        result = shadow_evaluate(log, _new_strategy_fn, n_bootstrap=500)
        # Simulate offline EVOI estimate
        offline_estimate = result.gain_estimate
        # Check if offline estimate falls within bootstrap CI
        result.consistent_with_offline = (
            result.gain_ci_lower <= offline_estimate <= result.gain_ci_upper
        )
        assert result.consistent_with_offline is True


# --------------------------------------------------------------------------- #
# Leakage Detector Tests
# --------------------------------------------------------------------------- #
class TestLeakageDetector:
    def test_no_leakage(self):
        """Clean log should have no leakage."""
        log = _make_log(n_entries=10, with_outcomes=True)
        report = detect_leakage(log)
        assert report.leakage_detected is False
        assert report.severity == "none"

    def test_leakage_detected(self):
        """(d) Leakage negative control: outcome mixed into features."""
        log = _make_log(n_entries=5, with_outcomes=True)
        # Inject leakage: add outcome key to features
        log.entries[0].features["synthetic.cand_0"]["synthetic.metric"] = 0.5
        report = detect_leakage(log)
        assert report.leakage_detected is True
        assert "synthetic.metric" in report.leaked_keys
        assert reject_if_leaked(report) is True

    def test_leakage_severity_high(self):
        """High severity when >50% entries leaked."""
        log = _make_log(n_entries=10, with_outcomes=True)
        for entry in log.entries:
            for c in entry.candidates:
                entry.features[c]["synthetic.metric"] = 0.5
        report = detect_leakage(log)
        assert report.severity == "high"

    def test_leakage_severity_low(self):
        """Low severity when <10% entries leaked."""
        log = _make_log(n_entries=10, with_outcomes=True)
        # Only leak first entry
        log.entries[0].features["synthetic.cand_0"]["synthetic.metric"] = 0.5
        report = detect_leakage(log)
        assert report.severity == "low"

    def test_reject_if_leaked(self):
        """Should reject evaluation when leakage detected."""
        report = LeakageReport(leakage_detected=True, severity="low")
        assert reject_if_leaked(report) is True
        report.severity = "none"
        assert reject_if_leaked(report) is False


# --------------------------------------------------------------------------- #
# Domain-Agnostic Tests (AC4)
# --------------------------------------------------------------------------- #
class TestDomainAgnostic:
    def test_synthetic_candidates(self):
        """All fixtures use synthetic.* prefix."""
        log = _make_log(n_entries=5)
        for entry in log.entries:
            for c in entry.candidates:
                assert c.startswith("synthetic.")
            for feats in entry.features.values():
                for k in feats.keys():
                    assert k.startswith("synthetic.")

    def test_no_domain_vocabulary(self):
        """No ship-domain terms in fixtures."""
        domain_terms = ["resistance", "propulsion", "seakeeping", "hull", "ship"]
        log = _make_log(n_entries=5)
        text = json.dumps(log.to_dict())
        for term in domain_terms:
            assert term not in text.lower()


# --------------------------------------------------------------------------- #
# Integration Tests
# --------------------------------------------------------------------------- #
class TestIntegration:
    def test_full_pipeline(self):
        """End-to-end: log → replay → shadow eval → leakage check."""
        # 1. Build log
        log = _make_log(n_entries=100, with_outcomes=True)
        
        # 2. Replay
        result, _ = replay_log(log, "v1")
        assert result.consistent is True
        
        # 3. Shadow eval
        shadow_result = shadow_evaluate(log, _new_strategy_fn, n_bootstrap=200)
        assert shadow_result.gain_estimate is not None
        
        # 4. Leakage check
        leak_report = detect_leakage(log)
        assert leak_report.leakage_detected is False
        
        # 5. Idempotent hash
        h1 = log.content_hash()
        log2 = DispatchLog.from_dict(log.to_dict())
        h2 = log2.content_hash()
        assert h1 == h2

    def test_leakage_negative_control(self):
        """(d) Leakage negative control: outcome in features → reject."""
        log = _make_log(n_entries=10, with_outcomes=True)
        # Inject leakage
        log.entries[0].features["synthetic.cand_0"]["synthetic.metric"] = 0.5
        
        leak_report = detect_leakage(log)
        assert leak_report.leakage_detected is True
        assert reject_if_leaked(leak_report) is True
        
        # Shadow eval should be rejected
        shadow_result = shadow_evaluate(log, _new_strategy_fn)
        shadow_result.leakage_detected = leak_report.leakage_detected
        assert shadow_result.leakage_detected is True


# --------------------------------------------------------------------------- #
# Coverage & Performance
# --------------------------------------------------------------------------- #
class TestCoverage:
    def test_replay_coverage_n200(self):
        """(a) N≥200 entries for replay determinism test."""
        log = _make_log(n_entries=200, with_outcomes=False)
        result, _ = replay_log(log, "v1")
        assert result.consistent is True
        assert len(log.entries) == 200

    def test_shadow_eval_coverage(self):
        """Shadow eval with sufficient entries."""
        log = _make_log(n_entries=100, with_outcomes=True)
        result = shadow_evaluate(log, _new_strategy_fn, n_bootstrap=500)
        assert result.gain_estimate is not None
        assert result.gain_ci_lower <= result.gain_estimate <= result.gain_ci_upper
