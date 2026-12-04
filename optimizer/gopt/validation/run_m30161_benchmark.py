#!/usr/bin/env python3
"""G-OPT NSGA-II generic interface — verification runner (m30161).

Runs NSGA-II (via the generic ``optimizer.gopt`` interface) on the ZDT
reference problems, writes the results to ``artifacts/m30161/results.json``
(programmatic injection, zero hand-copying) and renders the report figures.

Usage::

    python -m optimizer.gopt.validation.run_m30161_benchmark
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

# repo root on sys.path
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from optimizer.gopt import NSGA2Optimizer, ZDT1, ZDT2, ZDT3

OUT_DIR = ROOT / "artifacts" / "m30161"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PROBLEMS = {
    "ZDT1": ZDT1(n_var=10),
    "ZDT2": ZDT2(n_var=10),
    "ZDT3": ZDT3(n_var=10),
}

# Same settings the platform's multiobjective suite pins (GD <= 0.01).
POP_SIZE = 80
N_GEN = 150
SEED = 42


def run_all() -> dict:
    """Run NSGA-II on each ZDT problem and return a JSON-ready record."""
    records = {}
    for name, problem in PROBLEMS.items():
        t0 = time.perf_counter()
        opt = NSGA2Optimizer(pop_size=POP_SIZE, n_gen=N_GEN, seed=SEED)
        result = opt.optimize(
            problem,
            reference_point=np.array([1.1, 1.1]),
            true_pareto=problem.true_pareto_front(200),
        )
        wall = time.perf_counter() - t0

        gd = result.history["gd"][-1]
        igd = result.history["igd"][-1]
        hv = result.history["hypervolume"][-1]
        records[name] = {
            "problem": name,
            "n_var": problem.n_var,
            "n_obj": problem.n_obj,
            "pop_size": POP_SIZE,
            "n_gen": N_GEN,
            "seed": SEED,
            "wall_time_s": wall,
            "n_evaluations": result.n_evaluations,
            "pareto_front_size": int(result.pareto_front.shape[0]),
            "final_gd": float(gd),
            "final_igd": float(igd),
            "final_hypervolume": float(hv),
            "input_hash": result.input_hash,
            "pareto_front": result.pareto_front.tolist(),
            "true_pareto_front": problem.true_pareto_front(200).tolist(),
            "history": {
                "gd": [float(v) for v in result.history["gd"]],
                "igd": [float(v) for v in result.history["igd"]],
                "hypervolume": [float(v) for v in result.history["hypervolume"]],
                "generation": [int(v) for v in result.history["generation"]],
            },
        }
        print(f"{name}: GD={gd:.6f} IGD={igd:.6f} HV={hv:.4f} "
              f"|PF|={records[name]['pareto_front_size']} wall={wall:.1f}s")
    return records


def render_figures(records: dict) -> list:
    """Render the report figures (Pareto fronts + convergence)."""
    figures = []

    # Figure 1: Pareto fronts vs analytic (3 panels)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("G-OPT NSGA-II: Pareto Fronts vs Analytic (ZDT family)",
                 fontsize=13, fontweight="bold")
    for i, name in enumerate(["ZDT1", "ZDT2", "ZDT3"]):
        r = records[name]
        ax = axes[i]
        true_pf = np.array(r["true_pareto_front"])
        approx_pf = np.array(r["pareto_front"])
        ax.scatter(true_pf[:, 0], true_pf[:, 1], c="gray", s=6, alpha=0.6,
                   label="Analytic PF")
        ax.scatter(approx_pf[:, 0], approx_pf[:, 1], c="crimson", s=18,
                   marker="x", label="NSGA-II PF")
        ax.set_xlabel("$f_1$")
        ax.set_ylabel("$f_2$")
        ax.set_title(f"{name}  (GD={r['final_gd']:.2e})")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    p1 = OUT_DIR / "fig1_pareto_fronts.png"
    plt.savefig(p1, dpi=150, bbox_inches="tight")
    plt.close()
    figures.append({"name": "fig1_pareto_fronts.png",
                    "caption": "NSGA-II Pareto fronts vs analytic fronts (ZDT1-3)",
                    "path": str(p1)})

    # Figure 2: convergence (GD / IGD / HV vs generation)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("G-OPT NSGA-II: Convergence on ZDT Problems",
                 fontsize=13, fontweight="bold")
    for i, name in enumerate(["ZDT1", "ZDT2", "ZDT3"]):
        r = records[name]
        ax = axes[i]
        gens = r["history"]["generation"]
        ax.semilogy(gens, r["history"]["gd"], "b-", lw=1.5, label="GD")
        ax.semilogy(gens, r["history"]["igd"], "g-", lw=1.5, label="IGD")
        ax.axhline(y=0.01, color="r", ls="--", alpha=0.6, label="GD threshold")
        ax.set_xlabel("Generation")
        ax.set_ylabel("Metric")
        ax.set_title(f"{name}  (IGD={r['final_igd']:.2e})")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    p2 = OUT_DIR / "fig2_convergence.png"
    plt.savefig(p2, dpi=150, bbox_inches="tight")
    plt.close()
    figures.append({"name": "fig2_convergence.png",
                    "caption": "GD / IGD convergence vs generation (ZDT1-3)",
                    "path": str(p2)})

    return figures


def main() -> None:
    records = run_all()
    (OUT_DIR / "results.json").write_text(
        json.dumps(records, indent=2), encoding="utf-8"
    )
    figures = render_figures(records)
    print(f"\nResults -> {OUT_DIR / 'results.json'}")
    for f in figures:
        print(f"Figure  -> {f['path']}")


if __name__ == "__main__":
    main()
