"""
Mission m1388 — benchmark validation chain: live (mock-free) verification tests.

These tests reproduce the two defects found during the audit and pin the fixes:

1. The chain must produce *physical* numbers without any HTTP hop
   (previously: ``calc_ct = 0.0`` / ``error_pct = 999`` for every case because
   the remote call used a wrong schema and the endpoint never returned ``ct``).
2. The reference dataset must be gated: rows failing the Ct-Rt identity, the
   Froude identity or the friction floor are ``withheld`` and cannot yield a
   ``pass`` even when the numeric error happens to be small.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from api.calculations import ResistanceRequest, calc_resistance
from api.domain.ship_benchmark import (
    BenchmarkValidateRequest,
    _call_resistance_api,
    benchmark_validate,
    list_benchmark_cases,
    audit_benchmark_cases,
)
from services.benchmark_dataset_audit import (
    CONSISTENT,
    INCONSISTENT,
    PARTIAL,
    assess_case,
    load_and_assess,
)
from api.domain.ship_resistance import (
    ct_from_rt,
    froude_number,
    ittc57_cf,
    schoenherr_cf,
)
from api.domain.holtrop_mennen import (
    holtrop_resistance,
    RHO_SEAWATER,
)
from api.domain.hull_geometry import PUBLISHED_GEOMETRY


# ---------------------------------------------------------------------------
# Physics core — now uses Holtrop-Menner as the canonical model
# ---------------------------------------------------------------------------

class TestResistanceCore:
    def test_endpoint_matches_core(self):
        """Endpoint output must equal the Holtrop-Menner core (single source of truth)."""
        req = ResistanceRequest()  # SUBOFF defaults
        resp = asyncio.run(calc_resistance(req))
        
        # Use published wetted surface for known hulls
        wet_surface = req.wetted_surface_m2
        if wet_surface is None and req.ship_type in ("SUBOFF", "KVLCC2", "DTMB-5415"):
            wet_surface = PUBLISHED_GEOMETRY[req.ship_type].get("s_ref_m2")
        
        core = holtrop_resistance(
            length=req.length, beam=req.beam, draft=req.draft, cb=req.cb,
            speed_ms=req.speed_ms, rho=req.water_density, nu=req.kinematic_viscosity,
            wet_surface=wet_surface,
        )
        # endpoint rounds to 4 decimals (N) / 8 decimals (Ct)
        assert resp.total_resistance_n == pytest.approx(core.rt_n, abs=1e-3)
        assert resp.frictional_resistance_n == pytest.approx(
            core.rf_n / core.form_factor, abs=1e-3)
        assert resp.total_resistance_coefficient == pytest.approx(core.ct, abs=1e-8)

    def test_friction_line_cross_check_schoenherr(self):
        """ITTC-1957 vs Schoenherr: two independent correlations.

        They agree within 3% for Re >= 1e7 (the range relevant to the benchmark
        hulls) and are *documented* to diverge more at Re = 1e6, which is why the
        divergence is asserted as a bounded fact rather than forced to pass.
        """
        for re in (1e7, 1e8, 1e9):
            cf57, cfsch = ittc57_cf(re), schoenherr_cf(re)
            assert abs(cf57 - cfsch) / cfsch < 0.03, (re, cf57, cfsch)
        cf57, cfsch = ittc57_cf(1e6), schoenherr_cf(1e6)
        div = abs(cf57 - cfsch) / cfsch
        assert 0.03 < div < 0.12, (cf57, cfsch, div)

    def test_ct_rt_identity_roundtrip(self):
        """Ct = Rt / (0.5 * rho * S * V^2) must hold exactly."""
        r = holtrop_resistance(4.356, 0.508, 0.508, 0.542, 3.0)
        q = 0.5 * RHO_SEAWATER * r.wetted_surface_m2 * 3.0 ** 2
        assert r.ct == pytest.approx(r.rt_n / q, rel=1e-12)

    def test_residual_zero_below_froude_floor(self):
        """At very low Fn, wave resistance should be negligible."""
        r = holtrop_resistance(320.0, 58.0, 20.8, 0.8098, 0.2)
        assert r.rw_n < 1.0  # negligible compared to total

    def test_froude_number_definition(self):
        assert froude_number(3.0, 4.356) == pytest.approx(3.0 / (9.81 * 4.356) ** 0.5, rel=1e-12)


# ---------------------------------------------------------------------------
# Defect 1: chain must work without the HTTP hop
# ---------------------------------------------------------------------------

class TestChainLive:
    def test_in_process_resistance_returns_numbers(self):
        from api.domain.ship_benchmark import SHIP_GEOMETRY
        out = _call_resistance_api("KVLCC2", 7.717, SHIP_GEOMETRY["KVLCC2"])
        assert out is not None
        assert out["transport"] == "in_process"
        assert 0.0 < out["ct"] < 0.05
        assert out["rt_n"] > 0.0

    def test_benchmark_validate_no_mocks(self):
        resp = benchmark_validate(BenchmarkValidateRequest(ship_type="KVLCC2", benchmark_id="all"))
        assert len(resp.results) == 4
        for r in resp.results:
            assert r.calc_ct > 0.0, f"{r.case_id}: chain produced calc_ct=0 (transport defect回归)"
            assert r.error_pct < 999.0
            assert r.calc_rt_n and r.calc_rt_n > 0.0
        assert resp.summary["transport"] == "in_process"

    def test_no_bogus_cfd_recommendation_without_verified_rows(self):
        """KVLCC2 rows are PARTIAL -> withheld, so no accuracy verdict may fire."""
        resp = benchmark_validate(BenchmarkValidateRequest(ship_type="KVLCC2", benchmark_id="all"))
        assert resp.summary["verified_cases"] == 0
        assert resp.summary["pass_rate_verified"] is None
        assert resp.summary["algorithm_upgrade_recommended"] is False
        assert "NO VERIFIED REFERENCE ROWS" in resp.summary["recommendation"]


# ---------------------------------------------------------------------------
# Defect 2: dataset gate
# ---------------------------------------------------------------------------

class TestDatasetAudit:
    @pytest.fixture(scope="class")
    def audit(self):
        return audit_benchmark_cases()

    def test_suboff_rows_consistent_under_canon_v3(self, audit):
        """Canon v3.0 supersedes the m1388 verdict for SUBOFF.

        m1388 graded the SUBOFF rows INCONSISTENT because the Rt column looked
        7.4x too large against Ct with the *platform model* wetted area.  Canon
        v3.0 re-derived S from the reference itself and pinned the fluid to fresh
        water at 998.2 kg/m3 (Roddy 1990), which reproduces Rt = 92.52 N at
        3 m/s -- the rows close to <1 %.  The identity *gate* is unchanged; the
        dataset *verdict* is canon's.
        """
        rows = {r["case_id"]: r for r in audit["cases"]}
        for i in range(1, 5):
            row = rows[f"SUBOFF-0{i}"]
            assert row["status"] == CONSISTENT, row
            assert row["failed_checks"] == []

    def test_ct_rt_mismatch_is_still_rejected(self):
        """The Ct-Rt identity gate itself must keep firing (mechanism test)."""
        r = holtrop_resistance(4.356, 0.508, 0.508, 0.542, 3.0)
        corrupt = {
            "case_id": "SYNTH-MISMATCH", "ship_type": "SUBOFF", "speed_ms": 3.0,
            "froude_number": froude_number(3.0, 4.356),
            "experimental_ct": r.ct, "experimental_rt_n": r.rt_n * 7.4,
            "geometry": {"length_m": 4.356, "wetted_surface_m2": r.wetted_surface_m2},
        }
        row = assess_case(corrupt)
        assert row["status"] == INCONSISTENT
        assert "resistance_closure" in row["failed_checks"]

    def test_dtmb_rows_withheld_for_missing_wetted_area(self, audit):
        """DTMB-5415 rows carry no measured wetted surface -> withheld (canon)."""
        rows = {r["case_id"]: r for r in audit["cases"]}
        for i in range(1, 4):
            row = rows[f"DTMB5415-0{i}"]
            assert row["status"] == PARTIAL
            assert "resistance_closure" in row["checks_not_run"]

    def test_kvlcc2_partial_because_no_wetted_area(self, audit):
        rows = {r["case_id"]: r for r in audit["cases"]}
        for i in range(1, 5):
            row = rows[f"KVLCC2-0{i}"]
            assert row["status"] == PARTIAL
            assert "resistance_closure" in row["checks_not_run"]

    def test_dataset_verified_and_withheld_counts(self, audit):
        """Canon v3.0: 4 SUBOFF rows verified, 8 full-hull rows withheld."""
        assert audit["total_cases"] == 12
        assert audit["verified_cases"] == 4
        assert audit["withheld_cases"] == 8
        assert audit["status_counts"] == {CONSISTENT: 4, PARTIAL: 8, INCONSISTENT: 0}
        assert audit["verifiable_accuracy_claim"] is True

    def test_friction_floor_rejects_sub_friction_ct(self):
        bad = {
            "case_id": "SYNTH-01", "ship_type": "KVLCC2", "speed_ms": 7.717,
            "froude_number": froude_number(7.717, 320.0),
            "experimental_ct": 0.0005, "geometry": {"length_m": 320.0},
        }
        row = assess_case(bad)
        assert "friction_floor" in row["failed_checks"]
        assert row["status"] == INCONSISTENT

    def test_synthetic_consistent_row_passes(self):
        """A row built from the identity itself must be graded CONSISTENT."""
        r = holtrop_resistance(4.356, 0.508, 0.508, 0.542, 3.0)
        good = {
            "case_id": "SYNTH-OK", "ship_type": "SUBOFF", "speed_ms": 3.0,
            "froude_number": froude_number(3.0, 4.356),
            "experimental_ct": r.ct, "experimental_rt_n": r.rt_n,
            "geometry": {"length_m": 4.356, "wetted_surface_m2": r.wetted_surface_m2},
        }
        row = assess_case(good)
        assert row["status"] == CONSISTENT
        assert row["withheld"] is False


# ---------------------------------------------------------------------------
# Gate semantics: small numeric error must not rescue an unusable reference row
# ---------------------------------------------------------------------------

class TestWithheldGate:
    def test_perfect_error_still_withheld_on_bad_row(self):
        """A zero-error match must not rescue a reference row that fails audit.

        Under canon v3.0 the shipped SUBOFF rows are CONSISTENT, so the gate is
        exercised on an injected corrupt row: the audit is what decides, not the
        numeric coincidence.
        """
        from api.domain.ship_benchmark import _load_benchmark_data
        data = _load_benchmark_data()
        case = next(c for c in data["cases"] if c["case_id"] == "SUBOFF-01")
        corrupt = dict(case)
        corrupt["experimental_rt_n"] = case["experimental_rt_n"] * 7.4  # breaks Ct-Rt
        data = {**data, "cases": [corrupt]}
        fake = {"ct": case["experimental_ct"], "rt_n": case["experimental_rt_n"],
                "wetted_surface_m2": 5.42, "method": "fake", "transport": "fake"}
        with patch("api.domain.ship_benchmark._load_benchmark_data", return_value=data), \
             patch("api.domain.ship_benchmark._call_resistance_api", return_value=fake):
            resp = benchmark_validate(
                BenchmarkValidateRequest(ship_type="SUBOFF", benchmark_id="SUBOFF-01"))
        r = resp.results[0]
        assert r.error_pct == 0.0
        assert r.withheld is True
        assert r.pass_ is False
        assert "DATASET-WITHHELD" in r.note
        assert resp.summary["verified_cases"] == 0


# ---------------------------------------------------------------------------
# Listing endpoint exposes the audit status
# ---------------------------------------------------------------------------

def test_case_listing_reports_dataset_status():
    out = list_benchmark_cases(ship_type="SUBOFF")
    assert out["total"] == 4
    # canon v3.0 adjudicated the SUBOFF rows as CONSISTENT (fresh water, 92.52 N)
    assert set(out["dataset_status"].values()) == {"CONSISTENT"}
