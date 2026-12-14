#!/usr/bin/env python3
"""Generate the C19/C20 SDAA timing comparison figures (m32110).

Reads the machine-produced results.json (FP64 + FP32) and emits PNG figures:
  fig1_timings.png   FP64 vs FP32 median time per method (log scale)
  fig2_ad_ratio.png  AD/A1-opt ratio vs scale (reversal analysis)
"""
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.abspath(__file__))

CASES = {
    "c19": {"dir": "c19_1544", "fp64": "c19_fp64e", "fp32": "c19_fp32b",
            "title": "C19 TensorFEM#1544 thermoelastic LINE2"},
    "c20": {"dir": "c20_630", "fp64": "c20_fp64e", "fp32": "c20_fp32",
            "title": "C20 TensorPhysics#630 added-mass FSI"},
}
METHODS = ["A0", "A1_orig", "A1_opt", "A2", "A3", "A4", "A5"]
SCALES = [32, 256, 1024, 4096, 16384, 65536, 262144]


def load(case, tag):
    with open(os.path.join(ROOT, case["dir"], tag, "results.json")) as f:
        return json.load(f)


def med(d, scale, m):
    for e in d.get("local", []):
        if e.get("scale") == scale and e.get("method") == m and e.get("status") == "PASS":
            return e.get("median")
    return None


def main():
    for cid, case in CASES.items():
        d64 = load(case, case["fp64"])
        d32 = load(case, case["fp32"])

        # ---- fig1: FP64 vs FP32 timing (log scale) ----
        fig, ax = plt.subplots(figsize=(9, 6))
        for m in METHODS:
            xs = []
            y64 = []
            y32 = []
            for s in SCALES:
                t64 = med(d64, s, m)
                t32 = med(d32, s, m)
                if t64 is not None and t32 is not None:
                    xs.append(s)
                    y64.append(t64 * 1e3)   # ms
                    y32.append(t32 * 1e3)
            if xs:
                ax.plot(xs, y64, "o-", label=f"{m} FP64", alpha=0.8)
                ax.plot(xs, y32, "s--", label=f"{m} FP32", alpha=0.8)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("scale n (log)")
        ax.set_ylabel("median time (ms, log)")
        ax.set_title(f"{case['title']} — FP64 vs FP32 (real SDAA)")
        ax.legend(fontsize=7, ncol=2)
        ax.grid(True, which="both", alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(ROOT, case["dir"], "fig1_timings.png"), dpi=150)
        plt.close(fig)

        # ---- fig2: AD/A1-opt ratio vs scale ----
        fig, ax = plt.subplots(figsize=(9, 6))
        for m in ("A4", "A5"):
            xs = []
            r64 = []
            r32 = []
            for s in SCALES:
                t_ad64 = med(d64, s, m)
                t_a1o64 = med(d64, s, "A1_opt")
                t_ad32 = med(d32, s, m)
                t_a1o32 = med(d32, s, "A1_opt")
                if t_ad64 and t_a1o64:
                    xs.append(s)
                    r64.append(t_ad64 / t_a1o64)
                if t_ad32 and t_a1o32:
                    if len(xs) == len(r64):
                        r32.append(t_ad32 / t_a1o32)
            if xs:
                ax.plot(xs, r64, "o-", label=f"{m}/A1-opt FP64", alpha=0.8)
                if len(r32) == len(xs):
                    ax.plot(xs, r32, "s--", label=f"{m}/A1-opt FP32", alpha=0.8)
        ax.axhline(1.0, color="k", ls=":", lw=1, label="reversal line (ratio=1)")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("scale n (log)")
        ax.set_ylabel("T_AD / T_A1-opt (log)")
        ax.set_title(f"{case['title']} — AD vs analytic reversal analysis")
        ax.legend(fontsize=8)
        ax.grid(True, which="both", alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(ROOT, case["dir"], "fig2_ad_ratio.png"), dpi=150)
        plt.close(fig)

        print(f"[{cid}] wrote fig1_timings.png / fig2_ad_ratio.png")


if __name__ == "__main__":
    main()
