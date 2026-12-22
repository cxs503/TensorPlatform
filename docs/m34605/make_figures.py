#!/usr/bin/env python3
"""m34605 — report figures, generated from runs/m34605/results.json (zero hand-copy)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "runs" / "m34605"
results = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
stages = {s["name"]: s for s in results["stages"]}
crit = results["criteria"]

plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})

# ── fig 1: dashboard at S6 (mixed levels, one REAL decayed) ────────────────
snap = stages["S6_dashboard_mixed"]["dashboard"]
levels = list(snap["counts_by_level"].keys())
verified = [snap["counts_by_level_status"][lv]["VERIFIED"] for lv in levels]
decayed = [snap["counts_by_level_status"][lv]["DECAYED"] for lv in levels]

fig, ax = plt.subplots(figsize=(7, 4))
x = range(len(levels))
b1 = ax.bar(x, verified, label="VERIFIED", color="#2a9d8f")
b2 = ax.bar(x, decayed, bottom=verified, label="DECAYED", color="#e76f51")
for i, lv in enumerate(levels):
    total = verified[i] + decayed[i]
    if total:
        ax.text(i, total + 0.05, str(total), ha="center", fontweight="bold")
ax.set_xticks(list(x))
ax.set_xticklabels(levels)
ax.set_ylabel("capabilities")
ax.set_title("Capability decay dashboard (stage S6): level x lifecycle status")
ax.legend()
fig.tight_layout()
fig.savefig(OUT / "fig1_dashboard.png", dpi=140)
plt.close(fig)

# ── fig 2: lifecycle timeline ───────────────────────────────────────────────
events = []
for s in results["stages"]:
    for e in s.get("events", []):
        events.append((s["name"], e["trigger"], e["capability_id"]))
    for r in s.get("revalidations", []):
        events.append((s["name"], "revalidate:" + ("PASS" if r["passed"] else "FAIL"), r["capability_id"]))

fig, ax = plt.subplots(figsize=(8, 4.5))
y = 0
for stage, kind, cap in events:
    color = {"code_change": "#e9c46a", "dependency_update": "#2a9d8f",
             "environment_drift": "#264653", "periodic": "#8d99ae"}.get(kind, "#e76f51")
    if kind.startswith("revalidate:"):
        color = "#2a9d8f" if kind.endswith("PASS") else "#e76f51"
    ax.scatter([y], [0], c=color, s=90, zorder=3, edgecolor="k", linewidth=0.5)
    ax.annotate(f"{stage}\n{kind}\n{cap}", (y, 0), textcoords="offset points",
                xytext=(0, 14), ha="center", fontsize=7)
    y += 1
ax.set_xlim(-0.7, y - 0.3)
ax.set_ylim(-0.6, 1.6)
ax.set_yticks([])
ax.set_xlabel("event sequence (stages S0..S7)")
ax.set_title("Decay lifecycle: trigger -> auto-revalidation -> VERIFIED/DECAYED")
fig.tight_layout()
fig.savefig(OUT / "fig2_lifecycle.png", dpi=140)
plt.close(fig)

# ── fig 3: performance vs budget ───────────────────────────────────────────
perf = crit["c_g_perf_100"]
det = [crit["c_a_code_change"], crit["c_b_dependency_update"], crit["c_c_environment_drift"]]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 3.8))
ax1.bar(["scan 100 caps"], [perf["scan_seconds"]], color="#264653")
ax1.axhline(10.0, color="#e76f51", ls="--", lw=1.5, label="budget 10 s")
ax1.set_yscale("log")
ax1.set_ylim(1e-3, 30)
ax1.set_ylabel("seconds (log)")
ax1.set_title(f"Decay detection, n={perf['n_capabilities']} caps\nmeasured {perf['scan_seconds']*1000:.1f} ms")
ax1.legend(fontsize=8)

names = ["code change", "dependency update", "env drift"]
vals = [d["detection_seconds"] for d in det]
ax2.bar(names, vals, color=["#e9c46a", "#2a9d8f", "#264653"])
ax2.axhline(60.0, color="#e76f51", ls="--", lw=1.5, label="budget 60 s")
ax2.set_yscale("log")
ax2.set_ylim(1e-3, 300)
ax2.set_ylabel("seconds (log)")
ax2.set_title("Detection latency (synchronous cycle)")
ax2.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "fig3_performance.png", dpi=140)
plt.close(fig)

print("figures written:", sorted(p.name for p in OUT.glob("fig*.png")))
