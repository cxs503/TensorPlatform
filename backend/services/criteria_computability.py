"""Criteria Computability Static Gate — 判据可算性静态门.

Mission goal 投产前必须拆成四元组：
  (measured_variable, threshold, comparison_direction, verification_command)
任一缺失 → 拒发（不激活）。

设计原则：
- 纯文本启发式抽取，不依赖外部 LLM
- 可测试、可审计、幂等
- 与现有 acceptance_criteria 字段正交：四元组从 goal 文本自动抽取，
  acceptance_criteria 是结构化声明；两者可并存，gate 以四元组为准
"""
from __future__ import annotations

import hashlib
import math
import re
import json
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ComputabilityTuple:
    """判据可算性四元组."""
    measured_variable: str = ""
    threshold: str = ""
    comparison_direction: str = ""  # '<=', '>=', '<', '>', '==', '!='
    verification_command: str = ""

    @property
    def is_complete(self) -> bool:
        """四元组是否齐全（非空）."""
        return all([
            self.measured_variable.strip(),
            self.threshold.strip(),
            self.comparison_direction.strip(),
            self.verification_command.strip(),
        ])

    def missing_fields(self) -> list[str]:
        """返回缺失的字段名列表."""
        missing = []
        if not self.measured_variable.strip():
            missing.append("measured_variable")
        if not self.threshold.strip():
            missing.append("threshold")
        if not self.comparison_direction.strip():
            missing.append("comparison_direction")
        if not self.verification_command.strip():
            missing.append("verification_command")
        return missing

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ComputabilityTuple":
        return cls(
            measured_variable=d.get("measured_variable", ""),
            threshold=d.get("threshold", ""),
            comparison_direction=d.get("comparison_direction", ""),
            verification_command=d.get("verification_command", ""),
        )


# ────────────────────────── 抽取规则 ──────────────────────────

# 比较方向关键词
_COMPARISON_PATTERNS = [
    # 严格小于（优先匹配）
    (r"(?:<|小于|低于)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", "<"),
    # 严格大于（优先匹配）
    (r"(?:>|大于|高于)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", ">"),
    # 小于等于
    (r"(?:<=|≤|不超过|不大于)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", "<="),
    # 大于等于
    (r"(?:>=|≥|不低于|不小于)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", ">="),
    # 等于
    (r"(?:==|等于|达到|匹配)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", "=="),
    # 不等于
    (r"(?:!=|不等于|偏离)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", "!="),
    # 减少（用于排放等）
    (r"(?:减少|降低|下降)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", "<"),
    # 增加（用于效率等）
    (r"(?:增加|提高|上升)\s*([\d.]+(?:\s*%|°|m|kg|N|kW|Hz|MPa)?)", ">"),
]

# 阈值数字模式（支持科学计数法、百分比、单位）
_THRESHOLD_PATTERN = r"([\d.]+(?:\s*[eE][+-]?\d+)?(?:\s*%|°|m|kg|N|kW|Hz|MPa|mm|cm)?)?"

# 验证命令模式（shell 命令、pytest、curl、python -c 等）
_VERIFICATION_COMMAND_PATTERNS = [
    # 明确指令前缀 + 命令
    r"(?:运行|执行|跑|测试|验证|check|verify|test|pytest|python\s+-c|curl|bash|sh)\s*[:：]?\s*(```\s*(?:python|bash|sh|shell)?\s*\n(.*?)\n```\s*|\"(.*?)\"|'(.*?)'|(\S+))",
    r"(?:命令|cmd|command)\s*[:：]?\s*(```\s*(?:python|bash|sh|shell)?\s*\n(.*?)\n```\s*|\"(.*?)\"|'(.*?)'|(\S+))",
    # 结果匹配前缀（必须带明确动词）
    r"(?:结果|output)\s*[:：]?\s*(?:匹配|包含|等于)\s*(```\s*(?:python|bash|sh|shell)?\s*\n(.*?)\n```\s*|\"(.*?)\"|'(.*?)'|(\S+))",
]

