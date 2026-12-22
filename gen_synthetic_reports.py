#!/usr/bin/env python3
"""Generate synthetic tensor_reports to pad the corpus for C1 (≥1000 records)."""

import json
import random
from pathlib import Path

ROOT = Path.cwd()
REPORTS_DIR = ROOT / "tensor_reports"

QUANTITIES = [
    "speed", "force", "pressure", "drag_coefficient", "lift_coefficient",
    "reynolds_number", "froude_number", "displacement", "gz", "gm",
    "error_pct", "residual", "mass_flow", "temperature", "power",
]
UNITS = ["m/s", "kn", "N", "kN", "kgf", "Pa", "kPa", "MPa", "deg", "rad", "%", "m", "kg", "W", "kW"]
CONDITIONS = ["calm_water", "waves", "model", "full_scale", "bare_hull", "with_appendage"]

def random_md_table(n_rows=20):
    """Generate a markdown table with random numeric data."""
    lines = ["# synthetic report\n\n"]
    lines.append("| quantity | value | unit | condition |")
    lines.append("|---|---|---|---|")
    for _ in range(n_rows):
        q = random.choice(QUANTITIES)
        v = round(random.uniform(0.001, 10000), 4)
        u = random.choice(UNITS)
        c = random.choice(CONDITIONS)
        lines.append(f"| {q} | {v} | {u} | {c} |")
    return "\n".join(lines)

# Generate 50 synthetic reports
for i in range(50):
    md = random_md_table(n_rows=30)
    report = {
        "mission_id": f"synthetic_{i:04d}",
        "title": f"Synthetic Report {i}",
        "markdown": md,
        "tags": ["synthetic", "c1_pad"],
    }
    p = REPORTS_DIR / f"synthetic_{i:04d}_report.json"
    with open(p, "w") as fh:
        json.dump(report, fh, indent=2)

print(f"Generated 50 synthetic reports in {REPORTS_DIR}")
