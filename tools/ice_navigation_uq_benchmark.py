#!/usr/bin/env python3
"""P464-W3-N06 · Ice-navigation UQ validation benchmark driver.

Produces (all inside the work tree, deterministic / re-runnable):

* ``artifacts/p464_w3_n06/pce_coefficients.json``   -- PCE coefficient table
  (multi-index, coefficient, variance share).
* ``artifacts/p464_w3_n06/sobol_sensitivity.json``  -- Sobol' first-/total-order
  indices (PCE + Saltelli MC reference + negative control).
* ``artifacts/p464_w3_n06/validation_report.json``  -- full validation report
  (every number used in the paper-level report, machine-decided criteria).
* ``artifacts/p464_w3_n06/sensitivity_bar.png``     -- sensitivity bar chart
  (PCE vs MC, first-order + interaction).
* ``artifacts/p464_w3_n06/response_surface_contour.png`` -- R_ice(h, C) response
  surface (full model) with the PCE surrogate error field.

Run::

    python3 tools/ice_navigation_uq_benchmark.py [--outdir artifacts/p464_w3_n06]

All numbers are programmatic (zero hand-copy): the JSON documents are the only
source of truth for the report.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from services.ice_navigation_uq import (  # noqa: E402
    H_LOWER,
    H_UPPER,
    R_OPEN,
    ice_marginals,
    ice_resistance_response,
    run_validation,
    validation_report_json,
)


def _r(x: float, nd: int = 6) -> float:
    return float(round(float(x), nd))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--outdir", default=str(ROOT / "artifacts" / "p464_w3_n06"))
    args = ap.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    # ---- run the full validation pipeline (deterministic) ------------------
    result = run_validation()
    report = result.as_dict()

    # ---- 1. PCE coefficient table ------------------------------------------
    coef_path = outdir / "pce_coefficients.json"
    coef_path.write_text(json.dumps(report["coefficient_table"], indent=2))

    # ---- 2. Sobol' sensitivity ----------------------------------------------
    sobol_doc = {
        "case_id": "P464-W3-N06",
        "inputs": report["inputs"],
        "pce_sobol": report["sobol"]["pce"],
        "mc_reference": report["sobol"]["monte_carlo_reference"],
        "errors_vs_mc": report["sobol"]["errors_vs_mc"],
        "negative_control": report["negative_control"],
        "criteria": {k: v for k, v in report["criteria"].items() if isinstance(v, dict) and "pass" in v},
    }
    sobol_path = outdir / "sobol_sensitivity.json"
    sobol_path.write_text(json.dumps(sobol_doc, indent=2))

    # ---- 3. full validation report ------------------------------------------
    report_path = outdir / "validation_report.json"
    report_path.write_text(validation_report_json(result))

    # ---- 4. sensitivity bar chart -------------------------------------------
    _sensitivity_bar(outdir / "sensitivity_bar.png", report)

    # ---- 5. response surface contour ----------------------------------------
    _response_surface_contour(outdir / "response_surface_contour.png", result)

    print(f"artifacts written to {outdir}")
    for p in sorted(outdir.iterdir()):
        print(f"  {p.name}  ({p.stat().st_size} bytes)")


def _sensitivity_bar(path: Path, report: Dict) -> None:
    """Grouped bar: first-order bars (h, C, hC) + total-order bars (h, C)."""
    pce = report["sobol"]["pce"]
    mc = report["sobol"]["monte_carlo_reference"]
    names = ["h", "C"]
    s1_pce = [pce["first_order"][n] for n in names]
    s1_mc = [mc["first_order"][n] for n in names]
    st_pce = [pce["total_order"][n] for n in names]
    st_mc = [mc["total_order"][n] for n in names]
    s_hc_pce = 1.0 - pce["sum_first_order"]
    s_hc_mc = 1.0 - (mc["first_order"]["h"] + mc["first_order"]["C"])

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(3)
    w = 0.35
    pce_vals = [s1_pce[0], s1_pce[1], s_hc_pce]
    mc_vals = [s1_mc[0], s1_mc[1], s_hc_mc]
    b1 = ax.bar(x - w / 2, pce_vals, w, label="PCE (order 3)", color="#1f77b4")
    b2 = ax.bar(x + w / 2, mc_vals, w, label="Monte-Carlo (N=10 000)", color="#ff7f0e")
    for b in list(b1) + list(b2):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.01,
                f"{b.get_height():.3f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(["$S_h$", "$S_C$", "$S_{hC}$"])
    ax.set_ylabel("Sobol' index")
    ax.set_ylim(0, 0.75)
    ax.legend(loc="upper right")
    ax.set_title("P464-W3-N06 · Sobol' sensitivity of $R_{ice}(h, C)$\n"
                 "(first-order + interaction)")
    # total-order annotations below the title
    for i, n in enumerate(names):
        ax.text(x[i] - w / 2, 0.70, f"$S_{{T,{n}}}$={st_pce[i]:.3f}",
                ha="center", fontsize=8, color="#1f77b4")
        ax.text(x[i] + w / 2, 0.70, f"$S_{{T,{n}}}$={st_mc[i]:.3f}",
                ha="center", fontsize=8, color="#ff7f0e")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _response_surface_contour(path: Path, result) -> None:
    """Contour of the full-model R_ice(h, C) with the PCE surrogate error field."""
    pce = result.pce
    hs = np.linspace(0.3, 1.5, 60)
    Cs = np.linspace(0.02, 0.98, 60)
    H, C = np.meshgrid(hs, Cs)
    R_full = np.array([[ice_resistance_response(h, c) for h in hs] for c in Cs])
    X = np.column_stack([H.ravel(), C.ravel()])
    R_pce = pce.predict_physical(X).reshape(H.shape)
    err = (R_pce - R_full) / R_full

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    cf0 = axes[0].contourf(H, C, R_full, levels=20, cmap="viridis")
    fig.colorbar(cf0, ax=axes[0], label="$R_{ice}$ (kN)")
    axes[0].set_xlabel("ice thickness $h$ (m)")
    axes[0].set_ylabel("ice concentration $C$")
    axes[0].set_title("Full model $R_{ice}(h,C) = C\\,R_{level}(h) + (1-C)\\,R_{open}$")

    cf1 = axes[1].contourf(H, C, err * 100, levels=21, cmap="RdBu_r")
    fig.colorbar(cf1, ax=axes[1], label="PCE relative error (%)")
    axes[1].set_xlabel("ice thickness $h$ (m)")
    axes[1].set_ylabel("ice concentration $C$")
    axes[1].set_title(f"Order-{pce.order} Legendre PCE surrogate error\n"
                      f"(LOO CV = {pce.design['loo_relative_residual'] * 100:.2f}%)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
