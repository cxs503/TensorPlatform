"""回归判定：漂移量 vs 预注册容差 → 回归（red）/ 放行（green）/ 不可验证（yellow）。

判定口径（预声明，可调）：

- 对每个被监控的指标/剖面，计算全部漂移量化方法（误差范数/分布差异/关键量偏差）。
- **任一**漂移量 > 该目标预注册容差 → **red**（回归，阻断合并）。
- 全部漂移量 ≤ 容差 → **green**（放行）。
- 缺数/非有限值/剖面长度不匹配 → **yellow**（不可验证，不能当绿放行）。
- 黄金基线缺失 → ``no_baseline``（首跑标定，不产生告警）。

容差来源：``DriftRule.tolerance``（按目标名）或 ``DriftRule.default_tol``。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from . import quantify
from .model import (
    GREEN,
    NO_BASELINE,
    RED,
    YELLOW,
    DriftMetric,
    DriftRule,
    DriftVerdict,
    GoldenCase,
    ObservedCase,
    is_finite,
)


def _check_scalar(
    rule: DriftRule, target: str, base: float, obs: float,
) -> List[DriftMetric]:
    """标量指标：l1_rel vs 容差。"""
    tol = rule.tol_for_method("l1_rel", target)
    q = quantify.quantify_scalar(base, obs, rule.abs_floor)
    metrics: List[DriftMetric] = []
    for name, value in q.items():
        if value is None or not is_finite(value):
            metrics.append(DriftMetric(
                name=name, kind="scalar", target=target,
                baseline=base, observed=obs, value=float("nan"),
                threshold=tol, status="unverifiable",
            ))
            continue
        status = "red" if value > tol else "ok"
        metrics.append(DriftMetric(
            name=name, kind="scalar", target=target,
            baseline=base, observed=obs, value=value,
            threshold=tol, status=status,
        ))
    return metrics


def _check_profile(
    rule: DriftRule, target: str, base: Sequence[float], obs: Sequence[float],
) -> List[DriftMetric]:
    """剖面：误差范数 + 分布差异 + 关键量偏差，各自 vs 容差。"""
    tol = rule.tol_for(target)
    if len(base) != len(obs):
        # 长度不匹配 → 不可验证（不能静默对齐掩盖结构变化）
        return [DriftMetric(
            name="length_mismatch", kind="profile", target=target,
            baseline=float(len(base)), observed=float(len(obs)),
            value=float("nan"), threshold=tol, status="unverifiable",
        )]
    q = quantify.quantify_profile(base, obs, rule.abs_floor)
    metrics: List[DriftMetric] = []
    for name, value in q.items():
        # 方法级容差（如 ks 用独立阈值）
        mtol = rule.tol_for_method(name, target)
        if value is None or not is_finite(value):
            metrics.append(DriftMetric(
                name=name, kind="profile", target=target,
                baseline=float("nan"), observed=float("NaN"), value=float("nan"),
                threshold=mtol, status="unverifiable",
            ))
            continue
        status = "red" if value > mtol else "ok"
        metrics.append(DriftMetric(
            name=name, kind="profile", target=target,
            baseline=float("NaN"), observed=float("nan"), value=value,
            threshold=mtol, status=status,
        ))
    return metrics


def evaluate_case(
    rule: DriftRule,
    golden: Optional[GoldenCase],
    observed: Optional[ObservedCase],
) -> DriftVerdict:
    """对一个案例做回归判定。"""
    if golden is None:
        return DriftVerdict(case_id=rule.case_id, status=NO_BASELINE,
                            reasons=["no golden baseline (first-run calibration)"])
    if observed is None:
        return DriftVerdict(case_id=rule.case_id, status=YELLOW,
                            reasons=["observed result missing"])

    metrics: List[DriftMetric] = []
    drifted: List[str] = []
    unverifiable = False

    # 标量指标
    for target in rule.metrics:
        if target not in golden.metrics:
            unverifiable = True
            metrics.append(DriftMetric(
                name="missing_baseline", kind="scalar", target=target,
                baseline=float("nan"), observed=float("nan"), value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        if target not in observed.metrics:
            unverifiable = True
            metrics.append(DriftMetric(
                name="missing_observed", kind="scalar", target=target,
                baseline=golden.metrics[target], observed=float("nan"), value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        base_v = golden.metrics[target]
        obs_v = observed.metrics[target]
        if not (is_finite(base_v) and is_finite(obs_v)):
            unverifiable = True
            metrics.append(DriftMetric(
                name="non_finite", kind="scalar", target=target,
                baseline=base_v, observed=obs_v, value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        for m in _check_scalar(rule, target, base_v, obs_v):
            metrics.append(m)
            if m.status == "red":
                drifted.append(f"{target}:{m.name}")
            elif m.status == "unverifiable":
                unverifiable = True

    # 剖面
    for target in rule.profiles:
        if target not in golden.profiles:
            unverifiable = True
            metrics.append(DriftMetric(
                name="missing_baseline", kind="profile", target=target,
                baseline=float("nan"), observed=float("nan"), value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        if target not in observed.profiles:
            unverifiable = True
            metrics.append(DriftMetric(
                name="missing_observed", kind="profile", target=target,
                baseline=float("nan"), observed=float("nan"), value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        base_p = golden.profiles[target]
        obs_p = observed.profiles[target]
        if not (is_finite(base_p) and is_finite(obs_p)):
            unverifiable = True
            metrics.append(DriftMetric(
                name="non_finite", kind="profile", target=target,
                baseline=float("nan"), observed=float("nan"), value=float("nan"),
                threshold=rule.tol_for(target), status="unverifiable",
            ))
            continue
        for m in _check_profile(rule, target, base_p, obs_p):
            metrics.append(m)
            if m.status == "red":
                drifted.append(f"{target}:{m.name}")
            elif m.status == "unverifiable":
                unverifiable = True

    if drifted:
        status = RED
        reasons = [f"drift exceeds pre-registered tolerance: {', '.join(drifted)}"]
    elif unverifiable:
        status = YELLOW
        reasons = ["unverifiable: missing/non-finite data cannot be treated as green"]
    else:
        status = GREEN
        reasons = ["all drift metrics within pre-registered tolerance"]

    return DriftVerdict(
        case_id=rule.case_id, status=status,
        drifted=drifted, metrics=metrics, reasons=reasons,
    )


def evaluate_bundle(
    rules: Sequence[DriftRule],
    golden: Dict[str, GoldenCase],
    observed: Dict[str, ObservedCase],
) -> List[DriftVerdict]:
    """对一组规则做批量判定。"""
    return [evaluate_case(r, golden.get(r.case_id), observed.get(r.case_id)) for r in rules]
