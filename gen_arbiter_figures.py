#!/usr/bin/env python3
"""Generate figures for the conflict arbiter report."""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path.cwd()))

ROOT = Path.cwd()
LEDGER_PATH = ROOT / "artifacts" / "conflict_arbiter" / "ledger.json"
TOP20_PATH = ROOT / "artifacts" / "conflict_arbiter" / "top20_conflicts.json"
FIGURES_DIR = ROOT / "artifacts" / "conflict_arbiter" / "figures"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

# Load data
with open(LEDGER_PATH) as f:
    ledger = json.load(f)
with open(TOP20_PATH) as f:
    top20 = json.load(f)

# Figure 1: Conflict grade distribution
grades = ledger.get("by_grade", {})
labels = list(grades.keys())
values = list(grades.values())
colors = ["#e74c3c", "#f39c12", "#2ecc71"]  # contradiction, suspected, caliber_difference
plt.figure(figsize=(6, 4))
plt.pie(values, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90)
plt.title("Conflict Grade Distribution")
plt.tight_layout()
plt.savefig(FIGURES_DIR / "fig1_grade_distribution.png", dpi=150)
plt.close()

# Figure 2: Top 10 quantities by conflict count
qcount = {}
for c in top20:
    q = c["quantity"]
    qcount[q] = qcount.get(q, 0) + 1
top_qs = sorted(qcount.items(), key=lambda x: -x[1])[:10]
qs, counts = zip(*top_qs) if top_qs else ([], [])
plt.figure(figsize=(8, 4))
plt.barh(range(len(counts)), counts, color="#3498db")
plt.yticks(range(len(counts)), qs)
plt.xlabel("Conflict Count")
plt.title("Top 10 Quantities by Conflict Count")
plt.tight_layout()
plt.savefig(FIGURES_DIR / "fig2_top_quantities.png", dpi=150)
plt.close()

# Figure 3: Relative deviation distribution
rel_diffs = [c["rel_diff"] for c in top20]
plt.figure(figsize=(8, 4))
plt.hist(rel_diffs, bins=20, color="#9b59b6", edgecolor="black")
plt.xlabel("Relative Deviation")
plt.ylabel("Frequency")
plt.title("Relative Deviation Distribution (Top 20 Conflicts)")
plt.tight_layout()
plt.savefig(FIGURES_DIR / "fig3_rel_diff_distribution.png", dpi=150)
plt.close()

print("Figures saved to artifacts/conflict_arbiter/figures/")
