#!/usr/bin/env python3
"""发布 m28559（证据密度调度自优化）报告到 tensor_reports（正文 + 1 图内嵌）。"""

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
MD = ROOT / "docs" / "m28559" / "evidence_density_scheduler_report.md"
FIG = ROOT / "artifacts" / "evidence_density_scheduler" / "evidence_density_scheduler.png"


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
                        "caption": ("左：动态权重 vs 证据密度（gamma 扫描）；"
                                    "右：自优化重排——t-002 证据补满后让位、t-003 上浮"),
                        "png_base64": base64.b64encode(FIG.read_bytes()).decode()})

    body = {
        "title": "证据密度调度自优化（m28559）：基于证据密度的动态权重分配",
        "summary": (
            "为 TensorPlatform 任务队列新增自优化调度维度：每个任务带证据画像"
            "（count/quality/coverage/need），由纯函数算出证据密度 [0,1]，按 "
            "weight=base*(1-density)^gamma 分配动态权重——低密度（证据不足）任务拉前、"
            "高密度（已充分验证）任务推后，证据积累即自动重排（自优化闭环）。"
            "交付：纯函数服务 + 旗标门控 API（默认关闭，线上派发路径未改）+ 幂等迁移"
            "（104）+ 29 个 pytest 单测全绿；demo 程序化注入：零证据任务 density=0.0000/"
            "weight=1.0000/rank=1，全证据任务 density=1.0000/weight=0.0000/rank=4，"
            "t-002 证据补满后 rank 2→3、t-003 上浮 3→2。关键量对照机制自身解析规格"
            "相对误差全部 0（<3% 达标）；无外部物理基准已显式声明。"),
        "scenario_key": "evidence-density-scheduler",
        "mission_id": 28559,
        "tags": ["evidence-density", "task-scheduling", "self-optimization",
                 "dynamic-weight", "platform-mechanism"],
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
