#!/usr/bin/env python3
"""m31632 — Thin Plate Deflection benchmark (TensorPlatform).

Case (predeclared, see case.json):
  Simply supported square plate, side a, thickness t, uniform transverse load q.
  Governing:  D * nabla^4 w = q,   w = 0 and M_n = 0 on all four edges.

Numerical method (independent of the reference):
  Two-Poisson finite difference, 5-point Laplacian, homogeneous Dirichlet BCs.
    Step 1:  nabla^2 phi = q/D,  phi = 0 on boundary
             (phi = nabla^2 w; on a simply supported edge M_n = -D(w_nn + nu w_tt) = 0
              and w = 0 on the edge => w_tt = 0 => phi = (1-nu) w_tt = 0)
    Step 2:  nabla^2 w = phi,  w = 0 on boundary.
  Sparse symmetric positive-definite system solved with SuperLU.

Reference (analytical, Navier double Fourier series, simply supported rectangle):
  w(x,y) = (16 q / (pi^6 D)) * sum_{m,n odd}
           sin(m pi x / a) sin(n pi y / b) / [ m n (m^2/a^2 + n^2/b^2)^2 ]
  Center of a square plate: w_c = alpha * q a^4 / D, alpha = 16/pi^6 * S,
  S = sum_{m,n odd} 1/[mn(m^2+n^2)^2]  (Timoshenko: alpha ~ 0.00406).

Predeclared decision rule (fixed BEFORE inspecting results):
  PASS  iff  |w_num(center) - w_ref(center)| / w_ref(center) < 3%
  evaluated on the finest grid of the predeclared convergence ladder.
  Honest FAIL is reported as-is; no threshold tuning after the fact.
"""
from __future__ import annotations

import json
import math
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.sparse import diags, eye, kron
from scipy.sparse.linalg import splu

OUT = Path(__file__).resolve().parent

CASE = {
    "case_id": "m31632-thin-plate-deflection",
    "description": "Simply supported square plate, uniform load, center deflection vs Navier series",
    "geometry": {"a": 1.0, "b": 1.0, "t": 0.1},
    "material": {"E": 200.0e9, "nu": 0.3},
    "load": {"q": 1.0e4, "type": "uniform_pressure_Pa"},
    "bc": "simply_supported_all_edges (w=0, M_n=0)",
    "numerical": "two-Poisson FDM, 5-point Laplacian, Dirichlet, SuperLU",
    "reference": "Navier double Fourier series (odd m,n), truncated",
    "grids": [40, 80, 160, 320],
    "nterms_center": 301,
    "nterms_field": 101,
    "pass_threshold_rel_err": 0.03,
    "decision_rule": "PASS iff center relative error < 3% on finest grid (N=320)",
}


def flexural_rigidity(E: float, t: float, nu: float) -> float:
    return E * t ** 3 / (12.0 * (1.0 - nu ** 2))


def navier_center(q: float, a: float, D: float, nterms: int = 301):
    """Center deflection of simply supported square plate, uniform load."""
    m = np.arange(1, 2 * nterms, 2)
    s = np.sin(m * math.pi / 2.0)  # sin(m*pi/2) = +/-1 for odd m (alternating signs)
    M, N = np.meshgrid(m, m, indexing="ij")
    S = float(np.sum((s[:, None] * s[None, :]) / (M * N * (M ** 2 + N ** 2) ** 2)))
    alpha = 16.0 / math.pi ** 6 * S
    return alpha * q * a ** 4 / D, alpha, S


def navier_field(q: float, a: float, D: float, x, y, nterms: int = 101):
    """Navier series field on grid x (len nx) x y (len ny), square plate a x a."""
    m = np.arange(1, 2 * nterms, 2)
    C = 16.0 * q / (math.pi ** 6 * D)
    Sx = np.sin(np.outer(m, np.asarray(x)) * math.pi / a)  # (nterms, nx)
    Sy = np.sin(np.outer(m, np.asarray(y)) * math.pi / a)  # (nterms, ny)
    w = np.zeros((len(x), len(y)))
    for i, mi in enumerate(m):
        c = C / (mi * m * ((mi / a) ** 2 + (m / a) ** 2) ** 2)  # over n
        w += Sx[i][:, None] * (c @ Sy)[None, :]
    return w


def solve_two_poisson(q: float, D: float, a: float, N: int):
    """Return (h, phi, w) on interior nodes; w in m, phi in 1/m."""
    h = a / N
    n = N - 1
    T = diags([np.full(n - 1, -1.0), np.full(n, 2.0), np.full(n - 1, -1.0)],
              [-1, 0, 1], shape=(n, n), format="csc")
    I = eye(n, format="csc")
    A = (kron(I, T, format="csc") + kron(T, I, format="csc")).tocsc()
    lu = splu(A)
    f = (q / D) * h ** 2 * np.ones(n * n)
    phi = lu.solve(f)
    w = lu.solve(phi * h ** 2)
    return h, phi.reshape(n, n), w.reshape(n, n)


