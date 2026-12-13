#!/usr/bin/env python3
"""Generate all figures for ADNUM-SDAA-OPT-01 phase1 (C12/C14) from the
fetched results.json files. Zero hand-copy: every number is read from JSON.

Outputs (into --out):
  fig1_c12_timings.png   log-log timing curves, CPU vs SDAA, all methods
  fig2_c14_timings.png   same for C14
  fig3_reversal_ratios.png  AD/A1opt ratio vs scale (reversal analysis)
  fig4_opt_before_after.png  A1o vs A1opt and A4 vs A5 (optimization delta)
  fig5_opcount_launch.png    compute-op counts + launch-overhead estimate
  fig6_c14_branch.png        contact-branch mix study (SDAA)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

METHODS = ["A0", "A1o", "A1opt", "A2", "A3", "A4", "A5"]
COLORS = {"A0": "#888888", "A1o": "#1f77b4", "A1opt": "#17becf",
          "A2": "#9467bd", "A3": "#d62728", "A4": "#ff7f0e", "A5": "#2ca02c"}
LABELS = {"A0": "A0 forward", "A1o": "A1-orig analytic",
          "A1opt": "A1-opt analytic", "A2": "A2 central FD",
          "A3": "A3 naive per-point AD", "A4": "A4 vmap(jacrev)",
          "A5": "A5 optimized AD"}


def load(p):
    return json.loads(Path(p).read_text())


def med_by_scale(res, device, method):
    xs, ys = [], []
    for rec in res["kernel"]:
        if rec.get("method") != method:
            continue
        if "median" not in rec:
            continue
        xs.append(rec.get("cells", rec.get("pairs")))
        ys.append(rec["median"] * 1000.0)
    return xs, ys


def plot_timings(res, title, out_png, xname):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, dev in zip(axes, ("cpu", "sdaa")):
        for m in METHODS:
            xs, ys = med_by_scale(res, dev, m)
            if not xs:
                continue
            order = sorted(range(len(xs)), key=lambda i: xs[i])
            ax.loglog([xs[i] for i in order], [ys[i] for i in order],
                      "o-", color=COLORS[m], label=LABELS[m], ms=4, lw=1.2)
        ax.set_title(f"{title} — {dev.upper()}")
        ax.set_xlabel(xname)
        ax.grid(True, which="both", alpha=0.3)
    axes[0].set_ylabel("median time (ms)")
    axes[1].legend(fontsize=8, loc="upper left")
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(out_png, dpi=50)
    plt.close(fig)
    print("wrote", out_png)


def plot_ratios(res12, res14, out_png):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for ax, res, title, xname in (
            (axes[0], res12, "C12 collision Jacobian (9x9)", "cells"),
            (axes[1], res14, "C14 Hertz pair Jacobian (3x3)", "pairs")):
        for dev, ls in (("cpu", "-"), ("sdaa", "--")):
            for m in ("A1opt", "A2", "A3", "A4", "A5"):
                xs, ys = med_by_scale(res, dev, m)
                xref, yref = med_by_scale(res, dev, "A1o")
                ref = dict(zip(xref, yref))
                xr, yr = [], []
                for x, y in zip(xs, ys):
                    if x in ref and ref[x] > 0:
                        xr.append(x)
                        yr.append(y / ref[x])
                if xr:
                    order = sorted(range(len(xr)), key=lambda i: xr[i])
                    ax.loglog([xr[i] for i in order], [yr[i] for i in order],
                              ls, color=COLORS[m],
                              label=f"{LABELS[m]} ({dev})", ms=4, lw=1.2)
        ax.axhline(1.0, color="k", lw=0.8, alpha=0.5)
        ax.set_title(title)
        ax.set_xlabel(xname)
        ax.grid(True, which="both", alpha=0.3)
    axes[0].set_ylabel("median time / A1-orig median time")
    axes[1].legend(fontsize=7, loc="upper left")
    fig.suptitle("Reversal analysis: ratio vs A1-orig (solid=CPU, dashed=SDAA; "
                 "crossing 1.0 = AD faster than analytic)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_png, dpi=50)
    plt.close(fig)
    print("wrote", out_png)


def plot_before_after(res12, res14, out_png):
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.6))
    for row, (res, title, xname) in enumerate(
            ((res12, "C12", "cells"), (res14, "C14", "pairs"))):
        for col, (m_before, m_after, lab) in enumerate(
                (("A1o", "A1opt", "analytic: A1-orig vs A1-opt"),
                 ("A4", "A5", "AD: A4 vs A5 (optimized)"))):
            ax = axes[row][col]
            for dev, ls in (("cpu", "-"), ("sdaa", "--")):
                for m, mk in ((m_before, "o"), (m_after, "s")):
                    xs, ys = med_by_scale(res, dev, m)
                    if xs:
                        order = sorted(range(len(xs)), key=lambda i: xs[i])
                        ax.loglog([xs[i] for i in order], [ys[i] for i in order],
                                  ls + mk, color=COLORS[m],
                                  label=f"{LABELS[m]} ({dev})", ms=4, lw=1.2)
            ax.set_title(f"{title} {lab}")
            ax.set_xlabel(xname)
            ax.grid(True, which="both", alpha=0.3)
    axes[0][0].set_ylabel("median time (ms)")
    axes[1][1].legend(fontsize=7, loc="upper left")
    fig.suptitle("Optimization before/after (paired, same inputs)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_png, dpi=50)
    plt.close(fig)
    print("wrote", out_png)


def plot_opcount(op12, op14, micro12, micro14, out_png):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, op, title in ((axes[0], op12, "C12 (n=4096)"),
                          (axes[1], op14, "C14 (n=4096)")):
        ms = [m for m in ("A0", "A1o", "A1opt", "A2", "A4", "A5") if m in op]
        vals = [op[m]["compute_aten_ops"] for m in ms]
        a3 = op.get("A3_total_at_n", {}).get("compute_aten_ops")
        if a3:
            ms.append("A3@n")
            vals.append(a3)
        ax.bar(range(len(ms)), vals, color=[COLORS.get(m, "#d62728") for m in ms])
        ax.set_xticks(range(len(ms)))
        ax.set_xticklabels(ms, rotation=30)
        ax.set_yscale("log")
        ax.set_title(f"compute kernel launches per call — {title}")
        ax.set_ylabel("aten compute ops (log)")
        ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("Kernel-launch count (CPU profiler, device-independent)",
                 fontsize=11)
    fig.tight_layout()
    fig.savefig(out_png, dpi=50)
    plt.close(fig)
    print("wrote", out_png)


def plot_branch(branch, out_png):
    scales = sorted(branch["per_scale"].keys(), key=int)
    regimes = ("mixed", "all_contact", "all_separated")
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, regime in zip(axes, regimes):
        for m, mk in (("A1o", "o"), ("A4", "s"), ("A5", "^")):
            xs, ys = [], []
            for s in scales:
                r = branch["per_scale"][s].get(regime, {}).get(m)
                if r and "median" in r:
                    xs.append(int(s))
                    ys.append(r["median"] * 1000)
            if xs:
                ax.loglog(xs, ys, mk + "-", color=COLORS[m],
                          label=LABELS[m], ms=5, lw=1.2)
        ax.set_title(regime)
        ax.set_xlabel("pairs")
        ax.grid(True, which="both", alpha=0.3)
    axes[0].set_ylabel("median time (ms)")
    axes[1].legend(fontsize=8)
    fig.suptitle("C14 contact-branch mix study (SDAA): "
                 "mixed / all-contact / all-separated", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_png, dpi=50)
    plt.close(fig)
    print("wrote", out_png)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--c12", required=True)
    ap.add_argument("--c14", required=True)
    ap.add_argument("--op12", required=True)
    ap.add_argument("--op14", required=True)
    ap.add_argument("--micro12", required=True)
    ap.add_argument("--micro14", required=True)
    ap.add_argument("--branch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res12 = load(a.c12)
    res14 = load(a.c14)
    plot_timings(res12, "C12 D2Q9 collision Jacobian — six-method sweep",
                 out / "fig1_c12_timings.png", "cells")
    plot_timings(res14, "C14 Hertz pair Jacobian — six-method sweep",
                 out / "fig2_c14_timings.png", "pairs")
    plot_ratios(res12, res14, out / "fig3_reversal_ratios.png")
    plot_before_after(res12, res14, out / "fig4_opt_before_after.png")
    plot_opcount(load(a.op12), load(a.op14), load(a.micro12), load(a.micro14),
                 out / "fig5_opcount_launch.png")
    plot_branch(load(a.branch), out / "fig6_c14_branch.png")


if __name__ == "__main__":
    main()
