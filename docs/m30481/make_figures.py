#!/usr/bin/env python3
"""m30481 · 从 results JSON 生成报告图（零手抄：数字全部来自 JSON）.

产物（写入本脚本所在目录）：
  fig1_case_errors.png        8 例 robust 相对误差 vs 预声明阈值 1e-6
  fig2_step_convergence.png   两仓接入例的 FD 步长收敛表（V 形：O(h^2) 截断区
                              -> 舍入底），含局部收敛阶标注
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
THRESHOLD = 1e-6


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def fig1():
    syn = load("synthetic_results.json")
    integ = load("integration_results.json")
    rows = []
    for r in syn:
        rows.append((r["name"].replace("synthetic_", "syn:"),
                     r["gradcheck"]["rel_err"], "synthetic"))
    for r in integ:
        rows.append((r["name"], r["gradcheck"]["rel_err"],
                     r["meta"].get("repo", "integration")))
    rows.sort(key=lambda t: t[1])
    names = [t[0] for t in rows]
    vals = [t[1] for t in rows]
    kinds = [t[2] for t in rows]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    colors = ["#2a7de1" if k == "synthetic" else "#e07b2a" for k in kinds]
    y = np.arange(len(rows))
    ax.barh(y, vals, color=colors, alpha=0.85)
    ax.set_xscale("log")
    ax.set_yticks(y, names, fontsize=8)
    ax.axvline(THRESHOLD, color="crimson", ls="--", lw=1.5,
               label=f"predeclared threshold 1e-6")
    for yi, v in zip(y, vals):
        ax.text(v * 1.3, yi, f"{v:.1e}", va="center", fontsize=7)
    ax.set_xlim(1e-17, 3e-6)
    ax.set_xlabel("robust relative error  max|ad-fd| / max(1,|ad|,|fd|)  (fp64)")
    ax.set_title("m30481 S1 gradcheck: 6 synthetic + 2 repo integrations "
                 "(TensorFEM / TensorLBM), all < 1e-6")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / "fig1_case_errors.png", dpi=130)
    plt.close(fig)
    print("wrote fig1_case_errors.png")


def fig2():
    integ = load("integration_results.json")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=False)
    for ax, r in zip(axes, integ):
        st = r["step_table"]
        hs = [row["h"] for row in st]
        rels = [row["rel_err"] for row in st]
        abses = [row["abs_err"] for row in st]
        ax.loglog(hs, rels, "o-", color="#2a7de1", label="rel err")
        ax.loglog(hs, abses, "s--", color="#888888", label="abs err")
        for row in st:
            if row.get("order") is not None:
                ax.annotate(f"p={row['order']:.2f}",
                            (row["h"], row["rel_err"]),
                            textcoords="offset points", xytext=(6, 6),
                            fontsize=7, color="#2a7de1")
        hmin = min(hs, key=lambda h: next(
            row["rel_err"] for row in st if row["h"] == h))
        ax.axvline(hmin, color="crimson", ls=":", lw=1)
        ax.set_xlabel("FD step h")
        ax.set_title(f"{r['name']}\nrepo={r['meta'].get('repo')}",
                     fontsize=9)
        ax.grid(True, which="both", alpha=0.3)
    axes[0].set_ylabel("error vs autograd gradient")
    axes[0].legend(fontsize=8)
    fig.suptitle("m30481 S1: FD step-convergence (V-shape: O(h^2) truncation "
                 "-> rounding floor; p = local order)", fontsize=10)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(HERE / "fig2_step_convergence.png", dpi=130)
    plt.close(fig)
    print("wrote fig2_step_convergence.png")


if __name__ == "__main__":
    fig1()
    fig2()
