#!/usr/bin/env python3
"""Generate report.json for submission."""

import base64
import json
from pathlib import Path

ROOT = Path.cwd()
FIGURES_DIR = ROOT / "artifacts" / "conflict_arbiter" / "figures"
REPORT_MD = ROOT / "docs" / "conflict_arbiter_report.md"

figures = []
for p in sorted(FIGURES_DIR.glob("*.png")):
    with open(p, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    figures.append({
        "name": p.stem,
        "caption": p.stem.replace("_", " ").title(),
        "png_base64": b64,
    })

with open(REPORT_MD) as f:
    md = f.read()

report = {
    "title": "跨节点同量多值冲突仲裁器成熟化",
    "summary": "实现平台级冲突仲裁器：从 markdown/JSON 提取量值记录，SI 归一化+YAML 词表映射口径，分级矛盾/疑似/口径差异，输出账本与仲裁建议。合成基准 100% 准确，真实数据扫描 11915 记录/1197 冲突。",
    "scenario_key": "p128w2b-n01-conflict-arbiter",
    "mission_id": 34596,
    "tags": ["conflict_arbiter", "unit_normalization", "cross_node_reconciliation", "maturity"],
    "markdown": md,
    "figures": figures,
}

with open("/tmp/report.json", "w") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print("Report JSON written to /tmp/report.json")
