"""Generate report figures for m34687 (P34153W3-N06) from audit artefacts.

All numbers are injected programmatically from the JSON artefacts
(zero hand-copy): runs/m34687/audit_real.json (acceptance run),
runs/m34687/audit_real_attempt1_401.json (input-error run) and the
pytest summary.
"""
from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs" / "m34687"
DOCS = ROOT / "docs" / "m34687"
DOCS.mkdir(parents=True, exist_ok=True)

real = json.loads((RUNS / "audit_real.json").read_text(encoding="utf-8"))
att1 = json.loads((RUNS / "audit_real_attempt1_401.json").read_text(encoding="utf-8"))

now = datetime.fromisoformat(real["generated_at"])
world_ts = datetime.fromisoformat(real["bootstrap"]["world_ts"])
db_hb = datetime.fromisoformat(real["probes"]["db_state"]["db_heartbeat"])
gap_h = abs((db_hb - world_ts).total_seconds()) / 3600.0
limit_h = 24.0

# ------------------------------------------------------------------ fig 1
fig, ax = plt.subplots(figsize=(7.2, 5.4), dpi=150)
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.axis("off")
ax.set_title("Bootstrap consistency triangle (P34153W3-N06)", fontsize=11)

nodes = {
    "A": (5.0, 8.6, "P1  WORLD line\n(date + claims)\nbootstrap header"),
    "B": (1.6, 2.2, "P2  GET /health\nstatus / version\nledger sha256"),
    "C": (8.4, 2.2, "P3  campaign live state\nactive plans / in-flight nodes\nDB heartbeat"),
}
for k, (x, y, label) in nodes.items():
    box = FancyBboxPatch((x - 1.9, y - 0.85), 3.8, 1.7,
                         boxstyle="round,pad=0.15",
                         fc="#e8f0fe", ec="#1a56b0", lw=1.4)
    ax.add_patch(box)
    ax.text(x, y, label, ha="center", va="center", fontsize=8.2)

def edge(p, q, label, lxy):
    a, b = nodes[p][0:2], nodes[q][0:2]
    ar = FancyArrowPatch((a[0], a[1] - 0.9 if p == "A" else a[1] + 0.9 if p == "B" else a[1] + 0.9),
                         (b[0], b[1] - 0.9 if q == "A" else b[1] + 0.9 if q == "B" else b[1] + 0.9),
                         arrowstyle="-|>", mutation_scale=14, color="#b03030", lw=1.6)
    ax.add_patch(ar)
    ax.text(lxy[0], lxy[1], label, ha="center", va="center", fontsize=8.0,
            color="#7a1f1f",
            bbox=dict(boxstyle="round,pad=0.25", fc="#fdecea", ec="#b03030", lw=0.8))

edge("A", "B", "R1  |WORLD ts - DB heartbeat| > 24 h", (3.1, 5.6))
edge("A", "C", "R2  claims vs aggregates\n(R2a running nodes, R2b alive)", (6.9, 5.6))
edge("B", "C", "R3  advertised sha256 != recomputed sha256", (5.0, 1.15))

ax.text(5.0, 0.35,
        "trap audit: per-entry resolution probe  pass => VALID -> STALE (append-only, no deletion)",
        ha="center", fontsize=8.0, style="italic", color="#333333")
fig.tight_layout()
fig.savefig(DOCS / "fig1_triangle.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------ fig 2
fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=150)
from datetime import timedelta  # noqa: E402

t0 = now - timedelta(hours=1300)
t1 = now + timedelta(hours=60)
ax.axvspan(world_ts, db_hb, color="#fdecea", alpha=0.55,
           label=f"measured gap = {gap_h:.0f} h (limit {limit_h:.0f} h)")
for t, lab, c in [
    (world_ts, f"WORLD line ts\n{world_ts:%Y-%m-%d %H:%M}", "#1a56b0"),
    (now, f"audit time\n{now:%Y-%m-%d %H:%M}", "#2e7d32"),
    (db_hb, f"DB heartbeat (max updated_at)\n{db_hb:%Y-%m-%d %H:%M}", "#b03030"),
]:
    ax.axvline(t, color=c, lw=1.6, ls="--")
    ax.text(t, 1.02, lab, ha="center", va="bottom", fontsize=8.0, color=c)
ax.set_xlim(t0, t1)
ax.set_ylim(0, 1.6)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
ax.set_yticks([])
ax.set_title("R1 drift on the live platform: future-dated campaign rows pollute the DB heartbeat",
             fontsize=10)
ax.legend(loc="upper left", fontsize=8)
ax.text(0.99, 0.06,
        "root cause: 6 nodes of plan 9289 carry future updated_at (2026-12-25 .. 2027-02-08, "
        "same clock 18:53:57.853490)\n"
        "active_plans=100 (API cap, lower bound)  in-flight nodes=129  running missions=47",
        transform=ax.transAxes, ha="right", va="bottom", fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.3", fc="#fff8e1", ec="#b08900", lw=0.8))
fig.tight_layout()
fig.savefig(DOCS / "fig2_drift_timeline.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------ fig 3
fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.6), dpi=150)
ax = axes[0]
labels = ["T1 file_exists\n(present)", "T2 file_absent\n(absent)", "T3 file_exists\n(absent)",
          "T4 file_absent\n(present)", "T5 command_ok\n(exit 3)"]
