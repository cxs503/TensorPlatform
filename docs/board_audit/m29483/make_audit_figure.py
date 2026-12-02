#!/usr/bin/env python3
"""board-audit m29483：m29250 四环时间线审计图（数据=审计独立 SQL 复算值，非被审单手抄）。"""
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

OUT = Path(__file__).resolve().parent
v = json.loads((OUT / "verify_output.json").read_text())


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


tl = v["c1_timeline"]
lat = v["c2_latency_s"]
live = v["c5_live_after_snapshot"]["citations_after_154057"]

events = [
    ("① 源单完结 m28940 (failed)", ts(tl["m28940"].split("|")[1]), "tab:red"),
    ("① 写入 NKL#3516 + KB#3362 (+143ms)", ts(tl["nkl_3516"].split("|")[2]), "tab:orange"),
    ("② 首次注入 m28999", ts(tl["first_injected_at"]), "tab:blue"),
    ("③ 首次引用 m29069 (生产钩子)", ts("2026-12-02T10:29:33+00:00"), "tab:green"),
    ("E2E 快照 (cited_count=17)", ts("2026-12-02T15:40:57+00:00"), "tab:purple"),
]
for i, s in enumerate(live):
    events.append((f"审计复核: 快照后生产引用 #{i+1} (cited_count→{18+i})", ts(s), "tab:gray"))

fig, ax = plt.subplots(figsize=(11, 4.2), dpi=140)
for i, (label, t, c) in enumerate(events):
    ax.axvline(t, color=c, lw=1.2, alpha=0.75)
    ax.plot([t], [0], "o", color=c, ms=7, zorder=5)
    ax.annotate(label, (t, 0), xytext=(0, 9 + (i % 3) * 13), textcoords="offset points",
                ha="center", fontsize=8, color=c)
ax.set_ylim(-1, 3.2)
ax.set_yticks([])
ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S", tz=timezone.utc))
ax.set_title("m29250 FEAT-AGENT-HARNESS 记忆回路四环时间线（board-audit m29483 独立 SQL 复算值）\n"
             f"write_to_inject={lat['write_to_inject']:.1f}s  inject_to_first_cite={lat['inject_to_first_cite']:.0f}s  "
             f"注入行={tl['inj_rows']}  cited_count(快照17→现{tl['cited_count_now']})", fontsize=9)
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "audit_timeline.png", bbox_inches="tight")
print("saved", OUT / "audit_timeline.png")
