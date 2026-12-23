"""Generate the P219-N06 report figures (zero domain semantics).

Two figures, both derived from the on-disk modules (no hand-copied numbers):

1. ``fig_convergence.png`` -- the conservative map of a *linear* field onto
   successively refined target grids: the relative L2 error against the exact
   field falls with the source cell size at first order (criterion C2).  The
   slope on the log-log plot is the measured convergence order.

2. ``fig_backtest_auc.png`` -- the G7 negative control: the diagnoser's
   "is-this-a-gap" AUC against the true labels (high) versus the mean AUC over
   many shuffled labels (at the chance level, ~0.5).  The gap between the two
   bars is the evidence the diagnoser reads the report rather than guessing.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.cross_library_mapping.primitive import (  # noqa: E402
    MappingMode, _uniform_mesh, separable_box_map,
)
from tools.consistency_gate_heal import run_backtest  # noqa: E402

OUT = REPO_ROOT / "docs" / "m34766" / "figures"
OUT.mkdir(parents=True, exist_ok=True)


def _linear_field(lo, hi):
    """phi(x, y) = x + 2y evaluated at each cell centroid."""
    cx = 0.5 * (np.asarray(lo)[:, 0] + np.asarray(hi)[:, 0])
    cy = 0.5 * (np.asarray(lo)[:, 1] + np.asarray(hi)[:, 1])
    return cx + 2.0 * cy


def fig_convergence() -> dict:
    """L2 error of the conservative map of a linear field vs source cell size."""
    src_ns = [4, 8, 16, 32]
    hs, errs, orders = [], [], []
    for n in src_ns:
        src = _uniform_mesh(n, name="src")
        dst = _uniform_mesh(2 * n, name="dst")
        phi_src = _linear_field(src.lo, src.hi)
        mapped = separable_box_map(src, dst, phi_src, mode=MappingMode.VWA)
        # exact field at target centroids
        true_dst = _linear_field(dst.lo, dst.hi)
        # relative L2 (volume-weighted; unit-square cells -> equal weights)
        num = np.sqrt(np.sum((mapped - true_dst) ** 2))
        den = np.sqrt(np.sum(true_dst ** 2))
        hs.append(1.0 / n)
        errs.append(num / den)
    for i in range(1, len(errs)):
        orders.append(np.log2(errs[i - 1] / errs[i]))  # h halves each step
    fig, ax = plt.subplots(figsize=(6.4, 4.4), dpi=130)
    ax.loglog(hs, errs, "o-", color="#1f4e79", lw=2, label="measured L2 error")
    ref = errs[0] * np.array(hs) / hs[0]
    ax.loglog(hs, ref, "--", color="#999999", lw=1.5, label="O(h) reference")
    ax.set_xlabel("source cell size  h = 1/N")
    ax.set_ylabel("relative L2 error  ||mapped - exact|| / ||exact||")
    ax.set_title("Conservative map of a linear field: first-order convergence")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig_convergence.png")
    plt.close(fig)
    return {"h": hs, "l2_error": errs, "measured_orders": orders,
            "mean_order": float(np.mean(orders))}


def fig_backtest_auc() -> dict:
    """True-label AUC vs mean shuffled-label AUC (the G7 negative control)."""
    res = run_backtest(n_per_class=12, seed=0)
    fig, ax = plt.subplots(figsize=(6.4, 4.4), dpi=130)
    labels = ["true labels", "shuffled labels\n(mean of 200)"]
    vals = [res["auc_true_labels"], res["auc_shuffled_labels"]]
    colors = ["#2e7d32", "#c62828"]
    bars = ax.bar(labels, vals, color=colors, width=0.5, edgecolor="black")
    ax.axhline(0.5, color="#666666", ls=":", lw=1.5, label="chance (0.5)")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.3f}",
                ha="center", va="bottom", fontsize=11)
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("AUC (is-this-a-gap task)")
    ax.set_title("G7 negative control: diagnoser beats the shuffled-label baseline")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "fig_backtest_auc.png")
    plt.close(fig)
    return {"auc_true": res["auc_true_labels"],
            "auc_shuffled_mean": res["auc_shuffled_labels"],
            "auc_shuffled_std": res["auc_shuffled_std"],
            "accuracy": res["accuracy"], "n_reports": res["n_reports"]}


if __name__ == "__main__":
    import json
    conv = fig_convergence()
    bt = fig_backtest_auc()
    out = {"convergence": conv, "backtest": bt}
    (OUT / "figure_data.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
