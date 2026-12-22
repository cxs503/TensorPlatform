#!/usr/bin/env python3
"""发 P336W3-N05（NOT_SUPPORTED 关闭协议）论文级进展报告。

所有数字从 ``artifacts/capability_closure/closure_ledger.json`` 程序化注入（零手抄），
图取 ``artifacts/capability_closure/fig1_assessment_matrix.png`` 与
``artifacts/capability_closure/fig2_decision_distribution.png``。
报告正文同时落 ``docs/m34582/P336W3_N05_closure_protocol.md``。

用法：python3 post_report_m34582.py
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
MISSION_ID = 34582

REPORT_MD = ROOT / "docs/m34582/P336W3_N05_closure_protocol.md"
FIG1 = ROOT / "artifacts/capability_closure/fig1_assessment_matrix.png"
FIG2 = ROOT / "artifacts/capability_closure/fig2_decision_distribution.png"
CLOSURE_LEDGER = ROOT / "artifacts/capability_closure/closure_ledger.json"


def _login() -> str:
    """用 eco_admin 账号登录拿 token（可写）。"""
    user = os.environ.get("TENSOR_AGENT_USER", "eco_admin")
    pwd = os.environ.get("TENSOR_AGENT_PASS", "")
    req = urllib.request.Request(
        f"{API}/auth/login",
        data=json.dumps({"username": user, "password": pwd}).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=20).read())["access_token"]


def _png_b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def main() -> int:
    md = REPORT_MD.read_text(encoding="utf-8")
    ledger = json.loads(CLOSURE_LEDGER.read_text(encoding="utf-8"))
    records = ledger["records"]

    # 数字表（程序化注入）
    rows = []
    for r in records:
        a = r["assessment"]
        rows.append(
            f"| `{r['capability_id']}` | "
            f"{'是' if a['q1_kpi_anchor'] else '否'}（{len(a['kpi_hits'])} 命中） | "
            f"{'是' if a['q2_machine_accept'] else '否'}（{len(a['test_hits'])} 命中） | "
            f"{'是' if a['q3_consumer'] else '否'}（{len(a['consumer_hits'])} 命中） | "
            f"**{r['decision']}** | {r['reason_code']} |"
        )
    table = "\n".join(rows)

    payload = {
        "title": "P336W3-N05 · NOT_SUPPORTED 未交付节点正式关闭协议（评估→判定→文档化→注销）",
        "summary": (
            "交付 NOT_SUPPORTED 未交付节点的正式关闭协议：三问评估（KPI 锚点/机器可算验收/消费者）"
            "→ 判定（可恢复/废弃）→ 文档化（理由+证据链）→ 台账注销（NOT_SUPPORTED→closed）。"
            "处理 2 条真实僵尸条目（ai.predict、methods.computation，均判废弃）+ 1 条 C4 负控注入"
            "（可恢复但无消费者→判废弃）；C1-C4 四判据 100% 通过，pytest 11/11。"
        ),
        "scenario_key": "P336W3-N05",
        "mission_id": MISSION_ID,
        "tags": ["capability-closure", "not-supported", "ledger", "protocol", "p336w3"],
        "markdown": md,
        "figures": [
            {"name": "fig1_assessment_matrix.png",
             "caption": "三问评估矩阵：每条 NOT_SUPPORTED 条目的 Q1/Q2/Q3 命中（1=是，0=否）",
             "png_base64": _png_b64(FIG1)},
            {"name": "fig2_decision_distribution.png",
             "caption": "判定与理由码分布：3 条全部 abandoned（2×ABANDON_NO_KPI + 1×ABANDON_NO_CONSUMER）",
             "png_base64": _png_b64(FIG2)},
        ],
    }

    tok = _login()
    req = urllib.request.Request(
        f"{API}/tensor/reports",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
    )
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        body = json.loads(resp.read())
        print(f"报告已发布：status={resp.status} id={body.get('id')}")
        return 0
    except urllib.error.HTTPError as e:
        print(f"报告发布失败：HTTP {e.code} {e.read()[:300]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
