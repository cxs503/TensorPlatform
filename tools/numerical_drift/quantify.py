"""数值漂移量化：误差范数 / 分布差异 / 关键量偏差。

三类量化方法（预声明，可调）：

1. **误差范数**（``scalar``/``profile`` 上的相对误差）：
   - ``l1_rel``：``mean(|obs-base|) / max(mean(|base|), abs_floor)``
   - ``l2_rel``：``||obs-base||_2 / max(||base||_2, abs_floor)``
   - ``linf_rel``：``max(|obs-base|) / max(max(|base|), abs_floor)``

2. **分布差异**（``distribution``，衡量剖面形状变化，与范数互补）：
   - ``ks``：Kolmogorov-Smirnov 统计量 ``max(|CDF_obs - CDF_base|)``（0..1）
   - ``wasserstein``：一维 Wasserstein 距离（排序后逐点平均绝对差），
     以 ``max(mean(|base|), abs_floor)`` 归一化

3. **关键量偏差**（``key_quantity``，对剖面提取关键标量）：
   - ``peak``：``|max(obs)-max(base)| / max(|max(base)|, abs_floor)``
   - ``mean``：``|mean(obs)-mean(base)| / max(|mean(base)|, abs_floor)``
   - ``integral``：``|sum(obs)-sum(base)| / max(|sum(base)-sum(base)|, abs_floor)``
     （积分用 ``|sum(base)|`` 作尺度；零积分剖面用 ``abs_floor`` 保护）

所有方法对非有限输入返回 ``None``（不可验证），绝不静默产出 NaN。
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from .model import is_finite

# 方法注册表：方法名 → (kind, 是否适用于标量)
SCALAR_METHODS = ("l1_rel",)
PROFILE_METHODS = ("l2_rel", "linf_rel", "ks", "wasserstein", "peak", "mean", "integral")
ALL_METHODS = SCALAR_METHODS + PROFILE_METHODS


def _safe_scale(base_abs: float, abs_floor: float) -> float:
    """零点保护：基线绝对值小于 abs_floor 时用 abs_floor 作尺度（禁止静默除零）。"""
    return max(base_abs, abs_floor)


def l1_rel(base: float, obs: float, abs_floor: float = 1e-12) -> Optional[float]:
    """标量相对误差：``|obs-base| / max(|base|, abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)):
        return None
    return abs(obs - base) / _safe_scale(abs(base), abs_floor)


def l2_rel(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """剖面 L2 相对误差：``||obs-base||_2 / max(||base||_2, abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) != len(obs):
        return None
    if len(base) == 0:
        return None
    diff = [o - b for b, o in zip(base, obs)]
    num = math.sqrt(sum(d * d for d in diff))
    den = math.sqrt(sum(b * b for b in base))
    return num / _safe_scale(den, abs_floor)


def linf_rel(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """剖面 Linf 相对误差：``max(|obs-base|) / max(max(|base|), abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) != len(obs):
        return None
    if len(base) == 0:
        return None
    num = max(abs(o - b) for b, o in zip(base, obs))
    den = max(abs(b) for b in base)
    return num / _safe_scale(den, abs_floor)


def _cdf(values: Sequence[float]) -> List[float]:
    """经验 CDF（升序排序后逐点累积概率）。"""
    n = len(values)
    if n == 0:
        return []
    s = sorted(values)
    return [float(i + 1) / n for i in range(n)]


def ks_stat(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """Kolmogorov-Smirnov 统计量：``max(|CDF_obs - CDF_base|)``（0..1）。

    对两个经验分布做逐点最大差；长度不同时在较密分布上插值对齐。
    ``abs_floor`` 为兼容统一调用签名而保留（KS 是 0..1 统计量，不参与归一化）。
    """
    if not (is_finite(base) and is_finite(obs)) or len(base) == 0 or len(obs) == 0:
        return None
    cdf_b = _cdf(base)
    cdf_o = _cdf(obs)
    # 在合并排序点上比较两个 CDF（标准 KS 两样本口径）
    points = sorted(set(base) | set(obs))
    max_d = 0.0
    for p in points:
        fb = sum(1 for b in base if b <= p) / len(base)
        fo = sum(1 for o in obs if o <= p) / len(obs)
        max_d = max(max_d, abs(fo - fb))
    return max_d


def wasserstein_1d(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """一维 Wasserstein 距离（归一化）：排序后逐点平均绝对差 / 尺度。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) == 0 or len(obs) == 0:
        return None
    sb = sorted(base)
    so = sorted(obs)
    n = min(len(sb), len(so))
    if n == 0:
        return None
    # 对齐到公共长度（截断到较短者，避免长度差异主导）
    mean_abs = sum(abs(a - b) for a, b in zip(sb[:n], so[:n])) / n
    scale = _safe_scale(sum(abs(b) for b in sb) / len(sb), abs_floor)
    return mean_abs / scale


def peak_dev(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """关键量·峰值偏差：``|max(obs)-max(base)| / max(|max(base)|, abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) == 0 or len(obs) == 0:
        return None
    return abs(max(obs) - max(base)) / _safe_scale(abs(max(base)), abs_floor)


def mean_dev(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """关键量·均值偏差：``|mean(obs)-mean(base)| / max(|mean(base)|, abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) == 0 or len(obs) == 0:
        return None
    mb = sum(base) / len(base)
    mo = sum(obs) / len(obs)
    return abs(mo - mb) / _safe_scale(abs(mb), abs_floor)


def integral_dev(base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12) -> Optional[float]:
    """关键量·积分偏差：``|sum(obs)-sum(base)| / max(|sum(base)|, abs_floor)``。"""
    if not (is_finite(base) and is_finite(obs)) or len(base) == 0 or len(obs) == 0:
        return None
    sb = sum(base)
    so = sum(obs)
    return abs(so - sb) / _safe_scale(abs(sb), abs_floor)


# 方法 → 实现函数映射
_PROFILE_FUNCS = {
    "l2_rel": l2_rel,
    "linf_rel": linf_rel,
    "ks": ks_stat,
    "wasserstein": wasserstein_1d,
    "peak": peak_dev,
    "mean": mean_dev,
    "integral": integral_dev,
}


def quantify_scalar(base: float, obs: float, abs_floor: float = 1e-12) -> Dict[str, Optional[float]]:
    """标量指标的全部漂移量化（当前仅 l1_rel，可扩展）。"""
    return {"l1_rel": l1_rel(base, obs, abs_floor)}


def quantify_profile(
    base: Sequence[float], obs: Sequence[float], abs_floor: float = 1e-12,
    methods: Sequence[str] = PROFILE_METHODS,
) -> Dict[str, Optional[float]]:
    """剖面值的全部漂移量化（误差范数 + 分布差异 + 关键量偏差）。"""
    out: Dict[str, Optional[float]] = {}
    for m in methods:
        if m in _PROFILE_FUNCS:
            out[m] = _PROFILE_FUNCS[m](base, obs, abs_floor)
    return out


def summarize_drift(values: Dict[str, Optional[float]]) -> Dict[str, float]:
    """把可用的漂移量汇总为 {方法名: 值}（丢弃 None/非有限）。"""
    return {k: v for k, v in values.items() if v is not None and is_finite(v)}
