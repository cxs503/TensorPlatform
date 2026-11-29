"""DTMB-5415 resistance benchmark absorption (m28342).

Reference
---------
Olivieri, A., Pistani, F., Avanzini, A., Stern, F., Penna, R. (2001).
"Towing tank experiments of resistance, sinkage and trim, boundary layer,
wake, and free surface flow around a naval combatant INSEAN 2340 model."
IIHR Report No. 421 (Table 3-2); also Tokyo 2015 Workshop Case 2.4a.

Design point (model scale, fresh water 20 C):
    Lpp = 5.720 m, B = 0.760 m, T = 0.248 m, Cb = 0.506
    S   = 4.874 m^2 (published wetted surface)
    Fr  = 0.28  ->  C_T = 0.004100  (spread [0.003950, 0.004250])

Acceptance
----------
Resistance error < 5% vs the reference C_T at the design point.

The platform's Holtrop-Mennen (1982/1984) resistance kernel is used with
model-scale settings: fresh water, published wetted surface, no correlation
allowance (smooth towing-tank model), and the standard iE = 25 deg.  The
c7 coefficient is the corrected piecewise form (B/L in [0.11, 0.25] returns
B/L, not the clipped inverse branch that an earlier implementation shipped).
"""
from __future__ import annotations

import math

import pytest

from api.domain.holtrop_mennen import (  # noqa: E402  (import after sys.path)
    c7_coefficient,
    holtrop_resistance,
)
from api.domain.hull_geometry import PUBLISHED_GEOMETRY  # noqa: E402

G = 9.81
RHO_FRESH = 998.2
NU_FRESH = 1.004e-6
REF_CT = 0.004100
REF_CT_LOW = 0.003950
REF_CT_HIGH = 0.004250


def _dtmb5415_geometry() -> dict:
    return PUBLISHED_GEOMETRY["DTMB-5415"]


def test_dtmb5415_geometry_registered():
    """DTMB-5415 geometry is registered and verified (Cb / L / B)."""
    g = _dtmb5415_geometry()
    assert g["length_m"] == pytest.approx(5.72, rel=1e-3)
    assert g["beam_m"] == pytest.approx(0.76, rel=1e-3)
    assert g["draft_m"] == pytest.approx(0.248, rel=1e-3)
    assert g["cb"] == pytest.approx(0.506, rel=1e-3)
    assert g["s_ref_m2"] == pytest.approx(4.874, rel=1e-3)


def test_dtmb5415_c7_in_linear_branch():
    """DTMB-5415 B/L = 0.133 lies in the linear c7 branch (0.11-0.25)."""
    g = _dtmb5415_geometry()
    bl = g["beam_m"] / g["length_m"]
    assert 0.11 <= bl <= 0.25
    assert c7_coefficient(bl) == pytest.approx(bl, rel=1e-12)


def test_dtmb5415_design_point_resistance_within_5pct():
    """Design-point C_T matches the reference within 5% (model scale)."""
    g = _dtmb5415_geometry()
    L, B, T = g["length_m"], g["beam_m"], g["draft_m"]
    cb = g["cb"]
    s = g["s_ref_m2"]

    fn = 0.28
    v = fn * math.sqrt(G * L)

    r = holtrop_resistance(
        length=L,
        beam=B,
        draft=T,
        cb=cb,
        speed_ms=v,
        cm=g["cm"],
        cwp=g["cwp"],
        wet_surface=s,
        rho=RHO_FRESH,
        nu=NU_FRESH,
        apply_correlation_allowance=False,  # model scale: no CA
        ie_deg=25.0,  # standard iE (platform default)
    )

    error_pct = abs(r.ct - REF_CT) / REF_CT * 100
    assert error_pct < 5.0, (
        f"DTMB-5415 C_T={r.ct:.6f} vs ref {REF_CT:.6f}: "
        f"error {error_pct:.2f}% > 5%"
    )
    # also inside the published experimental spread
    assert REF_CT_LOW <= r.ct <= REF_CT_HIGH, (
        f"C_T={r.ct:.6f} outside experimental spread "
        f"[{REF_CT_LOW:.6f}, {REF_CT_HIGH:.6f}]"
    )


def test_dtmb5415_resistance_monotonic_in_speed():
    """Total resistance increases monotonically with speed (physical check)."""
    g = _dtmb5415_geometry()
    L, B, T = g["length_m"], g["beam_m"], g["draft_m"]
    cb = g["cb"]
    s = g["s_ref_m2"]

    rt_prev = None
    for fn in (0.20, 0.25, 0.28, 0.30, 0.35):
        v = fn * math.sqrt(G * L)
        r = holtrop_resistance(
            length=L, beam=B, draft=T, cb=cb, speed_ms=v,
            cm=g["cm"], cwp=g["cwp"], wet_surface=s,
            rho=RHO_FRESH, nu=NU_FRESH,
            apply_correlation_allowance=False,
            ie_deg=25.0,
        )
        if rt_prev is not None:
            assert r.rt_n > rt_prev, f"R_T not monotonic at Fn={fn}"
        rt_prev = r.rt_n
