"""verifiability_lint — pre-dispatch gate: is this task sheet's criterion machine-computable?

Zero domain semantics: the engine only applies ordered regex/keyword predicates from an
external JSON rule set (config/verifiability_lint/rules.v1.json). No domain terms, no
scattered constants in code. The five elements (五要素) that make a criterion computable:

  numerical_threshold  数值阈值
  reference_anchor     参照锚类型
  time_resource        运行时限与资源
  negative_control     负控或判别力检验
  fail_closed          缺数据 fail-closed 规则

Admission verdict is three-tier: pass / warn / block (thresholds externalized).
"""
from __future__ import annotations

from .config import load_rules, default_config_path
from .detector import detect, missing_elements
from .admission import admit, verdict_from_missing

__all__ = [
    "load_rules", "default_config_path",
    "detect", "missing_elements",
    "admit", "verdict_from_missing",
]