def main() -> None:
    t0 = time.time()
    a = CASE["geometry"]["a"]
    t = CASE["geometry"]["t"]
    E = CASE["material"]["E"]
    nu = CASE["material"]["nu"]
    q = CASE["load"]["q"]
    D = flexural_rigidity(E, t, nu)

    # ---- reference (analytical) ----
    w_ref_c, alpha, S = navier_center(q, a, D, CASE["nterms_center"])
    alpha_timoshenko = 0.00406  # classical tabulated value, cross-check only
    ref_selfcheck = abs(alpha - alpha_timoshenko) / alpha_timoshenko

    # ---- convergence ladder ----
    ladder = []
    finest = None
    for N in CASE["grids"]:
        ts = time.time()
        h, phi, w = solve_two_poisson(q, D, a, N)
        ci = (N - 1) // 2
        w_c = float(w[ci, ci])
        rel = abs(w_c - w_ref_c) / w_ref_c
        ladder.append({"N": N, "h": h, "w_center_m": w_c,
                       "rel_err_center": rel, "solve_s": time.time() - ts})
        if N == max(CASE["grids"]):
            finest = (h, w)

    rates = []
    for k in range(1, len(ladder)):
        e0, e1 = ladder[k - 1]["rel_err_center"], ladder[k]["rel_err_center"]
        if e0 > 0 and e1 > 0:
            rates.append(math.log(e0 / e1) / math.log(2.0))

    # ---- field-level comparison on finest grid ----
    h, w_f = finest
    n = len(w_f)
    xi = (np.arange(1, n + 1)) * h
    yi = xi
    w_ref_f = navier_field(q, a, D, xi, yi, CASE["nterms_field"])
    l2_err = float(np.linalg.norm(w_f - w_ref_f) / np.linalg.norm(w_ref_f))

    # centerline (y = a/2)
    cj = (n - 1) // 2
    w_cl_num = w_f[:, cj]
    w_cl_ref = navier_field(q, a, D, xi, [a / 2.0], CASE["nterms_field"])[:, 0]
    cl_max_rel = float(np.max(np.abs(w_cl_num - w_cl_ref) / np.maximum(w_cl_ref, 1e-30)))

    finest_rel = ladder[-1]["rel_err_center"]
    verdict = "PASS" if finest_rel < CASE["pass_threshold_rel_err"] else "FAIL"

    results = {
        "case_id": CASE["case_id"],
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "host": platform.node(),
            "git_head": subprocess.run(
                ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                cwd=OUT.parents[2]).stdout.strip(),
        },
        "inputs": {"a_m": a, "t_m": t, "E_Pa": E, "nu": nu, "q_Pa": q,
                   "D_Nm": D},
        "reference": {
            "method": "Navier double Fourier series (odd m,n), "
                      f"{CASE['nterms_center']}x{CASE['nterms_center']} terms",
            "alpha_center": alpha,
            "alpha_timoshenko_tabulated": alpha_timoshenko,
            "alpha_selfcheck_rel": ref_selfcheck,
            "w_center_m": w_ref_c,
        },
        "convergence": ladder,
        "observed_convergence_rates": rates,
        "finest_grid": {
            "N": CASE["grids"][-1],
            "w_center_m": ladder[-1]["w_center_m"],
            "rel_err_center": finest_rel,
            "field_l2_rel_err": l2_err,
            "centerline_max_rel_err": cl_max_rel,
        },
        "decision": {
            "rule": CASE["decision_rule"],
            "threshold": CASE["pass_threshold_rel_err"],
            "value": finest_rel,
            "verdict": verdict,
        },
        "wall_s": time.time() - t0,
    }

    (OUT / "case.json").write_text(json.dumps(CASE, indent=2))
    (OUT / "results.json").write_text(json.dumps(results, indent=2))
    (OUT / "verdict.json").write_text(json.dumps(results["decision"], indent=2))

    # ---- figures ----
    # 1) deflection field, finest grid
    W = np.zeros((n + 2, n + 2))
    W[1:-1, 1:-1] = w_f
    Xg, Yg = np.meshgrid(np.linspace(0, a, n + 2), np.linspace(0, a, n + 2))
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    cs = ax.contourf(Xg, Yg, W * 1e6, levels=24, cmap="viridis")
    fig.colorbar(cs, ax=ax, label="deflection w [um]")
    ax.plot(a / 2, a / 2, "r+", ms=12, mew=2,
            label=f"center: num {ladder[-1]['w_center_m']*1e6:.4f} um / "
                  f"ref {w_ref_c*1e6:.4f} um")
    ax.set_title("Simply supported square plate, uniform load — FDM deflection field (N=320)")
    ax.set_xlabel("x [m]"); ax.set_ylabel("y [m]")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig_field.png", dpi=140); plt.close(fig)

    # 2) convergence
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    Ns = [r["N"] for r in ladder]
    Es = [r["rel_err_center"] for r in ladder]
    ax.loglog(Ns, Es, "o-", label="center deflection rel. error")
    ax.axhline(0.03, color="r", ls="--", label="PASS threshold 3%")
    ax.axhline(0.15, color="orange", ls=":", label="15% (unacceptable band)")
    for k, r in enumerate(rates):
        ax.annotate(f"rate {r:.2f}", xy=(Ns[k + 1], Es[k + 1]),
                    xytext=(6, 4), textcoords="offset points", fontsize=8)
    ax.set_xlabel("grid intervals N per side"); ax.set_ylabel("relative error [-]")
    ax.set_title("Convergence study (two-Poisson FDM vs Navier series)")
    ax.legend(fontsize=8); ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_convergence.png", dpi=140); plt.close(fig)

    # 3) centerline profile
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    ax.plot(xi, w_cl_ref * 1e6, "k-", lw=2, label="Navier series (analytical)")
    ax.plot(xi, w_cl_num * 1e6, "r.", ms=4, label="FDM N=320")
    ax.set_xlabel("x [m]"); ax.set_ylabel("w(x, a/2) [um]")
    ax.set_title("Centerline deflection profile, FDM vs analytical")
    ax.legend(fontsize=9); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_centerline.png", dpi=140); plt.close(fig)

    print(json.dumps(results["decision"], indent=2))
    print(f"wall {results['wall_s']:.1f}s, alpha={alpha:.6f} "
          f"(tabulated {alpha_timoshenko}, selfcheck {ref_selfcheck:.2e})")


if __name__ == "__main__":
    main()