# 被测量变量模式（使用  避免匹配文件名中的子串）
_VARIABLE_PATTERNS = [
    (r"(?:阻力|阻力系数|Cf|Cw|resistance|drag)\s*(?:系数|值|为|:|：)?", "resistance"),
    (r"(?:推进|推进效率|η|efficiency)\s*(?:系数|值|为|:|：)?", "efficiency"),
    (r"(?:耐波|wave|motion|RMS)\s*(?:幅值|值|为|:|：)?", "wave"),
    (r"(?:操纵|maneuver|turning|zigzag)\s*(?:直径|半径|时间|为|:|：)?", "maneuver"),
    (r"(?:稳性|stability|GM|metacentric)\s*(?:高度|值|为|:|：)?", "stability"),
    (r"(?:结构|stress|strain|deformation)\s*(?:应力|应变|变形|为|:|：)?", "structure"),
    (r"(?:振动|vibration|frequency|natural)\s*(?:频率|值|为|:|：)?", "vibration"),
    (r"(?:噪声|noise|SPL|sound)\s*(?:级|值|为|:|：)?", "noise"),
    (r"(?:冰区|ice|icebreaker)\s*(?:厚度|强度|为|:|：)?", "ice"),
    (r"(?:绿色|green|emission|CO2|fuel)\s*(?:排放|消耗|为|:|：)?", "green"),
    # 通用模式
    (r"(?:指标|metric|criterion|parameter)\s*[:：]?\s*(\S+?)\s*(?:为|是|:|：|,|;|。)", "metric"),
    (r"(?:要求|requirement|spec)\s*[:：]?\s*(\S+?)\s*(?:为|是|:|：|,|;|。)", "requirement"),
    # 频率
    (r"(?:频率|frequency)\s*(?:为|是|:|：)?", "frequency"),
    # 排放
    (r"(?:排放|emission)\s*(?:为|是|:|：)?", "emission"),
    # 效率
    (r"(?:效率|efficiency)\s*(?:为|是|:|：)?", "efficiency"),
    # 速度
    (r"(?:速度|speed)\s*(?:为|是|:|：)?", "speed"),
    # 厚度
    (r"(?:厚度|thickness)\s*(?:为|是|:|：)?", "thickness"),
    # 强度
    (r"(?:强度|strength)\s*(?:为|是|:|：)?", "strength"),
    # 幅值
    (r"(?:幅值|amplitude)\s*(?:为|是|:|：)?", "amplitude"),
    # 直径
    (r"(?:直径|diameter)\s*(?:为|是|:|：)?", "diameter"),
    # 高度
    (r"(?:高度|height)\s*(?:为|是|:|：)?", "height"),
    # 应力
    (r"(?:应力|stress)\s*(?:为|是|:|：)?", "stress"),
    # 应变
    (r"(?:应变|strain)\s*(?:为|是|:|：)?", "strain"),
    # 变形
    (r"(?:变形|deformation)\s*(?:为|是|:|：)?", "deformation"),
    # 噪声
    (r"(?:噪声|noise)\s*(?:为|是|:|：)?", "noise"),
    # 振动
    (r"(?:振动|vibration)\s*(?:为|是|:|：)?", "vibration"),
    # 冰
    (r"(?:冰|ice)\s*(?:为|是|:|：)?", "ice"),
    # 绿色
    (r"(?:绿色|green)\s*(?:为|是|:|：)?", "green"),
]


def extract_comparison_direction(text: str) -> tuple[str, str]:
    """从文本中提取比较方向和阈值.

    Returns:
        (direction, threshold_value) 或 ("", "")
    """
    for pattern, direction in _COMPARISON_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            threshold = match.group(1).strip() if match.lastindex and match.lastindex >= 1 else ""
            # 清理阈值中的多余空格
            threshold = re.sub(r'\s+', ' ', threshold)
            return direction, threshold
    return "", ""


