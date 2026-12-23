"""
Regression guard for AUDIT-RESTAT classification logic (m34682).
Verifies classify_mission handles edge cases and boundary conditions.
"""
import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from audit_restat import classify_mission

class TestClassifyMission:
    def test_l0_draft(self):
        assert classify_mission({"status": "draft"}) == "L0"
        assert classify_mission({"status": "pending"}) == "L0"
        assert classify_mission({"status": "queued"}) == "L0"

    def test_l1_running(self):
        assert classify_mission({"status": "running"}) == "L1"
        assert classify_mission({"status": "claimed"}) == "L1"
        assert classify_mission({"status": "in_progress"}) == "L1"

    def test_l2_failed_no_evidence(self):
        m = {"status": "completed", "result": {"checks": {"gate": "no-evidence"}, "evidence": {}}}
        assert classify_mission(m) == "L2"
        
        m2 = {"status": "failed", "result": {}}
        assert classify_mission(m2) == "L2"

    def test_l3_verified(self):
        m = {"status": "completed", "result": {"checks": {"gate": "pass"}, "evidence": {"evidence_level": "REAL"}}}
        assert classify_mission(m) == "L3"
        
        m2 = {"status": "completed", "result": {"checks": {"gate": "pass"}, "evidence": {"branch": "main"}}}
        assert classify_mission(m2) == "L3"

    def test_l4_benchmark(self):
        m = {"status": "completed", "result": {"checks": {"gate": "pass", "benchmark_passed": True}, "evidence": {}}}
        assert classify_mission(m) == "L4"

    def test_l5_production(self):
        m = {"status": "completed", "result": {"checks": {"gate": "pass", "audit_passed": True}, "evidence": {}}}
        assert classify_mission(m) == "L5"

    def test_unknown_status_defaults_l0(self):
        assert classify_mission({"status": "unknown"}) == "L0"

    def test_empty_result_defaults_l2(self):
        m = {"status": "completed", "result": None}
        assert classify_mission(m) == "L2"
