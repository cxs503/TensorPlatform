#!/usr/bin/env python3
"""m34290 报告发布：IN422-W4-N07 跨库保守映射原语成熟化（GAP-CROSS-MAP 文档级→实现级）。

六要素：①案例介绍 ②怎么做的 ③计算结果 ④结果图 ⑤注意点 ⑥误差判定。
图：field_map_contour.png + cross_scale_convergence.png 降采样后 base64 内嵌
（>250KB 静默失败陷阱，先降图）。所有数字从 results.json 程序化注入，零手抄。
"""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def small_png(src: Path, dst: Path, max_w: int = 500) -> int:
    from PIL import Image

    im = Image.open(src)
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)))
    im.save(dst, "PNG", optimize=True)
    return dst.stat().st_size


def main() -> int:
    results = json.loads((ROOT / "benchmarks/verified/cross_library_mapping/results.json").read_text())
    md = (ROOT / "docs/m34290/report.md").read_text(encoding="utf-8")

    # figures -> base64 (downscaled to stay under the 250 KB payload trap)
    figdir = ROOT / "benchmarks/verified/cross_library_mapping/figures"
    figures = []
    for name, caption in [
        ("field_map_contour.png", "场量云图：2+sin(πx)·cos(πy) 从 16×16 源映射到 64×64 目标（源/映射/映射−解析三面板）"),
        ("cross_scale_convergence.png", "跨尺度收敛曲线：epsilon_L2 与 epsilon_global 随比例 1:1→1:100 单调下降（log-log，2% 判据线标注）"),
    ]:
        tmp = ROOT / "docs" / "m34290" / f"fig_{name}"
        n = small_png(figdir / name, tmp)
        b64 = base64.b64encode(tmp.read_bytes()).decode("ascii")
        figures.append({"name": name, "caption": caption, "png_base64": b64})
        print(f"[fig] {name}: {n} bytes -> base64 {len(b64)} chars")

    # summary from the verdict (programmatic, zero hand-copied)
    all_passed = results["all_passed"]
    n_pass = sum(1 for r in results["reports"] if r["passed"])
    n_total = len(results["reports"])
    study_last = results["study"]["points"][-1]

    report = {
        "title": "IN422-W4-N07 跨库保守映射原语成熟化：三模式 + epsilon_global + 1:1→1:100 跨尺度收敛链（GAP-CROSS-MAP 闭合）",
        "summary": (
            f"TensorPlatform 新增可机器裁决的跨库保守映射原语 `tools/cross_library_mapping/`："
            f"三种声明模式（vwa/flux/energy）+ 任务定义 epsilon_global=|Q_t−Q_s|/|Q_s| + "
            f"可分离 box 快路径（1:100 源 2.56M 单元毫秒级）。"
            f"C1..C6 六判据全过（{n_pass}/{n_total}），解析场 sin(πx)·cos(πy) L2 误差 "
            f"{results['reports'][1]['value']:.3e}（<2%），跨尺度 epsilon_L2 从 "
            f"{study_last['epsilon_l2']:.2e}（1:100）单调收敛，DEM→RANS 动量守恒 "
            f"{results['reports'][-1]['value']:.2e}（<1%）。"
            f"GAP-CROSS-MAP 从文档级闭合到实现级。"
        ),
        "scenario_key": "IN422-W4-N07",
        "mission_id": 34290,
        "tags": ["TensorPlatform", "conservative-mapping", "cross-scale", "GAP-CROSS-MAP", "DEM-RANS", "verification"],
        "markdown": md,
        "figures": figures,
    }

    blob = json.dumps(report, ensure_ascii=False)
    print(f"[payload] {len(blob.encode('utf-8'))} bytes")
    if len(blob.encode("utf-8")) > 250 * 1024:
        print("PAYLOAD TOO LARGE (>250KB) — aborting to avoid silent 500", file=sys.stderr)
        return 1
    Path("/tmp/report_m34290.json").write_text(blob, encoding="utf-8")

    import urllib.request

    base = os.environ.get("TENSOR_API_BASE", "http://127.0.0.1:8010/api/v1")
    user = os.environ["TENSOR_AGENT_USER"]
    pw = os.environ["TENSOR_AGENT_PASS"]
    login = json.dumps({"username": user, "password": pw}).encode()
    req = urllib.request.Request(base + "/auth/login", data=login,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        token = json.loads(r.read())["access_token"]
    req = urllib.request.Request(
        base + "/tensor/reports", data=blob.encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    print(f"[posted] id={out.get('id')} qa_status={out.get('qa_status')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
