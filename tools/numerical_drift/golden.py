"""黄金基线装载：把标准基准结果工件（N01/N02/N03 验证梯产物）装载为 GoldenCase。

标准基准结果格式（与 ``benchmarks/verified/*/results.json`` 及
``benchmarks/TP-*/results.json`` 同构）：

.. code-block:: json

    {
      "case_id": "<case>",
      "metrics": {"<metric>": <value>},          // 标量指标（如 peak_velocity_u_max）
      "profiles": {"<profile>": [<v0>, <v1>, ...]},  // 剖面（如 profile.csv 的列）
      "meta": {"source": "...", "generated_at": "..."}
    }

本模块提供两种装载入口：

1. ``load_golden_dir(dir)``：扫描目录下 ``golden.json`` / ``baseline.json`` /
   ``results.json``，按 ``case_id`` 聚合为 ``{case_id: GoldenCase}``；
2. ``load_golden_file(path)``：单文件装载（支持上述任一文件名）。

**零领域语义**：本模块不解析任何物理量名/单位；``metrics``/``profiles`` 的
key 原样透传，由调用方的规则集决定哪些被监控。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from .model import GoldenCase, is_finite

# 可识别的黄金基线文件名（按优先级）
_GOLDEN_FILENAMES = ("golden.json", "baseline.json", "results.json")


class GoldenError(Exception):
    """黄金基线装载失败。"""


def _parse_case(raw: Dict) -> GoldenCase:
    case_id = raw.get("case_id")
    if not isinstance(case_id, str) or not case_id:
        raise GoldenError("golden case must have a non-empty case_id")
    metrics = raw.get("metrics", {})
    profiles = raw.get("profiles", {})
    if not isinstance(metrics, dict):
        raise GoldenError(f"case[{case_id}].metrics must be a dict")
    if not isinstance(profiles, dict):
        raise GoldenError(f"case[{case_id}].profiles must be a dict")
    # 数值有限性校验（拒绝 NaN/inf 进基线）
    for name, v in metrics.items():
        if not is_finite(v):
            raise GoldenError(f"case[{case_id}].metrics[{name}] is not finite")
    for name, arr in profiles.items():
        if not isinstance(arr, list) or not is_finite(arr):
            raise GoldenError(f"case[{case_id}].profiles[{name}] is not a finite list")
    return GoldenCase(
        case_id=case_id,
        metrics={k: float(v) for k, v in metrics.items()},
        profiles={k: [float(x) for x in v] for k, v in profiles.items()},
        meta=dict(raw.get("meta", {})),
    )


def load_golden_file(path: Path | str) -> Dict[str, GoldenCase]:
    """单文件装载：文件内可以是单个 case 或 ``{cases: [...]}`` 列表。"""
    p = Path(path)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GoldenError(f"cannot load golden from {p}: {exc}") from exc

    if isinstance(raw, dict) and "cases" in raw and isinstance(raw["cases"], list):
        return {c.case_id: c for c in (_parse_case(x) for x in raw["cases"])}
    if isinstance(raw, dict) and "case_id" in raw:
        c = _parse_case(raw)
        return {c.case_id: c}
    if isinstance(raw, dict) and all(
        isinstance(v, dict) and "metrics" in v for v in raw.values()
    ):
        # dict-of-cases：{case_id: {metrics, ...}}（注入工件同构）
        return {cid: _parse_case({**v, "case_id": cid}) for cid, v in raw.items()}
    if isinstance(raw, list):
        return {c.case_id: c for c in (_parse_case(x) for x in raw)}
    raise GoldenError(f"unrecognized golden format in {p}")


def load_golden_dir(dir_path: Path | str) -> Dict[str, GoldenCase]:
    """扫描目录：按优先级取每个子目录/文件里的黄金基线，聚合为 case 映射。"""
    d = Path(dir_path)
    if not d.is_dir():
        raise GoldenError(f"not a directory: {d}")
    out: Dict[str, GoldenCase] = {}
    # 直接文件
    for fname in _GOLDEN_FILENAMES:
        f = d / fname
        if f.is_file():
            out.update(load_golden_file(f))
    # 子目录（每个子目录一个 case 包）
    for sub in sorted(d.iterdir()):
        if sub.is_dir():
            for fname in _GOLDEN_FILENAMES:
                f = sub / fname
                if f.is_file():
                    out.update(load_golden_file(f))
                    break
    if not out:
        raise GoldenError(f"no golden baseline found under {d}")
    return out


def _extract_metrics_from_criteria(criteria: object) -> Dict[str, float]:
    """从验证梯 ``criteria``/``reports`` 工件提取 ``{metric: value}``。

    兼容两种真实工件形态（``benchmarks/verified/*/results.json``）：

    - ``criteria`` 为 dict：``{B1: {criterion, metric, value, ...}}``；
    - ``reports``/``criteria`` 为 list：``[{criterion, metric, value, ...}]``。

    只提取 ``value`` 为有限数的条目；``metric`` 缺失时用条目 key 兜底。
    """
    metrics: Dict[str, float] = {}

    def _flatten_measured(measured: object, prefix: str) -> None:
        """把 ``measured`` 里的有限标量展平为 ``{prefix.leaf: value}``（真实工件形态）。"""
        if isinstance(measured, dict):
            for k, v in measured.items():
                _flatten_measured(v, f"{prefix}.{k}" if prefix else str(k))
        elif isinstance(measured, (int, float)) and is_finite(measured):
            metrics[prefix] = float(measured)

    if isinstance(criteria, dict):
        for key, item in criteria.items():
            if not isinstance(item, dict):
                continue
            val = item.get("value")
            name = item.get("metric", key)
            if isinstance(val, (int, float)) and is_finite(val):
                metrics[str(name)] = float(val)
            elif "measured" in item:
                # 真实工件（如 platform_survival）：measured 为 dict，展平有限标量
                _flatten_measured(item["measured"], str(name))
    elif isinstance(criteria, list):
        for item in criteria:
            if not isinstance(item, dict):
                continue
            val = item.get("value")
            name = item.get("metric")
            if isinstance(val, (int, float)) and is_finite(val) and name:
                metrics[str(name)] = float(val)
            elif "measured" in item and name:
                _flatten_measured(item["measured"], str(name))
    return metrics


def load_verified_results(path: Path | str) -> Dict[str, GoldenCase]:
    """装载验证梯黄金数据（``benchmarks/verified/*/results.json`` 真实工件）。

    与 ``load_golden_file`` 不同：本入口面向**验证梯产物**（N01/N02/N03 节点
    的 ``results.json``），其结构为 ``{case_id|node|benchmark, criteria|reports}``。
    本函数把 ``criteria``/``reports`` 里的 ``{metric: value}`` 提取为 ``metrics``，
    用 ``case_id``（缺省 ``node``/``benchmark``/``mission_id``）作案例标识，
    返回 ``{case_id: GoldenCase}``——即「用验证梯黄金数据作数值漂移门基线」。

    **零领域语义**：本函数不解析任何物理量名；``metric`` 名原样透传，
    是否被监控由调用方的规则集决定。
    """
    p = Path(path)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GoldenError(f"cannot load verified results from {p}: {exc}") from exc
    if not isinstance(raw, dict):
        raise GoldenError(f"verified results must be a JSON object: {p}")

    case_id = (
        raw.get("case_id") or raw.get("node") or raw.get("benchmark")
        or raw.get("mission_id") or raw.get("mission")
    )
    if not isinstance(case_id, str) or not case_id:
        raise GoldenError(f"verified results has no case_id/node/benchmark: {p}")

    criteria = raw.get("criteria", raw.get("reports", {}))
    metrics = _extract_metrics_from_criteria(criteria)
    if not metrics:
        raise GoldenError(f"verified results has no extractable metrics: {p}")

    return {
        case_id: GoldenCase(
            case_id=case_id,
            metrics=metrics,
            meta={
                "source": str(p),
                "generated_at": raw.get("generated_at", ""),
                "node": raw.get("node", ""),
                "environment": raw.get("environment", {}),
            },
        )
    }