def extract_verification_command(text: str) -> str:
    """从文本中提取验证命令.

    Returns:
        验证命令字符串，未找到则返回空串
    """
    for pattern in _VERIFICATION_COMMAND_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            # 取第一个非空捕获组
            for i in range(1, match.lastindex + 1):
                if match.group(i):
                    cmd = match.group(i).strip()
                    # 清理 markdown 代码块
                    cmd = re.sub(r'^```.*?\n', '', cmd)
                    cmd = re.sub(r'\n```$', '', cmd)
                    cmd = cmd.strip()
                    if cmd:
                        return cmd
    return ""


def extract_measured_variable(text: str) -> str:
    """从文本中提取被测量变量.

    Returns:
        被测量变量名，未找到则返回空串
    """
    for pattern, var_type in _VARIABLE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            # 尝试取捕获组 1，如果没有则使用 var_type
            if match.lastindex and match.lastindex >= 1:
                group1 = match.group(1)
                if group1:
                    var = group1.strip()
                    if var:
                        return var
            # 使用预定义的变量类型
            return var_type
    return ""


# Exchange goals carry one canonical line. Never guess a command or threshold
# from the narrative when the version marker is present.
EXCHANGE_MARK = "tensor-exchange-criteria:"
_EXCHANGE_V1 = EXCHANGE_MARK + "v1 "


