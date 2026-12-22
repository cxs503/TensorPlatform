"""Generate the report figures for the rerun determinism gate (m34501).

Reads ``runs/m34501/gate_results.json`` (the single source of truth) and
re-runs the *deterministic* synthetic suite to recover per-run scalar values,
then writes two PNGs into ``docs/m34501/figures/``:

* ``fig1_run_trajectories.png`` -- per-test K=5 run values (flat = stable,
  varying = flaky);
* ``fig2_consistency_gate.png`` -- per-test consistency vs the 95% gate
  threshold, colour-coded by the gate's decision.

Zero hand-copy: every number on the figures comes from the run artefact or a
reproducible re-run of the synthetic suite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tools.rerun_determinism_gate.synth import make_synthetic_test  # noqa: E402


def _first_numeric(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, dict):
        for k in sorted(x):
            v = _first_numeric(x[k])
            if v is not None:
                return v
        return None
    if isinstance(x, (list, tuple)):
        for v in x:
            r = _first_numeric(v)
            if r is not None:
                return r
    return None


def main(results_path: str, out_dir: str) -> None:
    res = json.loads(Path(results_path).read_text(encoding="utf-8"))
    cfg = json.loads(
        (REPO / "tools/rerun_determinism_gate/configs/synthetic.json").read_text()
    )
    meta = res["meta"]
    k, thr = int(meta["k"]), float(meta["threshold"])
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    verdicts = {v["test_id"]: v for v in res["verdicts"]}
    specs = {s["test_id"]: s for s in cfg["tests"]}

    # ---- recover per-run scalar values (reproducible re-run) --------------
    trajectories = {}
    for tid, spec in specs.items():
        runner = make_synthetic_test(spec)
        vals = []
        for _ in range(k):
            try:
                p = runner()
                vals.append(_first_numeric(p))
            except Exception:
                vals.append(float("nan"))
        trajectories[tid] = vals

    ids = list(specs.keys())
    det = [tid for tid in ids if verdicts[tid]["deterministic"]]
    flk = [tid for tid in ids if not verdicts[tid]["deterministic"]]

    # ---- Figure 1: run trajectories ---------------------------------------
    fig, ax = plt.subplots(figsize=(9, 5.5))
    xs = range(k)
    for tid in ids:
        color = "#2e7d32" if tid in det else "#c62828"
        ax.plot(xs, trajectories[tid], marker="o", lw=1.8, ms=6,
                color=color, label=tid)
    ax.axhline(0, color="0.8", lw=0.5)
    ax.set_xlabel(f"independent rerun index (K={k})")
    ax.set_ylabel("first numeric leaf of the run payload")
    ax.set_title("Rerun trajectories: flat = deterministic (green), "
                 "varying = flaky (red)")
    ax.set_xticks(list(xs))
    ax.legend(fontsize=7, ncol=2, loc="best")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "fig1_run_trajectories.png", dpi=130)
    plt.close(fig)

    # ---- Figure 2: consistency vs gate threshold --------------------------
    fig, ax = plt.subplots(figsize=(9, 5.5))
    short = [tid.replace("synth_", "") for tid in ids]
    cons = [verdicts[tid]["consistency"] for tid in ids]
    colors = ["#2e7d32" if tid in det else "#c62828" for tid in ids]
    bars = ax.bar(range(len(ids)), cons, color=colors, edgecolor="0.2", width=0.7)
    ax.axhline(thr, color="#1565c0", ls="--", lw=1.6,
               label=f"gate threshold = {thr:.2f} (AC1: consistency > {thr:.0%})")
    for i, (c, tid) in enumerate(zip(cons, ids)):
        lvl = verdicts[tid]["decided_level"]
        ax.text(i, c + 0.02, f"{c:.0%}\n{lvl}", ha="center", va="bottom",
                fontsize=6.5)
    ax.set_ylim(0, 1.15)
    ax.set_xticks(range(len(ids)))
    ax.set_xticklabels(short, rotation=30, ha="right", fontsize=7)
    ax.set_ylabel("K=5 rerun consistency (mode fraction)")
    ax.set_title("Per-test consistency vs the 95% determinism gate\n"
                 "green = level maintained, red = quarantined + "
                 "WITHHELD(UNSTABLE_TEST)")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(out / "fig2_consistency_gate.png", dpi=130)
    plt.close(fig)

    print(f"wrote {out/'fig1_run_trajectories.png'}")
    print(f"wrote {out/'fig2_consistency_gate.png'}")


if __name__ == "__main__":
    main("runs/m34501/gate_results.json", "docs/m34501/figures")
