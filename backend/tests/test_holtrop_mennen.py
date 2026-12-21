"""Unit + integration tests for the Holtrop-Mennen 1982 resistance module and for
the resistance-benchmark identity audit (tools/verify/resistance_benchmark_audit.py).

The audit tests are the important ones: they lock in the finding that the
shipped benchmark dataset cannot be used as an external accuracy baseline
without first repairing its internal physics identities.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from api.domain.holtrop_mennen import (  # noqa: E402
    c7_flagged, c15_coefficient, c16_coefficient, c7_coefficient, domain_warnings,
    half_entrance_angle, holtrop_resistance, in_domain, ittc1957_cf,
    wetted_surface,
)

KVLCC2 = dict(length=320.0, beam=58.0, draft=20.8, cb=0.8098)


# ---------------------------------------------------------------------------
# elementary building blocks
# ---------------------------------------------------------------------------
def test_ittc1957_closed_form():
    re = 1.0e9
    assert ittc1957_cf(re) == pytest.approx(0.075 / (9.0 - 2.0) ** 2, rel=1e-12)


def test_ittc1957_monotone_decreasing_in_re():
    values = [ittc1957_cf(r) for r in (1e6, 1e7, 1e8, 1e9)]
    assert all(a > b for a, b in zip(values, values[1:]))


def test_ittc1957_rejects_low_re(): 
    with pytest.raises(ValueError):
        ittc1957_cf(50.0)


def test_c16_branches_continuous_at_cp_08():
    """Both 1982 branches of c16 must agree at CP = 0.8 (self-consistency check)."""
    low = 8.07981 * 0.8 - 13.8673 * 0.8 ** 2 + 6.984388 * 0.8 ** 3
    assert c16_coefficient(0.8) == pytest.approx(1.73014 - 0.7067 * 0.8, rel=1e-12)
    assert low == pytest.approx(c16_coefficient(0.7999999), rel=2e-3)


@pytest.mark.parametrize("bl,expected", [
    (0.10, 0.229577 * 0.10 ** (1 / 3)),
    (0.11, 0.11),
    (0.12, 0.12),
    (0.18, 0.18),
    (0.25, 0.25),
    (0.30, 0.5 - 0.0625 / 0.30),
    (0.40, 0.5 - 0.0625 / 0.40),
])
def test_c7_matches_published_three_branches(bl, expected):
    """Holtrop-Mennen 1982 p. 167, no fit to the DTMB reference."""
    assert c7_coefficient(bl) == pytest.approx(expected, rel=1e-12)
    assert not c7_flagged(bl)


@pytest.mark.parametrize("bl", [0.0, -0.1, float("nan"), float("inf")])
def test_c7_invalid_ratio_is_rejected(bl):
    assert c7_flagged(bl)
    with pytest.raises(ValueError):
        c7_coefficient(bl)


def test_explicit_entrance_angle_preserves_default_and_records_provenance():
    default = holtrop_resistance(**KVLCC2, speed_ms=7.5)
    replay = holtrop_resistance(**KVLCC2, speed_ms=7.5, ie_deg=default.ie_deg)
    assert replay.rt_n == pytest.approx(default.rt_n, rel=1e-12)
    assert "supplied by caller" in replay.derived["ie_deg"]
    assert "ie_deg" not in default.derived
    prescribed = holtrop_resistance(**KVLCC2, speed_ms=7.5, ie_deg=25.0)
    assert prescribed.ie_deg == 25.0
    assert prescribed.rf_n == pytest.approx(default.rf_n, rel=1e-12)
    assert prescribed.rw_n / default.rw_n == pytest.approx(
        ((90.0 - 25.0) / (90.0 - default.ie_deg)) ** -1.37565, rel=1e-12)


@pytest.mark.parametrize("ie", [0.0, 90.0, -1.0, float("nan"), float("inf"), True])
def test_invalid_entrance_angle_is_rejected(ie):
    with pytest.raises(ValueError):
        holtrop_resistance(**KVLCC2, speed_ms=7.5, ie_deg=ie)


@pytest.mark.parametrize("ratio,expected", [
    (4.0, -1.69385),
    (7.99, -1.69385),
    (8.0, -1.69385),
    (9.0, -1.2701211864406779),
    (10.0, -0.8463923728813559),
    (11.99, -0.003172033898305),
    (1727.0 ** (1.0 / 3.0), 0.0),
    (11.999, 0.0),
    (12.5, 0.0),
])
def test_c15_matches_published_three_branches(ratio, expected):
    """Holtrop-Mennen 1982 p. 167; no fit to a resistance benchmark."""
    assert c15_coefficient(ratio) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("ratio", [0.0, -1.0, float("nan"), float("inf")])
def test_c15_invalid_ratio_is_rejected(ratio):
    with pytest.raises(ValueError):
        c15_coefficient(ratio)


def test_full_hull_wave_term_uses_constant_c15():
    """Isolate the c15 contribution in the production RW path (not tank validation)."""
    L, B, T, cb, cm = 320.0, 58.0, 20.8, 0.8098, 0.9992
    fn = 0.25
    volume, cp = L * B * T * cb, cb / cm
    assert L ** 3 / volume < 512.0
    result = holtrop_resistance(L, B, T, cb, fn * math.sqrt(9.81 * L),
                                cm=cm, cwp=0.8737, ie_deg=25.0)
    m1 = (0.0140407 * L / T - 1.75254 * volume ** (1.0 / 3.0) / L
          - 4.79323 * B / L - (1.73014 - 0.7067 * cp))
    lam = 1.446 * cp - 0.03 * L / B
    m2 = -1.69385 * cp ** 2 * math.exp(-0.1 / fn ** 2)
    expected = (result.c1 * result.c2 * result.c5 * volume * 1025.0 * 9.81
                * math.exp(m1 * fn ** -0.9 + m2 * math.cos(lam / fn ** 2)))
    assert result.rw_n == pytest.approx(expected, rel=1e-12)


def test_wetted_surface_box_limit_within_regression_scatter():
    """For a rectangular box (Cb=Cm=Cwp=1) the regression must approach the exact
    wetted area L(B+2T) within a few per cent -- it is a fitted curve, not exact."""
    L, B, T = 100.0, 20.0, 10.0
    s = wetted_surface(L, B, T, 1.0, 1.0, 1.0)
    exact = L * (B + 2.0 * T)
    assert abs(s - exact) / exact < 0.05


# ---------------------------------------------------------------------------
# whole-ship resistance
# ---------------------------------------------------------------------------
def test_kvlcc2_wetted_surface_agrees_with_independent_regression():
    """Holtrop-S vs Denny-Mumford (S = 1.7 L T + nabla/T): independent regressions,
    must agree within 3 % or something in the S formula is wrong."""
    r = holtrop_resistance(speed_ms=7.97, cm=0.9992, cwp=0.8737, **KVLCC2)
    nabla = KVLCC2["cb"] * KVLCC2["length"] * KVLCC2["beam"] * KVLCC2["draft"]
    s_dm = 1.7 * KVLCC2["length"] * KVLCC2["draft"] + nabla / KVLCC2["draft"]
    assert abs(r.wetted_surface_m2 - s_dm) / s_dm < 0.03


def test_form_factor_in_physical_band():
    r = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    assert 1.05 < r.form_factor < 1.60       # full tanker, Holtrop band
    assert r.cp == pytest.approx(KVLCC2["cb"] / r.cm, rel=1e-12)


def test_components_sum_to_total():
    r = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    parts = r.rf_n + r.rw_n + r.rbulb_n + r.rtr_n + r.ra_n + r.rapp_n
    assert r.rt_n == pytest.approx(parts, rel=1e-12)
    assert r.ct == pytest.approx(r.rt_n / (0.5 * 1025.0 * 7.97 ** 2
                                          * r.wetted_surface_m2), rel=1e-12)


def test_total_resistance_increases_with_speed():
    speeds = [4.0, 6.0, 8.0, 10.0, 12.0]
    rt = [holtrop_resistance(speed_ms=v, **KVLCC2).rt_n for v in speeds]
    assert all(b > a for a, b in zip(rt, rt[1:]))


def test_wave_resistance_vanishes_at_low_froude_number():
    """RW/(nabla rho g) -> 0 as Fn -> 0 (the 1982 exponent is dominated by m1 Fn^-0.9)."""
    slow = holtrop_resistance(speed_ms=0.5, **KVLCC2)
    fast = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    assert slow.rw_n < 0.05 * fast.rw_n


def test_wave_regression_never_returns_negative_resistance():
    """The cosine interference term oscillates; RW must never come back negative
    (the clip branch is defensive -- it is not reached on the KVLCC2 sweep)."""
    for i in range(240):
        r = holtrop_resistance(speed_ms=0.4 + 0.05 * i, **KVLCC2)
        assert r.rw_n >= 0.0
    assert fast_rt_positive()


def fast_rt_positive() -> bool:
    r = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    return r.rt_n > 0.0 and math.isfinite(r.ct)


def test_domain_guard_flags_slender_axisymmetric_body():
    """SUBOFF-like envelope (B/T = 1) is far outside the regression domain."""
    assert not in_domain(4.356, 0.508, 0.508, 0.508, 0.459)
    w = domain_warnings(4.356, 0.508, 0.508, 0.508, 0.459)
    assert any("B/T" in x for x in w) and any("Cb" in x for x in w)
    assert in_domain(320.0, 58.0, 20.8, 0.8098, 0.143)


def test_half_entrance_angle_physical_band():
    r = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    assert 10.0 < r.ie_deg < 70.0


def test_derived_particulars_are_declared():
    r = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    assert "cm" in r.derived and "cwp" in r.derived
    r2 = holtrop_resistance(speed_ms=7.97, cm=0.9992, cwp=0.8737, **KVLCC2)
    assert "cm" not in r2.derived


def test_bulb_and_transom_terms_activate():
    base = holtrop_resistance(speed_ms=7.97, **KVLCC2)
    with_bulb = holtrop_resistance(speed_ms=7.97, abt=50.0, hb=6.0, t_forward=20.8, **KVLCC2)
    with_transom = holtrop_resistance(speed_ms=7.97, at=200.0, **KVLCC2)
    assert with_bulb.rbulb_n > 0.0
    assert with_transom.rtr_n > 0.0
    assert with_bulb.rt_n != pytest.approx(base.rt_n)
    assert with_transom.c5 < 1.0


def test_rejects_impossible_input():
    with pytest.raises(ValueError):
        holtrop_resistance(320.0, 58.0, 20.8, 1.4, 7.97)
    with pytest.raises(ValueError):
        holtrop_resistance(320.0, 58.0, 20.8, 0.81, -1.0)
    with pytest.raises(ValueError):
        holtrop_resistance(320.0, 58.0, 20.8, 0.81, 7.97, lcb_frac=0.30)


# ---------------------------------------------------------------------------
# benchmark dataset audit (the verification debt this work pays down)
# ---------------------------------------------------------------------------
def _load_audit_module():
    path = REPO / "tools" / "verify" / "resistance_benchmark_audit.py"
    spec = importlib.util.spec_from_file_location("resistance_audit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def audit():
    return _load_audit_module()


def test_audit_rejects_every_shipped_benchmark_case(audit):
    data = json.loads((REPO / "backend" / "data" / "benchmark_reference.json").read_text())
    results = [audit.audit_case(c) for c in data["cases"]]
    assert len(results) == 12
    for r in results:
        assert r["verdict"] == "REJECT_AS_BASELINE", r["case_id"]
        assert r["failed_identities"], r["case_id"]


def test_audit_catches_synthetic_froude_error(audit):
    case = {
        "case_id": "SYN-1", "ship_type": "GENERIC", "speed_ms": 2.572,
        "froude_number": 0.061,          # wrong by a factor of 5.6, as shipped
        "experimental_ct": 0.0045, "experimental_rt_n": 8.2,
        "geometry": {"length_m": 5.72, "beam_m": 0.759, "draft_m": 0.246,
                     "cb": 0.508, "wetted_surface_m2": 4.5},
    }
    r = audit.audit_case(case)
    assert r["identities"]["I1_froude"]["pass"] is False
    assert abs(r["identities"]["I1_froude"]["rel_err"]) > 4.0


def test_audit_accepts_a_self_consistent_synthetic_case(audit):
    L, B, T, cb, V = 320.0, 58.0, 20.8, 0.8098, 7.97
    r = holtrop_resistance(speed_ms=V, **KVLCC2)
    case = {
        "case_id": "SYN-OK", "ship_type": "GENERIC", "speed_ms": V,
        "froude_number": V / math.sqrt(9.81 * L),
        "experimental_ct": r.ct, "experimental_rt_n": r.rt_n,
        "geometry": {"length_m": L, "beam_m": B, "draft_m": T, "cb": cb,
                     "wetted_surface_m2": r.wetted_surface_m2},
    }
    res = audit.audit_case(case)
    assert res["identities"]["I1_froude"]["pass"] is True
    assert res["identities"]["I2_ct_rt"]["pass"] is True
    assert res["verdict"] == "USABLE_WITH_CAVEAT"   # displacement still untested


def test_artifact_written_by_audit_is_parseable(tmp_path, audit, monkeypatch):
    monkeypatch.setattr(audit, "OUT", tmp_path)
    monkeypatch.setattr(audit, "_figures", lambda cases: None)
    assert audit.main() == 0
    payload = json.loads((tmp_path / "audit.json").read_text())
    assert payload["verdict"] == "DATASET_REJECTED_AS_EXTERNAL_BASELINE"
    assert payload["n_rejected"] == 12
    assert (tmp_path / "table.md").exists()