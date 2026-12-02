#!/usr/bin/env python3
"""发布 m29250（记忆回路最小回路 E2E 返修轮1）报告到 tensor_reports（正文 + 1 图内嵌）。"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
USER = os.environ.get("TENSOR_AGENT_USER", "eco_admin")
PASS = os.environ.get("TENSOR_AGENT_PASS", "")
MD = ROOT / "docs" / "m29250" / "memory_loop_e2e_report.md"
FIG = ROOT / "docs" / "m29250" / "memory_loop_timeline.png"


def main() -> int:
    token = json.loads(urllib.request.urlopen(
        urllib.request.Request(
            f"{API}/auth/login",
            data=json.dumps({"username": USER, "password": PASS}).encode(),
            headers={"Content-Type": "application/json"}),
        timeout=15).read())["access_token"]

    md = MD.read_text(encoding="utf-8")
    figures = []
    if FIG.exists():
        figures.append({"name": FIG.name,
                        "caption": ("记忆回路四环时间线（真实教训 negk:loop:28940，2026-12-02 UTC）："
                                    "教训产生→首次注入 68m56s，→最早引用 3h57m33s；"
                                    "数据=独立 SQL 复算值"),
                        "png_base64": base64.b64encode(FIG.read_bytes()).decode()})

    body = {
        "title": "记忆回路最小回路 E2E（m29250 返修轮1）：真实流量四环 SQL 时间线 + 三处接线缺陷修复",
        "summary": (
            "记忆回路四环（写入/注入/命中/下游）在真实流量上跑通并留可复算证据：失败单 m28940 → "
            "教训 negk:loop:28940（单完结后 143ms 入账）→ 26 条注入行（首注入 m28999 创建后 1s）→ "
            "cited_count=17、hit_rate=0.64 → used_in_step 记录。回路时延 4135.7 秒（68m56s）；"
            "当日覆盖率 322/370=0.8703。修复 3 处接线缺陷 + 1 处 reason 链优先级 bug，新增 3 个回归锁测试，"
            "12 passed 1 skipped。关键量 vs 独立 SQL 复算偏差 0.007%（<3%）。补齐原单 m15964 的 L1 缺口："
            "报告已发布 + 工件落 docs 可核存在性。"),
        "scenario_key": "memory-loop-e2e",
        "mission_id": 29250,
        "tags": ["memory-loop", "agent-harness", "negative-lesson", "context-package",
                 "e2e-evidence", "platform-mechanism"],
        "markdown": md,
        "figures": figures,
    }
    req = urllib.request.Request(f"{API}/tensor/reports",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {token}"})
    try:
        out = json.loads(urllib.request.urlopen(req, timeout=60).read())
        print("posted:", json.dumps(out, ensure_ascii=False)[:300])
        print(f"figures embedded: {len(figures)}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print("post failed:", type(exc).__name__, exc, file=sys.stderr)
        if hasattr(exc, "read"):
            print(exc.read().decode()[:500], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