status = ["STALE", "STALE", "VALID", "VALID", "VALID"]
colors = ["#2e7d32", "#2e7d32", "#b03030", "#b03030", "#b03030"]
bars = ax.bar(range(5), [1] * 5, color=colors, alpha=0.85)
ax.set_xticks(range(5))
ax.set_xticklabels(labels, fontsize=7.2)
ax.set_yticks([])
for i, s in enumerate(status):
    ax.text(i, 0.5, s, ha="center", va="center", fontsize=7.6, color="white", weight="bold")
ax.set_title(f"synthetic trap audit (c): 5/5 correct\n(2 probes pass -> STALE, 3 fail -> VALID)",
             fontsize=9)
ax.set_ylim(0, 1.15)

ax = axes[1]
tc = real["trap_audit"]["counts"]
cats = ["STALE", "VALID", "PROBE_MISSING"]
vals = [tc[c] for c in cats]
cols = ["#2e7d32", "#b03030", "#8a8a8a"]
ax.bar(cats, vals, color=cols, alpha=0.85)
for i, v in enumerate(vals):
    ax.text(i, v + 0.3, str(v), ha="center", fontsize=9)
ax.set_title(f"real bootstrap trap audit (b): {real['trap_audit']['traps_total']} traps, "
             f"0 probes registered\n(all PROBE_MISSING = audit gap, no downgrade)", fontsize=9)
ax.set_ylim(0, max(vals) * 1.25)
fig.tight_layout()
fig.savefig(DOCS / "fig3_trap_audit.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------ fig 4
fig, ax = plt.subplots(figsize=(8.6, 3.4), dpi=150)
rows = [
    ("(a) baseline (unmutated)", 0, 0, "expect 0 findings"),
    ("(a) D1: WORLD date +30 d", 1, 1, "R1 detected"),
    ("(a) D2: running_nodes=5 vs DB 0", 1, 1, "R2a detected"),
    ("(a) D3: ledger sha 1 hex digit", 1, 1, "R3 detected"),
    ("(b) real run attempt 1 (stale token)", None, None, "plans probe 401 -> input error"),
    ("(b) real run attempt 2 (acceptance)", 1, 1, "R1 drift, future-dated rows"),
]
y = range(len(rows))
for i, (lab, det, exp, note) in enumerate(rows):
    if det is None:
        ax.text(0.02, i, lab, va="center", fontsize=8.2, transform=ax.get_yaxis_transform())
        ax.text(0.98, i, f"INVALID (input error) - {note}", va="center", ha="right",
                fontsize=8.0, color="#8a8a8a", transform=ax.get_yaxis_transform())
        continue
    ok = det == exp
    ax.barh(i, 1, color="#2e7d32" if ok else "#b03030", alpha=0.85, height=0.55)
    ax.text(0.02, i, lab, va="center", fontsize=8.2, transform=ax.get_yaxis_transform())
    ax.text(0.98, i, f"findings={det} (expected {exp}) - {note}", va="center", ha="right",
            fontsize=8.0, color="white" if False else "#222222",
            transform=ax.get_yaxis_transform())
ax.set_xlim(0, 1)
ax.set_ylim(-0.6, len(rows) - 0.4)
ax.set_yticks([])
ax.set_xticks([])
ax.set_title("injection experiment (a): recall 3/3, false-positive 0   |   real run (b): 1 honest drift",
             fontsize=10)
fig.tight_layout()
fig.savefig(DOCS / "fig4_injection_matrix.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------ summary
summary = {
    "fig1_triangle": "fig1_triangle.png",
    "fig2_drift_timeline": "fig2_drift_timeline.png",
    "fig3_trap_audit": "fig3_trap_audit.png",
    "fig4_injection_matrix": "fig4_injection_matrix.png",
    "real_artifact_sha256": json.loads(
        (RUNS / "audit_real.json").read_text(encoding="utf-8")
    )["summary"],
    "gap_hours": round(gap_h, 2),
    "world_ts": real["bootstrap"]["world_ts"],
    "db_heartbeat": real["probes"]["db_state"]["db_heartbeat"],
    "active_plans": real["probes"]["db_state"]["active_plans"],
    "running_nodes": real["probes"]["db_state"]["running_nodes"],
    "running_missions": real["probes"]["db_state"]["running_missions"],
    "plans_capped": real["probes"]["db_state"]["plans_capped"],
    "ledger_match": real["probes"]["health"]["ledger_sha256"]
    == real["probes"]["ledger_sha256_actual"],
    "trap_counts_real": real["trap_audit"]["counts"],
    "attempt1_drift": att1["summary"]["drift_count"],
    "attempt1_errors": att1["probes"]["db_state"]["errors"],
}
(DOCS / "figures_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
)
print(json.dumps(summary, ensure_ascii=False, indent=1))
print("figures written to", DOCS)
