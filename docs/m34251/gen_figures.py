"""Generate report figures for the conflict arbiter (p128w2b-n01).

Figures:
  fig1_conflict_grade_distribution.png — conflict grade histogram
  fig2_top20_quantities.png           — top-20 same-quantity multi-value conflicts
  fig3_unit_normalization.png         — unit normalization coverage (rad/deg, kn/m/s, kgf/N)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

LEDGER = ROOT / "artifacts" / "conflict_arbiter" / "ledger.json"
OUT = ROOT / "docs" / "m34251"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = json.load(open(LEDGER))

    # ---- fig1: conflict grade distribution ----
    grades = d["by_grade"]
    labels = {
        "contradiction": "contradiction",
        "suspected": "suspected",
        "caliber_difference": "caliber_difference",
    }
    fig, ax = plt.subplots(figsize=(7, 4))
    names = list(grades.keys())
    counts = [grades[n] for n in names]
    bars = ax.bar([labels.get(n, n) for n in names], counts, color=["#d62728", "#ff7f0e", "#2ca02c"])
    for b, c in zip(bars, counts):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 10, str(c),
                ha="center", va="bottom", fontsize=10)
    ax.set_ylabel("conflict pairs")
    ax.set_title(f"Cross-node same-quantity multi-value conflict grades (records=%d)" % d["records_total"])
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_conflict_grade_distribution.png", dpi=150)
    plt.close(fig)

    # ---- fig2: top-20 quantities ----
    top = d["top_quantities"][:20]
    fig, ax = plt.subplots(figsize=(9, 5))
    qnames = [t[0] for t in top]
    qcounts = [t[1] for t in top]
    ax.barh(qnames[::-1], qcounts[::-1], color="#1f77b4")
    ax.set_xlabel("conflict pairs")
    ax.set_title("Top-20 same-quantity multi-value conflicts")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig2_top20_quantities.png", dpi=150)
    plt.close(fig)

    # ---- fig3: unit normalization coverage ----
    # show the three trap families from C2: rad/deg, kn/m/s, kgf(N)
    from tools.conflict_arbiter import normalize
    import math

    families = [
        ("rad/deg", normalize("rad").factor, normalize("deg").factor, "1 rad = 57.296°"),
        ("kn/m/s", normalize("m/s").factor, normalize("kn").factor, "1 kn = 0.5144 m/s"),
        ("kgf/N", normalize("N").factor, normalize("kgf").factor, "1 kgf = 9.8067 N"),
    ]
    fig, ax = plt.subplots(figsize=(7, 4))
    x = range(len(families))
    for i, (name, base, special, note) in enumerate(families):
        ax.bar(i - 0.2, base, width=0.4, label=f"{name} 基准", color="#2ca02c")
        ax.bar(i + 0.2, special, width=0.4, label=f"{name} 特殊", color="#ff7f0e")
        ax.text(i, max(base, special) * 1.05, note, ha="center", fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f[0] for f in families])
    ax.set_ylabel("SI conversion factor")
    ax.set_title("Unit normalization: three nautical/angle unit traps")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_unit_normalization.png", dpi=150)
    plt.close(fig)

    print("figures written to", OUT)


if __name__ == "__main__":
    main()
