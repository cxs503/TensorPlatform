#!/usr/bin/env python3
"""Generate G-SAMPLE R1 report figures from run_summary.json (m30164).

Every number is read from the pipeline outputs (run_summary.json /
report.json); nothing is hand-entered.  No field-quantity contour is
produced because this is a pure backend/mechanism task with no PDE field
output — the comparison figure is the store-audit vs backfill-report
consistency check instead.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RUN = Path(__file__).resolve().parent / "gsample_run"
SUMMARY = json.loads((RUN / "run_summary.json").read_text(encoding="utf-8"))
REPORT = json.loads((RUN / "report.json").read_text(encoding="utf-8"))


def fig_funnel() -> Path:
    t = SUMMARY["backfill"]["totals"]
    labels = ["read", "accepted", "invalid_schema", "duplicates"]
    values = [t[k] for k in labels]
    colors = ["#4878a8", "#2e8b57", "#c0392b", "#e67e22"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bars = ax.bar(labels, values, color=colors)
    for b, v in zip(bars, values):
        ax.text(b.get_x() + b.get_width() / 2, v + 2, str(v),
                ha="center", fontsize=10)
    ax.set_ylabel("records")
    ax.set_title("G-SAMPLE backfill funnel (m30164 R1, synthetic corpus)")
    ax.set_ylim(0, max(values) * 1.15)
    fig.tight_layout()
    out = RUN / "fig1_backfill_funnel.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def fig_distributions() -> Path:
    by_domain = SUMMARY["backfill"]["by_domain"]
    by_status = SUMMARY["backfill"]["by_validation_status"]
    by_level = SUMMARY["backfill"]["by_evidence_level"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    for ax, data, title in (
        (axes[0], by_domain, "by domain (synthetic labels)"),
        (axes[1], by_status, "by validation_status"),
        (axes[2], by_level, "by evidence_level"),
    ):
        keys = list(data)
        bars = ax.bar(keys, [data[k] for k in keys],
                      color=["#4878a8", "#2e8b57", "#e67e22", "#8e44ad", "#16a085"][:len(keys)])
        for b, k in zip(bars, keys):
            ax.text(b.get_x() + b.get_width() / 2, data[k] + 2, str(data[k]),
                    ha="center", fontsize=9)
        ax.set_title(title, fontsize=10)
        ax.set_ylim(0, max(data.values()) * 1.15)
    fig.suptitle("Accepted corpus distributions (n=%d)" % SUMMARY["backfill"]["totals"]["accepted"],
                 fontsize=11)
    fig.tight_layout()
    out = RUN / "fig2_distributions.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def fig_consistency() -> Path:
    """Store audit read-back vs backfill report, per domain (consistency check)."""
    rep = SUMMARY["backfill"]["by_domain"]
    aud = SUMMARY["store"]["audit"]["by_domain"]
    keys = sorted(set(rep) | set(aud))
    x = range(len(keys))
    w = 0.38
    fig, ax = plt.subplots(figsize=(7, 4.2))
    b1 = ax.bar([i - w / 2 for i in x], [rep.get(k, 0) for k in keys], w,
                label="backfill report (pipeline)", color="#4878a8")
    b2 = ax.bar([i + w / 2 for i in x], [aud.get(k, 0) for k in keys], w,
                label="store audit (DB read-back)", color="#2e8b57")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2,
                    str(int(b.get_height())), ha="center", fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels(keys)
    ax.set_ylabel("samples")
    ax.set_title("Consistency: pipeline report vs store audit (per domain)")
    ax.legend(fontsize=9)
    ax.set_ylim(0, max(max(rep.values()), max(aud.values())) * 1.15)
    fig.tight_layout()
    out = RUN / "fig3_audit_consistency.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def main() -> int:
    outs = [fig_funnel(), fig_distributions(), fig_consistency()]
    for p in outs:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
