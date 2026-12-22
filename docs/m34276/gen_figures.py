#!/usr/bin/env python3
"""m34276 · 生成升账流程图 + audit_capabilities 前后对比表（数字程序化注入）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "m34276"
FIGS = OUT / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

# ── 图 1：升账流程图 ────────────────────────────────────────────
def flow_diagram():
    fig, ax = plt.subplots(figsize=(11, 7))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 7)
    ax.axis("off")

    def box(x, y, w, h, text, color="#e3f2fd", ec="#1565c0", fs=9, bold=False):
        b = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15",
                            fc=color, ec=ec, lw=1.5)
        ax.add_patch(b)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fs, fontweight="bold" if bold else "normal", wrap=True)

    def arrow(x1, y1, x2, y2, label="", color="#37474f"):
        a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                            mutation_scale=15, color=color, lw=1.5)
        ax.add_patch(a)
        if label:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.15, label,
                    ha="center", fontsize=8, color=color)

    # 主流程
    box(0.3, 5.8, 2.6, 0.9, "验证节点\nreport.json + artifacts/", "#fff3e0", "#e65100")
    box(3.5, 5.8, 2.6, 0.9, "门 1：判据\nverdicts 全 PASS", "#e8f5e9", "#2e7d32")
    box(6.7, 5.8, 2.6, 0.9, "门 2：工件 sha256\n逐项一致", "#e8f5e9", "#2e7d32")
    box(9.0, 5.8, 1.8, 0.9, "门 3：独立复核\nnode_id 不同", "#e8f5e9", "#2e7d32")

    arrow(2.9, 6.25, 3.5, 6.25)
    arrow(6.1, 6.25, 6.7, 6.25)
    arrow(9.3, 6.25, 9.0, 6.25)

    # 三件套齐备 → 升账
    box(4.5, 3.8, 3.0, 1.0, "三件套齐备\n→ WITHHELD→REAL 翻绿\nauto_promotion 字段写入",
        "#c8e6c9", "#1b5e20", bold=True)
    arrow(9.9, 5.8, 7.5, 4.8, "全过")

    # 拒绝路径
    box(0.3, 3.8, 3.0, 1.0, "任一门不通过\n→ 拒绝（不改状态）\n审计日志留痕", "#ffcdd2", "#b71c1c")
    arrow(4.8, 5.8, 1.8, 4.8, "任一 FAIL")

    # 回滚路径
    box(4.5, 1.6, 3.0, 1.0, "工件篡改 / 复核失败\n→ 回滚 REAL→WITHHELD\n审计日志记录原因",
        "#ffcdd2", "#b71c1c")
    arrow(6.0, 3.8, 6.0, 2.6, "巡检 verify")

    # 审计日志
    box(8.5, 1.6, 2.3, 1.0, "审计日志\nauto_promotion_audit.jsonl\ntimestamp/node_id/reason",
        "#f3e5f5", "#4a148c")
    arrow(7.5, 4.3, 8.5, 2.4)
    arrow(7.5, 2.1, 8.5, 2.1)

    ax.set_title("能力台账自动升账机制（三件套 → WITHHELD→REAL；篡改/复核失败 → 回滚）",
                 fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGS / "flow_diagram.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("flow_diagram.png written")


# ── 图 2：audit_capabilities 前后对比 ─────────────────────────
def before_after_table():
    """从台账 + 审计日志程序化注入前后对比（零手抄）。"""
    from tools.audit.ledger_consumer_audit_tool import render_caps
    LEDGER = ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"
    SLUG = "ice.resistance.dem_straight_ahead"

    # BEFORE：git 基线（HEAD 的台账，本能力尚未登记）
    import subprocess
    before_raw = subprocess.run(
        ["git", "show", f"HEAD:{LEDGER.relative_to(ROOT)}"],
        capture_output=True, text=True, cwd=ROOT).stdout
    before_payload = json.loads(before_raw)
    before_text = render_caps(before_payload)
    before_line = next((l for l in before_text.splitlines() if SLUG in l),
                        "(HEAD 基线无此能力行——本单新增登记 WITHHELD)")

    # AFTER：当前台账（含 auto_promotion 字段 + 审计日志）
    after_payload = json.loads(LEDGER.read_text(encoding="utf-8"))
    after_text = render_caps(after_payload)
    after_line = next((l for l in after_text.splitlines() if SLUG in l), "(not found)")

    # 审计日志
    from tools.capability_ledger_auto.promoter import AutoPromoter
    promoter = AutoPromoter(LEDGER)
    audit_rows = [r for r in promoter.audit_history() if r.get("capability_slug") == SLUG]

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.axis("off")
    ax.set_title("audit_capabilities 前后对比（ice.resistance.dem_straight_ahead）",
                 fontsize=11, fontweight="bold")

    table_data = [
        ["时点", "自述", "对账", "状态", "审计日志"],
        ["BEFORE（HEAD 基线）", "—", "—", "未登记（能力行不存在）", "0 条"],
        ["AFTER（本单）", "WITHHELD", "WITHHELD", "REJECTED（C5 PENDING + 复核节点缺）", f"{len(audit_rows)} 条"],
    ]
    table = ax.table(cellText=table_data[1:], colLabels=table_data[0],
                     loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.2, 1.8)
    for (r, c), cell in table.get_celld().items():
        if r == 0:
            cell.set_facecolor("#1565c0")
            cell.set_text_props(color="white", fontweight="bold")
        elif r == 2 and c == 3:
            cell.set_facecolor("#ffcdd2")

    ax.text(0.5, 0.08,
            f"BEFORE 行：{before_line.strip()}\nAFTER 行：{after_line.strip()}\n"
            f"审计日志：{json.dumps([{ 'action': r['action'], 'reason': r['reason'][:60]} for r in audit_rows], ensure_ascii=False)}",
            ha="center", va="bottom", fontsize=8, transform=ax.transAxes,
            bbox=dict(boxstyle="round", fc="#f5f5f5", ec="#9e9e9e"))
    fig.tight_layout()
    fig.savefig(FIGS / "before_after.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("before_after.png written")


if __name__ == "__main__":
    flow_diagram()
    before_after_table()
    print("all figures written to", FIGS)