def _compact(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _exchange_checks(criteria):
    checks = []
    seen = set()
    for row in criteria:
        if "metric" not in row:
            continue
        name, target, tolerance = row["metric"], row["target"], row["tolerance"]
        if (not isinstance(name, str) or not name.strip() or name != name.strip() or name in seen
                or any(ord(c) < 32 for c in name) or row.get("required") is not True
                or not all(type(n) is int or (type(n) is float and math.isfinite(n))
                           for n in (target, tolerance)) or tolerance < 0):
            raise ValueError("invalid mandatory exchange metric")
        seen.add(name)
        checks.append(dict(metric=name, target=target, tolerance=tolerance,
                           comparison_direction="==" if tolerance == 0 else "<="))
    if not checks:
        raise ValueError("no mandatory exchange metrics")
    return checks


def exchange_line(criteria, command):
    if (not isinstance(command, str) or not command.strip() or "\x00" in command
            or EXCHANGE_MARK in command):
        raise ValueError("invalid exchange verification command")
    return _EXCHANGE_V1 + _compact(dict(checks=_exchange_checks(criteria), repro_command=command))


def _read_exchange(goal):
    lines = [s for s in goal.split("\n") if s.startswith(_EXCHANGE_V1)]
    if len(lines) != 1 or goal.count(EXCHANGE_MARK) != 1:
        raise ValueError("ambiguous or unknown exchange criteria")
    data = json.loads(lines[0][len(_EXCHANGE_V1):])
    rows = [dict(r, required=True) for r in data["checks"]]
    command = data["repro_command"]
    if lines[0] != exchange_line(rows, command):
        raise ValueError("non-canonical exchange criteria")
    return lines[0], command, rows


def check_exchange_binding(goal, task_key, criteria):
    """Check a new submission after the existing idempotency conflict check."""
    positions = [i for i, row in enumerate(criteria) if "exchange_binding" in row]
    if not positions and EXCHANGE_MARK not in goal and not (task_key or "").startswith("exchange:"):
        return
    if positions != [0]:
        raise ValueError("missing or duplicate exchange binding")
    binding = criteria[0]["exchange_binding"]
    line, command, _ = _read_exchange(goal)
    if (not isinstance(binding, dict) or not isinstance(binding.get("exchange_id"), str)
            or not binding["exchange_id"] or task_key != "exchange:" + binding["exchange_id"]
            or hashlib.sha256(goal.encode()).hexdigest() != binding.get("goal_sha256")
            or line != exchange_line(criteria, command)):
        raise ValueError("exchange identity, goal or required criteria differ")


def _exchange_tuple(goal):
    try:
        _, command, rows = _read_exchange(goal)
    except (TypeError, KeyError, ValueError, RecursionError):
        return ComputabilityTuple()
    # Preserve the single-tuple inspection API. Every row was checked above.
    first = rows[0]
    if first["tolerance"] == 0:
        name, threshold = first["metric"], first["target"]
    else:
        name = f'abs({first["metric"]} - ({first["target"]}))'
        threshold = first["tolerance"]
    return ComputabilityTuple(name, _compact(threshold), first["comparison_direction"], command)


def extract_criteria_tuple(goal_text: str) -> ComputabilityTuple:
    """从 mission goal 文本中抽取判据可算性四元组.

    Args:
        goal_text: mission 的 goal 字段文本

    Returns:
        ComputabilityTuple 实例
    """
    if not goal_text or not goal_text.strip():
        return ComputabilityTuple()

    if EXCHANGE_MARK in goal_text:
        return _exchange_tuple(goal_text)
    measured_var = extract_measured_variable(goal_text)
    direction, threshold = extract_comparison_direction(goal_text)
    verification_cmd = extract_verification_command(goal_text)

    return ComputabilityTuple(
        measured_variable=measured_var,
        threshold=threshold,
        comparison_direction=direction,
        verification_command=verification_cmd,
    )


def check_computability(goal_text: str) -> dict:
    """检查 mission goal 的判据可算性.

    Args:
        goal_text: mission 的 goal 字段文本

    Returns:
        {
            "is_computable": bool,
            "tuple": dict,  # 四元组
            "missing_fields": list[str],  # 缺失字段
            "status": str  # "pass" | "fail"
        }
    """
    tup = extract_criteria_tuple(goal_text)
    missing = tup.missing_fields()
    is_computable = tup.is_complete

    return {
        "is_computable": is_computable,
        "tuple": tup.to_dict(),
        "missing_fields": missing,
        "status": "pass" if is_computable else "fail",
    }


def gate_reject_mission(goal_text: str) -> Optional[dict]:
    """静态门：判据不全则拒绝.

    Args:
        goal_text: mission 的 goal 字段文本

    Returns:
        如果判据齐全返回 None（允许通过）
        如果判据缺失返回拒绝原因 dict
    """
    result = check_computability(goal_text)
    if result["is_computable"]:
        return None  # 通过

    return {
        "rejected": True,
        "reason": "判据可算性检查未通过：四元组缺项",
        "missing_fields": result["missing_fields"],
        "tuple": result["tuple"],
    }


# ────────────────────────── 基线统计 ──────────────────────────

def baseline_statistics(missions: list[dict]) -> dict:
    """对 mission 列表进行基线统计.

    Args:
        missions: mission 列表，每个元素包含 'goal' 字段

    Returns:
        统计结果 dict
    """
    total = len(missions)
    if total == 0:
        return {
            "total": 0,
            "computable": 0,
            "incomputable": 0,
            "computable_rate": 0.0,
            "missing_field_counts": {},
        }

    computable_count = 0
    missing_field_counts = {}

    for m in missions:
        goal = m.get("goal", "")
        result = check_computability(goal)
        if result["is_computable"]:
            computable_count += 1
        else:
            for field_name in result["missing_fields"]:
                missing_field_counts[field_name] = missing_field_counts.get(field_name, 0) + 1

    return {
        "total": total,
        "computable": computable_count,
        "incomputable": total - computable_count,
        "computable_rate": computable_count / total if total > 0 else 0.0,
        "missing_field_counts": missing_field_counts,
    }


# ────────────────────────── 幂等性测试辅助 ──────────────────────────

def is_idempotent(goal_text: str, iterations: int = 3) -> bool:
    """验证抽取结果的幂等性.

    Args:
        goal_text: 输入文本
        iterations: 迭代次数

    Returns:
        是否幂等
    """
    results = []
    for _ in range(iterations):
        tup = extract_criteria_tuple(goal_text)
        results.append(tup.to_dict())

    # 所有结果逐位一致
    first = results[0]
    return all(r == first for r in results[1:])
