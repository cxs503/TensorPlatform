"""Evidence-density scheduler demo — self-optimisation with real numbers (m28559).

Runs the pure mechanism on a synthetic task pool, prints the density→weight→rank
table, and shows the self-optimisation reshuffle as evidence accumulates.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from services import evidence_density_scheduler as eds  # noqa: E402


def _task(tid, *, count, quality, coverage, need):
    return {"task_id": tid, "evidence": {
        "count": count, "quality": quality, "coverage": coverage, "need": need,
    }}


def main() -> dict:
    # ── pool: 4 tasks at different evidence stages ────────────────────────
    pool = [
        _task("t-001", count=0, quality=None, coverage=0.0, need=5),          # brand new
        _task("t-002", count=1, quality="MOCK", coverage=0.3, need=5),        # early
        _task("t-003", count=3, quality="REAL", coverage=0.7, need=5),        # mid
        _task("t-004", count=5, quality="REAL", coverage=1.0, need=5),        # fully evidenced
    ]
    sched = eds.allocate_weights(pool)
    print("=== evidence-density schedule ===")
    print(f"{'task':<8}{'density':<10}{'weight':<10}{'share':<10}{'rank':<6}")
    for r in sched["schedule"]:
        print(f"{r['task_id']:<8}{r['density']:<10.4f}{r['weight']:<10.4f}{r['share']:<10.4f}{r['rank']:<6}")

    # ── self-optimisation: t-002 accumulates evidence → reshuffle ─────────
    grown = [
        _task("t-001", count=0, quality=None, coverage=0.0, need=5),
        _task("t-002", count=5, quality="REAL", coverage=1.0, need=5),       # now fully evidenced
        _task("t-003", count=3, quality="REAL", coverage=0.7, need=5),
        _task("t-004", count=5, quality="REAL", coverage=1.0, need=5),
    ]
    sched2 = eds.allocate_weights(grown)
    print("\n=== after t-002 accumulates evidence ===")
    for r in sched2["schedule"]:
        print(f"{r['task_id']:<8}{r['density']:<10.4f}{r['weight']:<10.4f}{r['share']:<10.4f}{r['rank']:<6}")

    before = {r["task_id"]: r["rank"] for r in sched["schedule"]}
    after = {r["task_id"]: r["rank"] for r in sched2["schedule"]}
    print("\nrank shift:", {k: f"{before[k]} -> {after[k]}" for k in before})

    return {
        "pool": [{"task_id": t["task_id"], **t["evidence"]} for t in pool],
        "schedule_before": sched["schedule"],
        "schedule_after": sched2["schedule"],
        "rank_shift": {k: [before[k], after[k]] for k in before},
        "signature": sched["signature"],
    }


if __name__ == "__main__":
    out = main()
    Path("artifacts/evidence_density_scheduler/demo_result.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False)
    )
    print("\nwrote artifacts/evidence_density_scheduler/demo_result.json")
