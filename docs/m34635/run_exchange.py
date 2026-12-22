#!/usr/bin/env python3
"""One-click repro for the cross-solver field exchange contract (m34635).

Runs the three contracted exchanges, measures (never asserts) the contract pass
rate and per-field conservation error, and writes:

- ``results.json``  -- every number in the report, programmatically (zero hand-copy)
- ``verdict.json``  -- PASS/FAIL against the two acceptance gates
- ``figures/*.png`` -- field maps + conservation-error chart

Run from the repo root:  ``python3 docs/m34635/run_exchange.py``
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(REPO, "src"), REPO):
    if p not in sys.path:
        sys.path.insert(0, p)

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from tensorplatform.field_exchange_contract import (  # noqa: E402
    ElementSolver,
    FieldExchange,
    LatticeSolver,
    VolumeSolver,
)

CONTRACT_GATE = 1.0  # required contract pass rate (100%)
CONSERVATION_GATE = 0.01  # required max conservation error (1%)

EXCHANGES = [
    ("lattice", "volume"),
    ("volume", "element"),
    ("element", "lattice"),
]


def _grid_from_mesh(mesh):
    """Rebuild a 2-D grid image from a box or quad-polygon mesh (for plotting)."""
    centers = np.asarray(mesh.centers, dtype=float)
    if mesh.family == "box":
        xs = np.unique(np.round([c[0] for c in mesh.centers], 12))
        ys = np.unique(np.round([c[1] for c in mesh.centers], 12))
        return xs, ys
    # polygon: use the quad corners to infer a structured grid
    xs = sorted({round(v[0], 12) for poly in mesh.polygons for v in poly})
    ys = sorted({round(v[1], 12) for poly in mesh.polygons for v in poly})
    return np.array(xs), np.array(ys)


def _field_grid(mesh, values):
    xs, ys = _grid_from_mesh(mesh)
    nx, ny = len(xs), len(ys)
    grid = np.full((ny, nx), np.nan)
    cx = {round(float(x), 12): i for i, x in enumerate(xs)}
    cy = {round(float(y), 12): i for i, y in enumerate(ys)}
    for c, v in zip(mesh.centers, values):
        grid[cy[round(float(c[1]), 12)], cx[round(float(c[0]), 12)]] = v
    return grid, xs, ys


def main() -> int:
    solvers = {
        "lattice": LatticeSolver(),
        "volume": VolumeSolver(),
        "element": ElementSolver(),
    }
    fx = FieldExchange(operator="overlap")

    exchange_records = []
    for src_name, dst_name in EXCHANGES:
        src, dst = solvers[src_name], solvers[dst_name]
        result = fx.exchange(src.export(), src.contract(), dst.contract())
        exchange_records.append(
            {
                "source": src_name,
                "destination": dst_name,
                "source_family": src.mesh.family,
                "destination_family": dst.mesh.family,
                "source_cells": src.mesh.n_cells,
                "destination_cells": dst.mesh.n_cells,
                "contract_pass": result.contract_pass,
                "source_contract_ok": result.source_validation.ok,
                "dest_contract_ok": result.dest_validation.ok,
                "conservation": {k: float(v) for k, v in result.conservation.items()},
                "max_conservation_error": float(result.max_conservation_error),
                "source_violations": [v.to_dict() if hasattr(v, "to_dict") else vars(v) for v in result.source_validation.violations],
                "dest_violations": [vars(v) for v in result.dest_validation.violations],
            }
        )

    n = len(exchange_records)
    passed = sum(1 for r in exchange_records if r["contract_pass"])
    contract_pass_rate = passed / n
    max_conservation = max(r["max_conservation_error"] for r in exchange_records)

    results = {
        "mission": "m34635",
        "node": "p9051w2-n02",
        "title": "Cross-solver field exchange contract verification",
        "gates": {
            "contract_pass_rate_required": CONTRACT_GATE,
            "conservation_error_required": CONSERVATION_GATE,
        },
        "exchanges": exchange_records,
        "metrics": {
            "n_exchanges": n,
            "n_contract_passed": passed,
            "contract_pass_rate": contract_pass_rate,
            "max_conservation_error": max_conservation,
        },
        "solvers": {
            name: {
                "family": s.mesh.family,
                "n_cells": s.mesh.n_cells,
                "domain_measure": float(sum(s.mesh.measure)),
            }
            for name, s in solvers.items()
        },
    }

    verdict = {
        "mission": "m34635",
        "checks": {
            "contract_pass_rate": {
                "value": contract_pass_rate,
                "required": CONTRACT_GATE,
                "op": ">=",
                "pass": contract_pass_rate >= CONTRACT_GATE,
            },
            "conservation_error": {
                "value": max_conservation,
                "required": CONSERVATION_GATE,
                "op": "<=",
                "pass": max_conservation <= CONSERVATION_GATE,
            },
        },
        "overall": "PASS"
        if (contract_pass_rate >= CONTRACT_GATE and max_conservation <= CONSERVATION_GATE)
        else "FAIL",
    }

    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    with open(os.path.join(HERE, "verdict.json"), "w") as f:
        json.dump(verdict, f, indent=2)

    _make_figures(solvers, results)

    print(json.dumps(verdict, indent=2))
    print(f"contract_pass_rate={contract_pass_rate:.4f}  max_conservation_error={max_conservation:.3e}")
    return 0 if verdict["overall"] == "PASS" else 1


def _make_figures(solvers, results) -> None:
    figdir = os.path.join(HERE, "figures")
    os.makedirs(figdir, exist_ok=True)

    # ---- Figure 1: field map across one exchange (lattice -> volume) --------
    src, dst = solvers["lattice"], solvers["volume"]
    fx = FieldExchange()
    res = fx.exchange(src.export(), src.contract(), dst.contract())
    q_src = np.asarray(src.export()["fields"]["q"])
    q_dst = np.asarray(res.dest_payload["fields"]["q"])
    g_src, xs_s, ys_s = _field_grid(src.mesh, q_src)
    g_dst, xs_d, ys_d = _field_grid(dst.mesh, q_dst)

    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    im0 = axes[0].pcolormesh(xs_s, ys_s, g_src, shading="auto", cmap="viridis")
    axes[0].set_title(f"source: lattice (box {src.mesh.n_cells} cells)")
    axes[0].set_xlabel("x"); axes[0].set_ylabel("y")
    fig.colorbar(im0, ax=axes[0], label="q")
    im1 = axes[1].pcolormesh(xs_d, ys_d, g_dst, shading="auto", cmap="viridis")
    axes[1].set_title(f"destination: volume (box {dst.mesh.n_cells} cells)")
    axes[1].set_xlabel("x"); axes[1].set_ylabel("y")
    fig.colorbar(im1, ax=axes[1], label="q (exchanged)")
    # difference of the two fields sampled on the destination grid
    from scipy.ndimage import map_coordinates  # type: ignore

    def _sample(grid, xs, ys, xq, yq):
        xi = (xq - xs[0]) / (xs[-1] - xs[0]) * (len(xs) - 1)
        yi = (yq - ys[0]) / (ys[-1] - ys[0]) * (len(ys) - 1)
        return map_coordinates(grid, np.stack([yi, xi]), order=1)

    gx, gy = np.meshgrid(xs_d, ys_d)
    q_src_on_dst = _sample(g_src, xs_s, ys_s, gx, gy)
    im2 = axes[2].pcolormesh(xs_d, ys_d, g_dst - q_src_on_dst, shading="auto", cmap="RdBu_r")
    axes[2].set_title("exchanged - source (on dst grid)")
    axes[2].set_xlabel("x"); axes[2].set_ylabel("y")
    fig.colorbar(im2, ax=axes[2], label="delta q")
    fig.suptitle("Field exchange lattice -> volume (conservative overlap map)", y=1.02)
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig1_field_map.png"), dpi=130, bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 2: conservation error per exchange/field vs the 1% gate ----
    labels = []
    errs = []
    for r in results["exchanges"]:
        for fld in ("q", "e"):
            labels.append(f"{r['source']}\u2192{r['destination']} : {fld}")
            errs.append(r["conservation"][fld])
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(range(len(errs)), errs, color="#2a788e")
    ax.axhline(CONSERVATION_GATE, color="crimson", ls="--", lw=1.5, label="1% gate")
    ax.set_yscale("log")
    ax.set_ylim(1e-18, 1e-1)
    ax.set_xticks(range(len(errs)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("relative conservation error (log)")
    ax.set_title("Per-field conservation error across the three exchanges")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig2_conservation.png"), dpi=130, bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 3: contract pass rate + per-end validation -----------------
    fig, ax = plt.subplots(figsize=(7, 4.5))
    names = [f"{r['source']}\u2192{r['destination']}" for r in results["exchanges"]]
    src_ok = [r["source_contract_ok"] for r in results["exchanges"]]
    dst_ok = [r["dest_contract_ok"] for r in results["exchanges"]]
    x = np.arange(len(names))
    ax.bar(x - 0.2, src_ok, width=0.4, label="source end", color="#2a788e")
    ax.bar(x + 0.2, dst_ok, width=0.4, label="destination end", color="#e08214")
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["FAIL", "PASS"])
    ax.set_title(f"Contract validation per exchange (pass rate = {results['metrics']['contract_pass_rate']:.0%})")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(figdir, "fig3_contract.png"), dpi=130, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
