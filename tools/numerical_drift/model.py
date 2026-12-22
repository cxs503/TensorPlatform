"""数值漂移门数据模型：黄金基线 / 观测结果 / 漂移规则 / 漂移判定。

所有类型都是纯数据容器（dataclass），不携带任何领域语义；字段名使用通用词
（``case_id``/``metric``/``profile``/``value``），域内容由调用方经 JSON 注入。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# 判定状态（与 capability_drift 同口径，避免平台内两套语义）
GREEN = "green"          # 无回归：全部漂移量在预注册容差内 → 放行
RED = "red"              # 回归：至少一个漂移量超预注册容差 → 阻断
YELLOW = "yellow"        # 不可验证：缺数/非有限值/无基线 → 不能当绿放行
NO_BASELINE = "no_baseline"  # 首跑标定：无黄金基线，不产生告警


@dataclass
class GoldenCase:
    """黄金基线：一个基准案例在标定时刻的指标值 + 剖面值。"""
    case_id: str
    metrics: Dict[str, float] = field(default_factory=dict)
    profiles: Dict[str, List[float]] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)  # 来源/时间戳/版本（不参与判定）

    def as_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "metrics": dict(self.metrics),
            "profiles": {k: list(v) for k, v in self.profiles.items()},
            "meta": dict(self.meta),
        }


@dataclass
class ObservedCase:
    """观测结果：代码变更后重跑基准得到的指标值 + 剖面值。"""
    case_id: str
    metrics: Dict[str, float] = field(default_factory=dict)
    profiles: Dict[str, List[float]] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "metrics": dict(self.metrics),
            "profiles": {k: list(v) for k, v in self.profiles.items()},
            "meta": dict(self.meta),
        }


@dataclass
class DriftRule:
    """预注册漂移规则：一个案例要监控哪些指标/剖面，以及各自的容差。

    ``tolerance`` 是 ``{指标名或剖面名: 相对容差}`` 的映射；未显式列出的
    指标/剖面使用 ``default_tol``。``method_tolerance`` 是 ``{方法名: 容差}``
    的**方法级**覆盖（如 ``ks`` 是 0..1 的 CDF 差统计量，与相对误差不同尺度，
    需独立阈值）；方法级优先于目标级。``abs_floor`` 是零点保护尺度（基线绝对值
    小于它时用绝对差/abs_floor 定义相对误差，禁止静默除零）。
    """
    case_id: str
    metrics: Tuple[str, ...] = ()
    profiles: Tuple[str, ...] = ()
    tolerance: Dict[str, float] = field(default_factory=dict)
    method_tolerance: Dict[str, float] = field(default_factory=dict)
    default_tol: float = 0.03
    abs_floor: float = 1e-12

    def tol_for(self, name: str) -> float:
        return self.tolerance.get(name, self.default_tol)

    def tol_for_method(self, method: str, target: str) -> float:
        """方法级容差：先查方法名（如 ``ks``），再查目标名，最后默认。"""
        return self.method_tolerance.get(
            method, self.tolerance.get(target, self.default_tol)
        )


@dataclass
class DriftMetric:
    """一个漂移量化结果：方法名 / 基线值 / 观测值 / 漂移量 / 容差 / 状态。"""
    name: str            # 如 "l1_rel" / "l2_rel" / "ks" / "peak"
    kind: str            # "scalar" | "profile" | "distribution" | "key_quantity"
    target: str          # 被比较的指标名或剖面名
    baseline: float
    observed: float
    value: float         # 漂移量（相对误差或分布统计量）
    threshold: float
    status: str          # "ok" | "red" | "unverifiable"

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "target": self.target,
            "baseline": self.baseline,
            "observed": self.observed,
            "value": self.value,
            "threshold": self.threshold,
            "status": self.status,
        }


@dataclass
class DriftVerdict:
    """一个案例的回归判定结果。"""
    case_id: str
    status: str
    drifted: List[str] = field(default_factory=list)   # 超容差的漂移量名
    metrics: List[DriftMetric] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "status": self.status,
            "drifted": list(self.drifted),
            "reasons": list(self.reasons),
            "metrics": [m.as_dict() for m in self.metrics],
        }


@dataclass
class DriftReport:
    """整轮检测报告（含 sha256 pin）。"""
    verdicts: List[DriftVerdict]
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    inputs_sha256: Dict[str, str] = field(default_factory=dict)  # 输入工件指纹
    report_sha256: str = ""                                      # 本报告自指纹

    @property
    def red(self) -> List[DriftVerdict]:
        return [v for v in self.verdicts if v.status == RED]

    @property
    def yellow(self) -> List[DriftVerdict]:
        return [v for v in self.verdicts if v.status == YELLOW]

    @property
    def green(self) -> List[DriftVerdict]:
        return [v for v in self.verdicts if v.status == GREEN]

    def health(self) -> Dict[str, Any]:
        if self.red:
            status = RED
        elif self.yellow:
            status = YELLOW
        else:
            status = GREEN
        return {
            "status": status,
            "red": len(self.red),
            "yellow": len(self.yellow),
            "green": len(self.green),
            "report_sha256": self.report_sha256,
        }

    def as_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "inputs_sha256": dict(self.inputs_sha256),
            "report_sha256": self.report_sha256,
            "health": self.health()["status"],
            "verdicts": [v.as_dict() for v in self.verdicts],
        }


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_json(obj: Any) -> str:
    """对任意 JSON 可序列化对象做规范化 sha256（key 排序，保证幂等）。"""
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256_bytes(canonical.encode("utf-8"))


def is_finite(x: Any) -> bool:
    """数值有限性检查（拒绝 NaN/inf，与平台判据门同口径）。"""
    if isinstance(x, (int, float)):
        return x == x and abs(x) != float("inf")
    if isinstance(x, (list, tuple)):
        return all(is_finite(v) for v in x)
    return False
