"""检测报告：JSON 落盘 + sha256 pin（C5 判据）。

报告 pin 契约（与平台证据链同口径）：

- ``report_sha256``：对报告**规范化 JSON**（key 排序、紧凑分隔）做 sha256；
- ``inputs_sha256``：对输入工件（黄金基线 / 观测结果 / 规则集）各自做 sha256，
  记录在报告内，供审计方独立复算；
- **幂等**：同输入（同基线/同观测/同规则）两次生成 → 报告内容一致 →
  ``report_sha256`` 一致（C5 的「同输入两次运行 sha256 一致」负控）。

报告只写 ``artifacts/`` 或调用方指定路径；不写工作树源码。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from .model import DriftReport, sha256_json


def build_report(
    verdicts,
    golden: Dict[str, Any],
    observed: Dict[str, Any],
    rules_raw: Dict[str, Any],
    generated_at: Optional[str] = None,
) -> DriftReport:
    """组装 DriftReport 并计算输入指纹 + 报告自指纹。"""
    report = DriftReport(verdicts=list(verdicts))
    if generated_at:
        report.generated_at = generated_at
    report.inputs_sha256 = {
        "golden": sha256_json(golden),
        "observed": sha256_json(observed),
        "rules": sha256_json(rules_raw),
    }
    # 报告自指纹：先序列化（不含 report_sha256 自身，避免自引用）
    payload = report.as_dict()
    payload["report_sha256"] = ""  # 占位，计算时排除
    report.report_sha256 = sha256_json(payload)
    return report


def write_report(report: DriftReport, path: Path | str) -> Path:
    """把报告写到 JSON 文件（含 report_sha256）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def verify_pin(report: DriftReport) -> bool:
    """复算报告自指纹，验证 pin 一致（篡改 1 字节 → False）。"""
    payload = report.as_dict()
    payload["report_sha256"] = ""
    return sha256_json(payload) == report.report_sha256
