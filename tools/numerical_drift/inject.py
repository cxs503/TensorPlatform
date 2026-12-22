"""漂移注入：20 条人工注入漂移案例 + 20 条非漂移对照（C1 判据的验证夹具）。

设计（预声明，可复现）：

- **黄金基线**：一组合成案例（``synth.case_01`` … ``synth.case_10``），每个案例
  有 2 个标量指标（``m_a``/``m_b``）与 1 个剖面（``p_x``，长度 64）。
  基线值由固定种子（``seed=20261222``）生成，**不依赖随机状态**。
- **漂移案例（20 条）**：每条注入一种可辨识的漂移模式（系统偏置/单指标漂移/
  峰值漂移/分布平移/展宽/收窄/符号翻转/缩放/偏移/趋势/振荡/噪声放大/量化/
  单调平移等），漂移量**明确超过**预注册容差（默认 3%），应被检出为 red。
- **对照案例（20 条）**：每条注入一种「非漂移」扰动（微小扰动/舍入/平台元数据
  差异/变更文件不命中/精确复现等），漂移量**明确低于**容差（<1%），应判 green。

注入产物（``artifacts/numerical_drift/injection/``）：

- ``golden.json``：黄金基线（全部案例）
- ``drift_cases.json``：20 条漂移案例的观测结果（``{case_id, metrics, profiles}``）
- ``control_cases.json``：20 条对照案例的观测结果
- ``manifest.json``：注入清单（每条案例的漂移模式/期望判定/注入参数）

**零领域语义**：全部案例/指标/剖面用 ``synth.*``/``m_*``/``p_*`` 合成名。
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Dict, List, Tuple

from .model import GoldenCase, ObservedCase

SEED = 20261222
N_CASES = 10          # 黄金基线案例数
PROFILE_LEN = 64      # 剖面长度
DEFAULT_TOL = 0.03    # 预注册默认容差（与规则集 defaults 一致）


def _rng() -> random.Random:
    return random.Random(SEED)


def _base_profile(rng: random.Random, case_idx: int) -> List[float]:
    """合成基线剖面：平滑单峰（sin 包络），幅值随案例变化。"""
    amp = 0.5 + 0.1 * case_idx
    return [amp * (0.5 + 0.5 * math.sin(math.pi * i / (len(range(PROFILE_LEN)) - 1)))
            for i in range(PROFILE_LEN)]


def build_golden() -> Dict[str, GoldenCase]:
    """生成黄金基线（10 个合成案例）。"""
    rng = _rng()
    out: Dict[str, GoldenCase] = {}
    for i in range(1, N_CASES + 1):
        cid = f"synth.case_{i:02d}"
        prof = _base_profile(rng, i)
        out[cid] = GoldenCase(
            case_id=cid,
            metrics={
                "m_a": round(sum(prof) / len(prof), 6),          # 均值
                "m_b": round(2.0 * max(prof), 6),                # 2×峰值
            },
            profiles={"p_x": [round(v, 6) for v in prof]},
            meta={"source": "synthetic-golden", "seed": SEED},
        )
    return out


# ---- 漂移模式（每条返回一个「观测结果构造器」） ----

def _drift_bias(g: GoldenCase, pct: float) -> ObservedCase:
    """系统偏置：全部指标与剖面 ×(1+pct)。"""
    return ObservedCase(
        case_id=g.case_id,
        metrics={k: v * (1 + pct) for k, v in g.metrics.items()},
        profiles={"p_x": [v * (1 + pct) for v in g.profiles["p_x"]]},
        meta={"drift_mode": "bias", "pct": pct},
    )


def _drift_single_metric(g: GoldenCase, metric: str, pct: float) -> ObservedCase:
    """单指标漂移：只改一个标量指标。"""
    m = dict(g.metrics)
    m[metric] = m[metric] * (1 + pct)
    return ObservedCase(
        case_id=g.case_id,
        # 注意：单指标漂移时剖面不变，但 m_b 是 2×峰值——若改 m_b 则峰值也变
        metrics=m,
        profiles={"p_x": list(g.profiles["p_x"])},
        meta={"drift_mode": "single_metric", "metric": metric, "pct": pct},
    )


def _drift_peak(g: GoldenCase, pct: float) -> ObservedCase:
    """峰值漂移：剖面峰值放大（其余点按比例微调，保持形状）。"""
    prof = g.profiles["p_x"]
    mx = max(prof)
    new = [v * (1 + pct) if v > 0.8 * mx else v for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "peak", "pct": pct},
    )


def _drift_shift(g: GoldenCase, shift: int) -> ObservedCase:
    """分布平移：剖面整体右移 shift 个位置（首尾补零）。"""
    prof = g.profiles["p_x"]
    new = [0.0] * shift + prof[:-shift]
    return ObservedCase(
        case_id=g.case_id,
        # 平移后均值/峰值都变（m_b 是 2×峰值，峰值不变但位置变——用 m_a 反映）
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "shift", "shift": shift},
    )


def _drift_broaden(g: GoldenCase, factor: float) -> ObservedCase:
    """展宽：剖面方差放大（围绕均值拉伸）。"""
    prof = g.profiles["p_x"]
    mean = sum(prof) / len(prof)
    new = [mean + (v - mean) * factor for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "broaden", "factor": factor},
    )


def _drift_narrow(g: GoldenCase, factor: float) -> ObservedCase:
    """收窄：剖面方差缩小（向均值压缩）。"""
    prof = g.profiles["p_x"]
    mean = sum(prof) / len(prof)
    new = [mean + (v - mean) * factor for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "narrow", "factor": factor},
    )


def _drift_sign_flip(g: GoldenCase) -> ObservedCase:
    """符号翻转：剖面全部取负（m_a 变负，m_b 变负）。"""
    prof = g.profiles["p_x"]
    new = [-v for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        # 注意：m_b 是 2×峰值，峰值取负后 max 是原最小值的绝对值
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "sign_flip"},
    )


def _drift_scale(g: GoldenCase, factor: float) -> ObservedCase:
    """缩放：全部值 ×factor（>1 放大）。"""
    return _drift_bias(g, factor - 1.0)


def _drift_offset(g: GoldenCase, offset: float) -> ObservedCase:
    """绝对偏移：全部值 +offset（相对基线均值约 offset/mean）。"""
    prof = g.profiles["p_x"]
    new = [v + offset for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "offset", "offset": offset},
    )


def _drift_trend(g: GoldenCase, slope: float) -> ObservedCase:
    """线性趋势：剖面叠加线性斜坡（端点变化最大）。"""
    prof = g.profiles["p_x"]
    n = len(prof)
    new = [v + slope * (i / n) for i, v in enumerate(prof)]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "trend", "slope": slope},
    )


def _drift_oscillation(g: GoldenCase, amp: float) -> ObservedCase:
    """振荡叠加：剖面叠加高频正弦（改变分布形状）。"""
    prof = g.profiles["p_x"]
    n = len(prof)
    new = [v + amp * math.sin(8 * math.pi * i / n) for i, v in enumerate(prof)]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_b": 2.0 * max(new), "m_a": sum(new) / len(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "oscillation", "amp": amp},
    )


def _drift_noise_amp(g: GoldenCase, factor: float) -> ObservedCase:
    """噪声放大：叠加 ±factor×基线幅值 的均匀噪声（方差显著增大）。"""
    rng = _rng()
    prof = g.profiles["p_x"]
    amp = max(prof)
    new = [v + rng.uniform(-factor * amp, factor * amp) for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "noise_amp", "factor": factor},
    )


def _drift_quantize(g: GoldenCase, step: float) -> ObservedCase:
    """粗量化：剖面值量化到 step 网格（信息丢失，分布改变）。"""
    prof = g.profiles["p_x"]
    new = [round(v / step) * step for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "quantize", "step": step},
    )


def _drift_monotone(g: GoldenCase, pct: float) -> ObservedCase:
    """单调平移：全部值 +pct×基线均值（整体抬升，均值/积分显著变）。"""
    prof = g.profiles["p_x"]
    mean = sum(prof) / len(prof)
    new = [v + pct * mean for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"drift_mode": "monotone", "pct": pct},
    )


# ---- 非漂移（对照）模式 ----

def _control_noise(g: GoldenCase, pct: float) -> ObservedCase:
    """微小噪声：±pct（<1%）的均匀噪声，全部漂移量在容差内。"""
    rng = _rng()
    prof = g.profiles["p_x"]
    new = [v * (1 + rng.uniform(-pct, pct)) for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": sum(new) / len(new), "m_b": 2.0 * max(new)},
        profiles={"p_x": new},
        meta={"control_mode": "noise", "pct": pct},
    )


def _control_rounding(g: GoldenCase, ndigits: int) -> ObservedCase:
    """舍入：剖面值舍入到 ndigits 位小数（相对误差 < 0.5×10^-ndigits）。"""
    prof = g.profiles["p_x"]
    new = [round(v, ndigits) for v in prof]
    return ObservedCase(
        case_id=g.case_id,
        metrics={"m_a": round(sum(new) / len(new), ndigits), "m_b": round(2.0 * max(new), ndigits)},
        profiles={"p_x": new},
        meta={"control_mode": "rounding", "ndigits": ndigits},
    )


def _control_exact(g: GoldCase) -> ObservedCase:
    """精确复现：观测 = 基线（漂移量 0）。"""
    return ObservedCase(
        case_id=g.case_id,
        metrics=dict(g.metrics),
        profiles={"p_x": list(g.profiles["p_x"])},
        meta={"control_mode": "exact"},
    )


def _control_platform_meta(g: GoldenCase) -> ObservedCase:
    """平台元数据差异：数值不变，仅 meta 不同（不参与判定）。"""
    return ObservedCase(
        case_id=g.case_id,
        metrics=dict(g.metrics),
        profiles={"p_x": list(g.profiles["p_x"])},
        meta={"control_mode": "platform_meta", "machine": "different-node"},
    )


# ---- 注入清单 ----

# (模式名, 构造器, 期望判定, 说明)
DRIFT_SCENARIOS: List[Tuple[str, str, str]] = [
    ("bias_10pct", "bias", "red"),
    ("bias_5pct", "bias", "red"),
    ("bias_3p5pct", "bias", "red"),
    ("single_metric_m_a_8pct", "single_metric", "red"),
    ("single_metric_m_b_8pct", "single_metric", "red"),
    ("peak_6pct", "peak", "red"),
    ("shift_4", "shift", "red"),
    ("broaden_1_5x", "broaden", "red"),
    ("narrow_0_5x", "narrow", "red"),
    ("sign_flip", "sign_flip", "red"),
    ("scale_1_2x", "scale", "red"),
    ("offset_plus", "offset", "red"),
    ("trend_add", "trend", "red"),
    ("oscillation_add", "oscillation", "red"),
    ("perturb_10x", "perturb_amp", "red"),
    ("quantize_coarse", "quantize", "red"),
    ("monotone_5pct", "monotone", "red"),
    ("bias_8pct", "bias", "red"),
    ("peak_10pct", "peak", "red"),
    ("shift_8", "shift", "red"),
]

CONTROL_SCENARIOS: List[Tuple[str, str, str]] = [
    ("perturb_0_5pct", "perturb", "green"),
    ("perturb_0_1pct", "perturb", "green"),
    ("rounding_4dp", "rounding", "green"),
    ("rounding_5dp", "rounding", "green"),
    ("exact_match", "exact", "green"),
    ("platform_meta_diff", "platform_meta", "green"),
    ("perturb_0_8pct", "perturb", "green"),
    ("rounding_3dp", "rounding", "green"),
    ("exact_match_2", "exact", "green"),
    ("platform_meta_diff_2", "platform_meta", "green"),
    ("perturb_0_3pct", "perturb", "green"),
    ("rounding_6dp", "rounding", "green"),
    ("exact_match_3", "exact", "green"),
    ("platform_meta_diff_3", "platform_meta", "green"),
    ("perturb_0_6pct", "perturb", "green"),
    ("rounding_4dp_2", "rounding", "green"),
    ("exact_match_4", "exact", "green"),
    ("platform_meta_diff_4", "platform_meta", "green"),
    ("perturb_0_2pct", "perturb", "green"),
    ("rounding_5dp_2", "rounding", "green"),
]


def _build_drift_case(g: GoldenCase, mode: str, params: Dict) -> ObservedCase:
    """按模式 + 参数构造漂移观测。"""
    if mode == "bias":
        return _drift_bias(g, params["pct"])
    if mode == "single_metric":
        return _drift_single_metric(g, params["metric"], params["pct"])
    if mode == "peak":
        return _drift_peak(g, params["pct"])
    if mode == "shift":
        return _drift_shift(g, params["shift"])
    if mode == "broaden":
        return _drift_broaden(g, params["factor"])
    if mode == "narrow":
        return _drift_narrow(g, params["factor"])
    if mode == "sign_flip":
        return _drift_sign_flip(g)
    if mode == "scale":
        return _drift_scale(g, params["factor"])
    if mode == "offset":
        return _drift_offset(g, params["offset"])
    if mode == "trend":
        return _drift_trend(g, params["slope"])
    if mode == "oscillation":
        return _drift_oscillation(g, params["amp"])
    if mode == "perturb_amp":
        return _drift_noise_amp(g, params["factor"])
    if mode == "quantize":
        return _drift_quantize(g, params["step"])
    if mode == "monotone":
        return _drift_monotone(g, params["pct"])
    raise ValueError(f"unknown drift mode: {mode}")


def _build_control_case(g: GoldenCase, mode: str, params: Dict) -> ObservedCase:
    """按模式 + 参数构造对照观测。"""
    if mode == "perturb":
        return _control_noise(g, params["pct"])
    if mode == "rounding":
        return _control_rounding(g, params["ndigits"])
    if mode == "exact":
        return _control_exact(g)
    if mode == "platform_meta":
        return _control_platform_meta(g)
    raise ValueError(f"unknown control mode: {mode}")


# 漂移参数表（与 DRIFT_SCENARIOS 一一对应）
_DRIFT_PARAMS: Dict[str, Dict] = {
    "bias_10pct": {"pct": 0.10},
    "bias_5pct": {"pct": 0.05},
    "bias_3p5pct": {"pct": 0.035},
    "single_metric_m_a_8pct": {"metric": "m_a", "pct": 0.08},
    "single_metric_m_b_8pct": {"metric": "m_b", "pct": 0.08},
    "peak_6pct": {"pct": 0.06},
    "shift_4": {"shift": 4},
    "broaden_1_5x": {"factor": 1.5},
    "narrow_0_5x": {"factor": 0.5},
    "sign_flip": {},
    "scale_1_2x": {"factor": 1.2},
    "offset_plus": {"offset": 0.05},
    "trend_add": {"slope": 0.08},
    "oscillation_add": {"amp": 0.06},
    "perturb_10x": {"factor": 0.10},
    "quantize_coarse": {"step": 0.05},
    "monotone_5pct": {"pct": 0.05},
    "bias_8pct": {"pct": 0.08},
    "peak_10pct": {"pct": 0.10},
    "shift_8": {"shift": 8},
}

_CONTROL_PARAMS: Dict[str, Dict] = {
    "perturb_0_5pct": {"pct": 0.005},
    "perturb_0_1pct": {"pct": 0.001},
    "rounding_4dp": {"ndigits": 4},
    "rounding_5dp": {"ndigits": 5},
    "exact_match": {},
    "platform_meta_diff": {},
    "perturb_0_8pct": {"pct": 0.008},
    "rounding_3dp": {"ndigits": 3},
    "exact_match_2": {},
    "platform_meta_diff_2": {},
    "perturb_0_3pct": {"pct": 0.003},
    "rounding_6dp": {"ndigits": 6},
    "exact_match_3": {},
    "platform_meta_diff_3": {},
    "perturb_0_6pct": {"pct": 0.006},
    "rounding_4dp_2": {"ndigits": 4},
    "exact_match_4": {},
    "platform_meta_diff_4": {},
    "perturb_0_2pct": {"pct": 0.002},
    "rounding_5dp_2": {"ndigits": 5},
}


def build_injection() -> Dict[str, Dict]:
    """生成完整注入集：golden + drift_cases + control_cases + manifest。

    返回 ``{golden, drift_cases, control_cases, manifest}``（均为可 JSON 序列化 dict）。
    """
    golden = build_golden()
    golden_raw = {c.case_id: c.metrics for c in golden.values()}

    # 漂移案例：20 条，每条用不同黄金案例（循环取，保证多样性）
    drift_cases: Dict[str, ObservedCase] = {}
    drift_manifest: List[Dict] = []
    g_list = list(golden.values())
    for idx, (name, mode, _exp) in enumerate(DRIFT_SCENARIOS):
        g = g_list[idx % len(g_list)]
        params = _DRIFT_PARAMS[name]
        obs = _build_drift_case(g, mode, params)
        obs.case_id = f"drift.{name}"
        drift_cases[obs.case_id] = ObservedCase(
            case_id=drift_cases.get(obs.case_id, obs).case_id,
            metrics=obs.metrics, profiles=obs.profiles, meta=obs.meta,
        )
        drift_manifest.append({
            "case_id": f"drift.{name}", "mode": mode, "params": params,
            "expected": "red", "base_case": g.case_id,
        })

    # 对照案例：20 条
    control_cases: Dict[str, ObservedCase] = {}
    control_manifest: List[Dict] = []
    for idx, (name, mode, _exp) in enumerate(CONTROL_SCENARIOS):
        g = g_list[idx % len(g_list)]
        params = _CONTROL_PARAMS[name]
        obs = _build_control_case(g, mode, params)
        cid = f"control.{name}"
        control_cases[cid] = ObservedCase(
            case_id=cid, metrics=obs.metrics, profiles=obs.profiles, meta=obs.meta,
        )
        control_manifest.append({
            "case_id": cid, "mode": mode, "params": params,
            "expected": "green", "base_case": g.case_id,
        })

    return {
        "golden": {c.case_id: c.as_dict() for c in golden.values()},
        # 漂移/对照案例也返回完整 as_dict（含 profiles），供检测器做剖面判定
        "drift_cases": {c.case_id: c.as_dict() for c in drift_cases.values()},
        "control_cases": {c.case_id: c.as_dict() for c in control_cases.values()},
        "manifest": {"drift": drift_manifest, "control": control_manifest},
    }


def write_injection(out_dir: Path | str) -> Path:
    """把注入集写到 ``out_dir``（golden.json / drift_cases.json / control_cases.json / manifest.json）。"""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    data = build_injection()
    (d / "golden.json").write_text(json.dumps(data["golden"], indent=2) + "\n", encoding="utf-8")
    (d / "drift_cases.json").write_text(json.dumps(data["drift_cases"], indent=2) + "\n", encoding="utf-8")
    (d / "control_cases.json").write_text(json.dumps(data["control_cases"], indent=2) + "\n", encoding="utf-8")
    (d / "manifest.json").write_text(json.dumps(data["manifest"], indent=2) + "\n", encoding="utf-8")
    return d
