#!/usr/bin/env python3
"""m29250 memory-loop four-ring timeline figure (data = SQL recompute, recompute_timeline.out)."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timezone

plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

T = lambda s: datetime.fromisoformat(s).astimezone(timezone.utc)

events = [
    ("source mission m28940 finished\n(tensor_dev_missions row 28940, failed)",
     T("2026-12-02T05:23:04+00:00"), "#d62728", "v"),
    ("ring-1 lesson written\n(NKL row 3516 + KB row 3362, +143 ms)",
     T("2026-12-02T05:23:04.277546+00:00"), "#ff7f0e", "s"),
    ("ring-2 first injection into m28999\n(1 s after mission created, 06:32:00)",
     T("2026-12-02T06:32:00+00:00"), "#2ca02c", "^"),
    ("ring-3 earliest citation, m29069\n(production hook, 10:29:33)",
     T("2026-12-02T10:29:33+00:00"), "#1f77b4", "o"),
    ("ring-3 last citation (this E2E run)\n(15:40:57, cited_count=17)",
     T("2026-12-02T15:40:57+00:00"), "#9467bd", "D"),
]

fig, ax = plt.subplots(figsize=(11, 4.8), dpi=140)
y = list(range(len(events), 0, -1))
for (label, ts, c, mk), yy in zip(events, y):
    ax.plot([ts], [yy], marker=mk, color=c, ms=11, zorder=5)
    ax.text(ts, yy + 0.34, label, ha="center", va="bottom", fontsize=8.2)
    ax.axhline(yy, color="#dddddd", lw=0.7, zorder=1)

ax.annotate("", xy=(T("2026-12-02T06:32:00+00:00"), 0.30),
            xytext=(T("2026-12-02T05:23:04+00:00"), 0.30),
            arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.2))
ax.text(T("2026-12-02T05:57:00+00:00"), 0.14, "loop latency 68 m 56 s\n(lesson born -> first injection)",
        ha="center", fontsize=8.5)
ax.annotate("", xy=(T("2026-12-02T10:29:33+00:00"), 0.30),
            xytext=(T("2026-12-02T06:32:00+00:00"), 0.30),
            arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.2))
ax.text(T("2026-12-02T08:30:00+00:00"), 0.14, "3 h 57 m 33 s (-> earliest citation)",
        ha="center", fontsize=8.5)

ax.set_xlim(T("2026-12-02T04:30:00+00:00"), T("2026-12-02T16:30:00+00:00"))
ax.set_ylim(0, len(events) + 1.3)
ax.set_yticks([])
ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=timezone.utc))
ax.set_title("Memory loop four-ring timeline, real lesson negk:loop:28940 (2026-12-02 UTC, SQL-recomputed)",
             fontsize=10.5)
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
out = "docs/m29250/memory_loop_timeline.png"
fig.savefig(out, bbox_inches="tight")
print("saved", out)
