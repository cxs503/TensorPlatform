"""Generate the evidence-density scheduler figure (m28559).

Panel 1: dynamic weight vs evidence density (gamma sweep).
Panel 2: pool ranking before/after evidence accumulation (self-optimisation).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from services import evidence_density_scheduler as eds  # noqa: E402

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

# ── panel 1: weight vs density ────────────────────────────────────────────
densities = [i / 100 for i in range(101)]
for gamma, label in [(0.5, "gamma=0.5 (gentle)"), (1.0, "gamma=1.0 (linear)"), (2.0, "gamma=2.0 (aggressive)")]:
    weights = [eds.dynamic_weight(d, config={"gamma": gamma}) for d in densities]
    ax1.plot(densities, weights, label=label, lw=2)
ax1.set_xlabel("evidence density")
ax1.set_ylabel("dynamic weight")
ax1.set_title("weight = base * (1 - density)^gamma")
ax1.legend()
ax1.grid(alpha=0.3)

# ── panel 2: pool ranking before/after ─────────────────────────────────────
def _task(tid, *, count, quality, coverage, need):
    return {"task_id": tid, "evidence": {
        "count": count, "quality": quality, "coverage": coverage, "need": need,
    }}

pool = [
    _task("t-001", count=0, quality=None, coverage=0.0, need=5),
    _task("t-002", count=1, quality="MOCK", coverage=0.3, need=5),
    _task("t-003", count=3, quality="REAL", coverage=0.7, need=5),
    _task("t-004", count=5, quality="REAL", coverage=1.0, need=5),
]
grown = [
    _task("t-001", count=0, quality=None, coverage=0.0, need=5),
    _task("t-002", count=5, quality="REAL", coverage=1.0, need=5),
    _task("t-003", count=3, quality="REAL", coverage=0.7, need=5),
    _task("t-004", count=5, quality="REAL", coverage=1.0, need=5),
]
before = {r["task_id"]: r["rank"] for r in eds.allocate_weights(pool)["schedule"]}
after = {r["task_id"]: r["rank"] for r in eds.allocate_weights(grown)["schedule"]}
tids = list(before.keys())
x = range(len(tids))
ax2.plot(x, [before[t] for t in tids], "o-", label="before (t-002 early)", lw=2)
ax2.plot(x, [after[t] for t in tids], "s--", label="after (t-002 fully evidenced)", lw=2)
ax2.set_xticks(list(x))
ax2.set_xticklabels(tids)
ax2.set_ylabel("priority rank (1 = highest)")
ax2.set_title("self-optimisation: queue reshuffles as evidence accumulates")
ax2.legend()
ax2.grid(alpha=0.3)
ax2.invert_yaxis()

fig.tight_layout()
out = Path("artifacts/evidence_density_scheduler/evidence_density_scheduler.png")
fig.savefig(out, dpi=150)
print(f"wrote {out}")
