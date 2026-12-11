#!/usr/bin/env python3
"""Independent re-verification of report 30800 (TP-COUPLING-STABILITY, m31454).

Mission m31457 (adversarial-review skill). Goal: independently verify that the
*measured* fixed-point spectral radius of the partitioned ice-structure coupling
reproduces the closed form  rho = |1 - omega*(1+mu)|  with the claimed accuracy,
and that the measured stability boundary reproduces  mu_c = (2-omega)/omega.

Independence measures (deliberately NOT reusing benchmarks/.../run.py):
  C1  Reproduce the exact claimed numbers at the reference point
      (bit-for-bit comparison against results.json / verdict.json values).
  C2  2-D grid (mu x omega): measured rho vs closed form |1-omega(1+mu)|.
      A single-point PASS can be a coincidence; a grid cannot.
  C3  Reference-function audit: verify compute_analytical_spectral_radius /
      compute_critical_mu actually implement the formulas the report cites
      (guard against the reference being redefined to match the measurement).
  C4  Independent estimator cross-check: (a) if a residual history is exposed,
      recompute the residual-ratio estimator from raw residuals myself;
      (b) t_end invariance: the spectral radius is a property of the iteration
      map, so it must not depend on the simulated duration.
  C5  dt-bias scaling: the report attributes the 2.5e-5 offset to an O(dt^2)
      discretization bias; halving dt must shrink the bias by ~4x.
  C6  mu_c at additional omega values (0.8, 1.2) vs (2-omega)/omega.
  C7  Degenerate-point check: omega=0.5, mu=0.5 must converge in <3
      sub-iterations (estimator invalid, as flagged in the report).

Solver source: /root/tensor-ecosystem/TensorPhysics (main, read-only).
Per the m31450 audit tamper_check, the case commits (m31447/m31454) only ADD
files under benchmarks/ and docs/; the solver on main is therefore identical
to the one used by the case.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

SRC = "/root/tensor-ecosystem/TensorPhysics/src"
sys.path.insert(0, SRC)

from tensorphysics.ice_structure import (  # noqa: E402
    StabilityAnalyzer,
    compute_analytical_spectral_radius,
    compute_critical_mu,
)

OUT = Path(__file__).resolve().parent
CASE = OUT / "case"

# Claimed values (from case/results.json + verdict.json, extracted verbatim)
CLAIMED = {
    "rho_got": 0.5000250015478147,
    "rho_ref": 0.5,
    "rho_rel_error": 5.000309562941396e-05,
    "mu_c_got": 0.9999749997714666,
    "mu_c_ref": 1.0,
    "mu_c_rel_error": 2.500022853335615e-05,
    "find_critical_mu_diag": 0.9033203125,
    "omega05_rho_measured": 1.2500875409754705e-05,
    "omega05_iterations": 2,
}

P = dict(dt=0.001, t_end=0.1, tol=1e-8, max_iter=100,
         m_s=1.0, k_s=100.0, c_s=1.0)


def make_analyzer(**over):
    kw = dict(P)
    kw.update(over)
    return StabilityAnalyzer(m_s=kw["m_s"], k_s=kw["k_s"], c_s=kw["c_s"],
                             dt=kw["dt"], t_end=kw["t_end"], tol=kw["tol"],
                             max_iter=kw["max_iter"])


def closed_rho(mu: float, omega: float) -> float:
    """Closed form as cited by the report (my own transcription)."""
    return abs(1.0 - omega * (1.0 + mu))


def closed_mu_c(omega: float) -> float:
    return (2.0 - omega) / omega


def bisect_measured_mu_c(an, omega, lo=0.05, hi=2.0, iters=45):
    """Bisect on the MEASURED rho crossing 1 (same declared measurement
    principle as the case, but my own implementation)."""
    rlo = an.test_stability(lo, omega).spectral_radius
    rhi = an.test_stability(hi, omega).spectral_radius
    if not (rlo < 1.0 < rhi):
        return None, rlo, rhi
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        rm = an.test_stability(mid, omega).spectral_radius
        if rm < 1.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), rlo, rhi


def main() -> int:
    t0 = time.time()
    out = {"checks": {}, "grid": [], "mu_c": [], "dt_bias": [],
           "estimator": {}, "wall_time_s": 0.0}
    an = make_analyzer()

    # ---------------- C1: reproduce claimed numbers ----------------
    res = an.test_stability(0.5, 1.0)
    rho_got = res.spectral_radius
    mu_c_got, rlo, rhi = bisect_measured_mu_c(an, 1.0)
    diag = an.find_critical_mu(1.0, tol=0.01)
    res05 = an.test_stability(0.5, 0.5)
    c1 = {
        "rho_got": rho_got,
        "rho_got_claimed": CLAIMED["rho_got"],
        "rho_bit_equal": rho_got == CLAIMED["rho_got"],
        "rho_rel_err_vs_ref": abs(rho_got - 0.5) / 0.5,
        "rho_rel_err_claimed": CLAIMED["rho_rel_error"],
        "mu_c_got": mu_c_got,
        "mu_c_got_claimed": CLAIMED["mu_c_got"],
        "mu_c_rel_err_vs_ref": abs(mu_c_got - 1.0),
        "mu_c_rel_err_claimed": CLAIMED["mu_c_rel_error"],
        "find_critical_mu_diag": diag,
        "find_critical_mu_diag_claimed": CLAIMED["find_critical_mu_diag"],
        "omega05_rho_measured": res05.spectral_radius,
        "omega05_rho_claimed": CLAIMED["omega05_rho_measured"],
        "omega05_iterations": res05.iterations,
        "omega05_iterations_claimed": CLAIMED["omega05_iterations"],
        "iterations_at_ref": res.iterations,
        "converged_at_ref": res.converged,
    }
    c1["pass"] = (
        c1["rho_bit_equal"]
        and abs(c1["mu_c_got"] - CLAIMED["mu_c_got"]) < 1e-9
        and abs(c1["find_critical_mu_diag"] - CLAIMED["find_critical_mu_diag"]) < 1e-9
        and c1["omega05_iterations"] == CLAIMED["omega05_iterations"]
    )
    out["checks"]["C1_reproduce_claimed"] = c1

    # ---------------- C2: 2-D grid measured vs closed form ----------------
    grid_pass = True
    for mu in (0.1, 0.3, 0.5, 0.7, 0.9, 1.2, 1.5):
        for omega in (0.5, 0.8, 1.0, 1.2):
            r = an.test_stability(mu, omega)
            rc = closed_rho(mu, omega)
            row = {
                "mu": mu, "omega": omega,
                "rho_measured": r.spectral_radius,
                "rho_closed": rc,
                "iterations": r.iterations,
                "converged": r.converged,
                "estimator_valid": r.iterations >= 3,
            }
            if rc > 0:
                row["rel_err"] = abs(r.spectral_radius - rc) / rc
            else:
                row["rel_err"] = None
            out["grid"].append(row)
            # acceptance: where the estimator is valid and the closed form is
            # not pathologically close to 0, require the case tolerance 1%
            if row["estimator_valid"] and rc > 0.05:
                if row["rel_err"] is None or row["rel_err"] > 0.01:
                    grid_pass = False
    out["checks"]["C2_grid"] = {
        "n_points": len(out["grid"]),
        "max_rel_err_valid_points": max(
            (g["rel_err"] for g in out["grid"]
             if g["estimator_valid"] and g["rho_closed"] > 0.05
             and g["rel_err"] is not None), default=None),
        "pass": grid_pass,
    }

    # ---------------- C3: reference-function audit ----------------
    c3 = {}
    for (mu, omega) in [(0.5, 1.0), (0.3, 0.8), (1.2, 1.2), (0.7, 0.5)]:
        f = compute_analytical_spectral_radius(mu, omega)
        c3[f"rho_fn(mu={mu},omega={omega})"] = {
            "fn": f, "closed": closed_rho(mu, omega),
            "match": math.isclose(f, closed_rho(mu, omega), rel_tol=1e-12),
        }
    for omega in (0.8, 1.0, 1.2):
        f = compute_critical_mu(omega)
        c3[f"muc_fn(omega={omega})"] = {
            "fn": f, "closed": closed_mu_c(omega),
            "match": math.isclose(f, closed_mu_c(omega), rel_tol=1e-12),
        }
    c3["pass"] = all(v["match"] for v in c3.values() if isinstance(v, dict))
    out["checks"]["C3_reference_functions"] = c3

    # ---------------- C4: independent estimator cross-check ----------------
    attrs = sorted(a for a in dir(res) if not a.startswith("_"))
    c4 = {"stability_result_attrs": attrs}
    hist = None
    for name in ("residuals", "residual_history", "history", "resid_history",
                 "residuals_per_step", "convergence_history"):
        if hasattr(res, name):
            hist = getattr(res, name)
            c4["history_attr"] = name
            break
    if hist is not None:
        try:
            flat = [float(x) for x in (hist if isinstance(hist, (list, tuple))
                                       else hist)]
            ratios = [abs(flat[i + 1] / flat[i])
                      for i in range(len(flat) - 1) if abs(flat[i]) > 1e-300]
            if ratios:
                med = sorted(ratios)[len(ratios) // 2]
                c4["my_median_ratio"] = med
                c4["api_spectral_radius"] = res.spectral_radius
                c4["ratio_vs_api"] = (abs(med - res.spectral_radius)
                                      / res.spectral_radius
                                      if res.spectral_radius else None)
        except Exception as e:  # noqa: BLE001
            c4["history_parse_error"] = repr(e)
    # t_end invariance (property of the iteration map, not of the duration)
    an_short = make_analyzer(t_end=0.05)
    rho_short = an_short.test_stability(0.5, 1.0).spectral_radius
    c4["rho_t_end_0.1"] = rho_got
    c4["rho_t_end_0.05"] = rho_short
    c4["t_end_invariance_rel_diff"] = abs(rho_short - rho_got) / rho_got
    c4["pass"] = c4["t_end_invariance_rel_diff"] < 1e-6
    out["checks"]["C4_estimator"] = c4

    # ---------------- C5: dt-bias scaling (O(dt^2) claim) ----------------
    bias1 = rho_got - 0.5
    an_half = make_analyzer(dt=0.0005)
    rho_half = an_half.test_stability(0.5, 1.0).spectral_radius
    bias_half = rho_half - 0.5
    c5 = {
        "bias_dt_1e-3": bias1,
        "bias_dt_5e-4": bias_half,
        "shrink_factor": bias1 / bias_half if bias_half else None,
        "expected_shrink_if_Odt2": 4.0,
        "pass": (bias_half > 0 and 2.5 < (bias1 / bias_half) < 5.5),
    }
    out["checks"]["C5_dt_bias"] = c5

    # ---------------- C6: mu_c at extra omega values ----------------
    c6_pass = True
    for omega in (0.8, 1.0, 1.2):
        got, rlo, rhi = bisect_measured_mu_c(an, omega)
        ref = closed_mu_c(omega)
        row = {"omega": omega, "mu_c_measured": got, "mu_c_closed": ref,
               "rel_err": abs(got - ref) / ref if got is not None else None,
               "bracket": [rlo, rhi]}
        out["mu_c"].append(row)
        if got is None or row["rel_err"] > 0.01:
            c6_pass = False
    out["checks"]["C6_mu_c_extra_omega"] = {"pass": c6_pass}

    # ---------------- C7: degenerate point ----------------
    c7 = {
        "omega05_iterations": res05.iterations,
        "degenerate_as_claimed": res05.iterations < 3,
        "pass": res05.iterations < 3,
    }
    out["checks"]["C7_degenerate_point"] = c7

    out["wall_time_s"] = round(time.time() - t0, 2)
    out["overall_pass"] = all(
        v.get("pass", False) for k, v in out["checks"].items())

    (OUT / "independent_check.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=float))
    print(json.dumps({k: v.get("pass") for k, v in out["checks"].items()},
                     indent=1))
    print("overall_pass:", out["overall_pass"], " wall:", out["wall_time_s"])
    return 0 if out["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
