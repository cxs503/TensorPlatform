"""NOT_SUPPORTED 关闭协议 —— 结果图生成（matplotlib）。

图 1：三问评估矩阵（每条 NOT_SUPPORTED 条目的 Q1/Q2/Q3 命中情况）
图 2：协议流程（评估→判定→文档化→注销）与判定分布

数据从 artifacts/capability_closure/closure_ledger.json 程序化注入（零手抄）。
标签用英文（环境无 CJK 字体，避免豆腐块）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CLOSURE_LEDGER = ROOT / "artifacts" / "capability_closure" / "closure_ledger.json"
OUT_DIR = ROOT / "artifacts" / "capability_closure"


def _load() -> dict:
    return json.loads(CLOSURE_LEDGER.read_text(encoding="utf-8"))


def fig1_assessment_matrix(data: dict) -> Path:
    """三问评估矩阵：每条记录 Q1/Q2/Q3 命中（1=真，0=假）。"""
    records = data["records"]
    ids = [r["capability_id"] for r in records]
    q1 = [1 if r["assessment"]["q1_kpi_anchor"] else 0 for r in records]
    q2 = [1 if r["assessment"]["q2_machine_accept"] else 0 for r in records]
    q3 = [1 if r["assessment"]["q3_consumer"] else 0 for r in records]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(ids))
    w = 0.25
    ax.bar([i - w for i in x], q1, w, label="Q1 KPI anchor", color="#4c72b0")
    ax.bar(x, q2, w, label="Q2 machine-accept", color="#dd8452")
    ax.bar([i + w for i in x], q3, w, label="Q3 consumer", color="#55a868")

    ax.set_xticks(list(x))
    ax.set_xticklabels(ids, rotation=20, ha="right", fontsize=8)
    ax.set_ylim(-0.1, 1.2)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["no", "yes"])
    ax.set_ylabel("hit (1=yes)")
    ax.set_title("NOT_SUPPORTED closure protocol - three-question assessment")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    # 标注判定
    for i, r in enumerate(records):
        ax.text(i, 1.08, r["decision"], ha="center", fontsize=7,
                color="#c44e52" if r["decision"] == "abandoned" else "#4c72b0")

    out = OUT_DIR / "fig1_assessment_matrix.png"
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def fig2_decision_distribution(data: dict) -> Path:
    """判定分布：abandoned / recoverable 计数 + 理由码分布。"""
    records = data["records"]
    decisions = {}
    reason_codes = {}
    for r in records:
        decisions[r["decision"]] = decisions.get(r["decision"], 0) + 1
        reason_codes[r["reason_code"]] = reason_codes.get(r["reason_code"], 0) + 1

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4))
    # 左：判定分布
    d_labels = list(decisions.keys())
    d_vals = [decisions[k] for k in d_labels]
    ax1.bar(d_labels, d_vals, color=["#c44e52" if k == "abandoned" else "#4c72b0" for k in d_labels])
    ax1.set_title("Decision distribution")
    ax1.set_ylabel("entries")
    for i, v in enumerate(d_vals):
        ax1.text(i, v + 0.05, str(v), ha="center", fontsize=10)
    # 右：理由码分布
    rc_labels = list(reason_codes.keys())
    rc_vals = [reason_codes[k] for k in rc_labels]
    ax2.barh(rc_labels, rc_vals, color="#55a868")
    ax2.set_title("Reason-code distribution")
    ax2.set_xlabel("entries")
    for i, v in enumerate(rc_vals):
        ax2.text(v + 0.05, i, str(v), va="center", fontsize=10)

    out = OUT_DIR / "fig2_decision_distribution.png"
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def main() -> int:
    data = _load()
    f1 = fig1_assessment_matrix(data)
    f2 = fig2_decision_distribution(data)
    print(f"fig1 -> {f1}")
    print(f"fig2 -> {f2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
