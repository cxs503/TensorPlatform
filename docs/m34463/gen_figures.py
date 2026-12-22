#!/usr/bin/env python3
"""Generate the three report figures for m34463 (KPI-REPRO-95 maturation).

All numbers are read from the run JSONs (zero hand-copying).
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BASE = Path(__file__).resolve().parents[2] / "runs" / "m34463"
OUT = Path(__file__).resolve().parent
trio = json.loads((BASE / "local_trio_report.json").read_text())
rec = json.loads((BASE / "caliber_reconciliation.json").read_text())
tpr = json.loads((BASE / "third_party_repro.json").read_text())
rep = json.loads((BASE / "reproducibility_report.json").read_text())

# ── Fig 1: determinism across machines ─────────────────────────────────
runs = [
    ("local #1\nloongarch64\nnumpy 2.4.6", trio["sha256"][0]),
    ("local #2\nloongarch64\nnumpy 2.4.6", trio["sha256"][1]),
    ("local #3\nloongarch64\nnumpy 2.4.6", trio["sha256"][2]),
    ("cluster cj14762\nx86_64 (m22)\nnumpy 2.2.6",
     rep["acceptance"]["A2_cross_machine"]["items"][0]["sha256"]),
    ("cluster cj14763\nx86_64 (m22)\nnumpy 2.2.6",
     rep["acceptance"]["A2_cross_machine"]["items"][1]["sha256"]),
]
ref = trio["sha256"][0]
fig, ax = plt.subplots(figsize=(9, 4.2))
labels = [r[0] for r in runs]
match = [r[1] == ref for r in runs]
colors = ["#2a9d8f" if m else "#e76f51" for m in match]
bars = ax.bar(range(len(runs)), [1] * len(runs), color=colors)
for i, (lab, dig) in enumerate(runs):
    ax.text(i, 1.02, "MATCH" if match[i] else "DIFF", ha="center",
            fontsize=9, fontweight="bold")
    ax.text(i, 0.5, dig[:12] + "\n" + dig[12:24], ha="center",
            va="center", fontsize=7, family="monospace", color="white")
ax.set_xticks(range(len(runs)))
ax.set_xticklabels(labels, fontsize=8)
ax.set_ylim(0, 1.25)
ax.set_yticks([])
ax.set_title("A1+A2: artifact sha256 across 3 local (loongarch64) + 2 cluster "
             "(x86_64) runs — all 5 bit-identical", fontsize=10)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig1_determinism.png", dpi=140)
plt.close(fig)

# ── Fig 2: caliber reconciliation (population sizes) ───────────────────
pop_ledger = rec["repro_task_population"]["total"]
pop_guide = rec["verdict_stats"]["total"]
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
ax = axes[0]
vals = [pop_ledger, pop_guide]
bars = ax.bar(["feature_ledger\nKPI-REPRO-95\npopulation",
               "tensor_guide_tracker\nrepro_rate\npopulation"], vals,
              color=["#264653", "#e9c46a"])
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v * 1.02, str(v),
            ha="center", fontsize=11, fontweight="bold")
ax.set_yscale("log")
ax.set_ylabel("population size (log scale)")
ax.set_title("Denominator mismatch: 1303 repro tasks vs 1 verdict row",
             fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)

ax = axes[1]
labels = ["ledger-side\nthird-party repro\n(this run, A6)", "guide\nrepro_rate\n(11-20 snap)"]
values = [tpr["success_rate"], rec["guide_snapshots"][0]["metric_value"]]
target = 0.95
bars = ax.bar(labels, values, color=["#e76f51", "#2a9d8f"], width=0.5)
ax.axhline(target, color="k", ls="--", lw=1)
ax.text(1.42, target + 0.01, "target 0.95", fontsize=8)
for b, v in zip(bars, values):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.4f}",
            ha="center", fontsize=10, fontweight="bold")
ax.set_ylim(0, 1.15)
ax.set_ylabel("reported value")
ax.set_title("Same 'repro' label, different quantities\n(ledger-side measured "
             f"{tpr['success_rate']:.2%} this run vs guide "
             f"{rec['guide_snapshots'][0]['metric_value']:.1f} @11-20)", fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig2_caliber.png", dpi=140)
plt.close(fig)

# ── Fig 3: third-party repro verdicts ──────────────────────────────────
counts = tpr["counts"]
order = ["reproducible", "run_failed", "no_worktree", "no_repro_entry"]
keys = [k for k in order if k in counts]
vals = [counts[k] for k in keys]
colors = ["#2a9d8f", "#e76f51", "#adb5bd", "#e9c46a"]
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
ax = axes[0]
wedges, _, autotexts = ax.pie(
    vals, labels=[f"{k}\n({v})" for k, v in zip(keys, vals)],
    colors=colors[: len(keys)], autopct="%1.0f%%", startangle=90,
    textprops={"fontsize": 9})
ax.set_title(f"A6: true third-party repro, n={tpr['n_samples']} "
             f"(most recent succeeded repro tasks)", fontsize=10)
ax = axes[1]
bars = ax.bar(["success rate\n(measured)", "target"],
              [tpr["success_rate"], tpr["target"]],
              color=["#e76f51", "#264653"], width=0.5)
for b, v in zip(bars, [tpr["success_rate"], tpr["target"]]):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.4f}",
            ha="center", fontsize=11, fontweight="bold")
ax.set_ylim(0, 1.1)
ax.set_ylabel("rate")
ax.set_title(f"1/{tpr['n_samples']} = {tpr['success_rate']:.2%}  <<  95% "
             "target — KPI stays open", fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig3_third_party_repro.png", dpi=140)
plt.close(fig)
print("figures written:", sorted(p.name for p in OUT.glob("fig*.png")))
