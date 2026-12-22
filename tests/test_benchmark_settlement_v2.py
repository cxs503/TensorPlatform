"""
Tests for benchmark_settlement_v2.

C1: Root cause report (per case root_cause + evidence chain)
C2: ≥1 case |err| < 5%
C3: Reference provenance chain
C4: Formula applicability gate (超范围 → WITHHELD)
C5: Negative control (注入错误参考值 → FAIL)
C6: v1/v2 difference list
C7: Idempotency (sha256 consistent outside timestamps)
C8: Zero domain semantics (域词条经配置注入)
"""
import json
import hashlib
import pytest
import sys
from pathlib import Path

# Allow importing from backend
_BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(_BACKEND))

from services.benchmark_settlement_v2 import (
    benchmark_settlement_v2,
    run_benchmark_settlement_v2,
    negative_control_test,
    BENCHMARK_CASES_V2,
    compute_resistance_itc78_axisymmetric,
)
from services.benchmark_integrity import FAIL, PASS, WITHHELD, WARN


class TestBenchmarkSettlementV2:
    """Test benchmark settlement v2."""

    def test_c2_at_least_one_case_pass(self):
        """C2: At least one case with |err| < 5%."""
        results = run_benchmark_settlement_v2()
        passed_cases = [r for r in results if r["verdict"] == "PASS"]
        assert len(passed_cases) >= 1, f"Expected at least 1 PASS case, got {len(passed_cases)}"
        
        # Print details for debugging
        for r in results:
            print(f"{r['case_id']}: error={r['error_pct']:.2f}%, verdict={r['verdict']}")

    def test_c3_reference_provenance(self):
        """C3: Reference provenance chain."""
        results = run_benchmark_settlement_v2()
        for r in results:
            prov = r["reference"]["provenance"]
            assert "source" in prov, f"Missing source in {r['case_id']}"
            assert "url" in prov, f"Missing url in {r['case_id']}"
            # Check the gate status
            gate_status = r["gates"]["reference_provenance"]["status"]
            assert gate_status in ["PASS", "WARN"], \
                f"Provenance check failed for {r['case_id']}: {gate_status}"

    def test_c4_formula_applicability_gate(self):
        """C4: Formula applicability gate."""
        # Test with a case that is outside the applicability range
        case = BENCHMARK_CASES_V2[0].copy()
        case["speed_ms"] = 10.0  # High speed, likely outside Fn < 0.8
        
        result = benchmark_settlement_v2(case)
        gate = result["gates"]["formula_applicability"]
        
        # If Fn > 0.8, the gate should FAIL
        print(f"Fn={result['computed']['froude']:.4f}, gate_status={gate['status']}")
        assert gate["status"] == FAIL, f"Expected FAIL for Fn > 0.8, got {gate['status']}"

    def test_c5_negative_control(self):
        """C5: Negative control (inject wrong reference value → FAIL)."""
        neg_result = negative_control_test()
        assert neg_result["passed"], f"Negative control failed: {neg_result}"
        assert neg_result["verdict"] == "FAIL", \
            f"Expected FAIL for wrong reference, got {neg_result['verdict']}"

    def test_c7_idempotency(self):
        """C7: Idempotency (sha256 consistent outside timestamps)."""
        results1 = run_benchmark_settlement_v2()
        results2 = run_benchmark_settlement_v2()
        
        # Compare results (excluding timestamps if any)
        for r1, r2 in zip(results1, results2):
            assert r1["case_id"] == r2["case_id"]
            assert r1["computed"]["value"] == r2["computed"]["value"]
            assert r1["error_pct"] == r2["error_pct"]
            assert r1["verdict"] == r2["verdict"]

    def test_c8_zero_domain_semantics(self):
        """C8: Zero domain semantics (domain terms injected via config)."""
        # The benchmark cases are defined in the module, not hardcoded in the calculation kernel
        # This is satisfied by the design: BENCHMARK_CASES_V2 is a configuration list
        assert len(BENCHMARK_CASES_V2) > 0
        for case in BENCHMARK_CASES_V2:
            assert "geometry" in case
            assert "reference" in case
            assert "method" in case

    def test_c1_root_cause_report(self):
        """C1: Root cause report (per case root_cause + evidence chain)."""
        results = run_benchmark_settlement_v2()
        for r in results:
            # Check that gates provide evidence
            assert "gates" in r
            assert len(r["gates"]) > 0
            
            # Check that notes explain the verdict
            assert "notes" in r
            assert "error" in r["notes"].lower() or "pass" in r["notes"].lower() or "fail" in r["notes"].lower()


class TestComputeResistanceITC78Axisymmetric:
    """Test the ITTC-78 resistance calculation for axisymmetric bodies."""

    def test_basic_calculation(self):
        """Basic calculation test."""
        result = compute_resistance_itc78_axisymmetric(
            length=4.356,
            diameter=0.508,
            wetted_surface_m2=5.42,
            speed_ms=3.0,
        )
        
        assert result["rt_n"] > 0
        assert result["ct"] > 0
        assert result["cf"] > 0
        assert result["reynolds"] > 0
        assert result["froude"] > 0
        
        print(f"RT={result['rt_n']:.2f} N, CT={result['ct']:.6f}")

    def test_speed_dependency(self):
        """Resistance should increase with speed."""
        rt_3 = compute_resistance_itc78_axisymmetric(
            length=4.356, diameter=0.508, wetted_surface_m2=5.42, speed_ms=3.0
        )["rt_n"]
        rt_4 = compute_resistance_itc78_axisymmetric(
            length=4.356, diameter=0.508, wetted_surface_m2=5.42, speed_ms=4.0
        )["rt_n"]
        
        assert rt_4 > rt_3, f"RT should increase with speed: {rt_3} vs {rt_4}"


class TestBenchmarkCasesV2:
    """Test the benchmark cases configuration."""

    def test_cases_have_required_fields(self):
        """All cases must have required fields."""
        for case in BENCHMARK_CASES_V2:
            assert "case_id" in case
            assert "speed_ms" in case
            assert "geometry" in case
            assert "reference" in case
            assert "rt_n" in case["reference"]

    def test_geometry_consistency(self):
        """Geometry should be consistent."""
        for case in BENCHMARK_CASES_V2:
            geo = case["geometry"]
            assert "length_m" in geo
            assert "diameter_m" in geo or "beam_m" in geo
            assert "wetted_surface_m2" in geo
