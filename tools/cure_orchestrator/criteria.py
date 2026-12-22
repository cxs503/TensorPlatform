"""判据四元组核心类型与阈值解析。

判据四元组 = （被测量 measured, 阈值 threshold, 比较方向 direction, 验证命令/工件 artifact）。

纪律：阈值字符串**逐字符继承**（C2）——解析只提取比较方向，绝不改写阈值原文；
本模块不含任何领域词条（域数据经 API/配置/工件注入）。
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

# ── 判决词表（平台报告格式约定，非领域语义） ─────────────────────────────────
VERDICT_FAIL_TOKENS = ("FAIL", "不通过", "未通过", "失败")
VERDICT_PASS_TOKENS = ("PASS", "通过")
VERDICT_WITHHELD_TOKENS = ("WITHHELD",)
VERDICT_TOKENS = VERDICT_FAIL_TOKENS + VERDICT_PASS_TOKENS + VERDICT_WITHHELD_TOKENS

# 非判据的占位/记录词（阈值或判决单元格出现即视为非判据行）
NON_CRITERION_CELLS = {"—", "-", "–", "--", "", "记录", "n/a", "na", "none"}

_VERDICT_RE = re.compile(
    r"(?i)\*{0,2}\s*(" + "|".join(VERDICT_TOKENS) + r")\s*\*{0,2}(?![a-z])"
)

# 比较方向记号（阈值字符串内）
_DIRECTION_PATTERNS = (
    ("le", re.compile(r"≤|<=")),
    ("ge", re.compile(r"≥|>=")),
    ("lt", re.compile(r"(?<![<=])<(?![>=])")),
    ("gt", re.compile(r"(?<![>=])>(?![<=])")),
    ("band", re.compile(r"±|∈|\[[^\]]+\s*,\s*[^\]]+\]")),
    ("eq", re.compile(r"(?<![<>])==?(?![=>])")),
)


def normalize(text: str) -> str:
    """NFKC + casefold + 空白折叠（与平台去重口径一致）。"""
    if not isinstance(text, str):
        raise TypeError("text 必须是 str")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def parse_direction(threshold_text: str) -> str:
    """从阈值原文提取比较方向；无记号返回 'none'。不改写原文。"""
    if not threshold_text:
        return "none"
    for name, pat in _DIRECTION_PATTERNS:
        if pat.search(threshold_text):
            return name
    return "none"


def detect_verdict(cell: str) -> Optional[str]:
    """判决单元格 → 规范判决词（FAIL/PASS/WITHHELD）；非判决返回 None。"""
    if cell is None:
        return None
    m = _VERDICT_RE.search(cell)
    if not m:
        return None
    tok = m.group(1).upper()
    if tok in ("不通过", "未通过", "失败"):
        return "FAIL"
    if tok == "通过":
        return "PASS"
    return tok


@dataclass
class CriterionRow:
    """一条判据行（判据四元组 + 溯源）。"""

    source_kind: str            # "audit" | "report"
    source_id: str              # 能力 id 或报告 id
    row_index: int              # 报告内行号（audit 源为 -1）
    measured: str               # 被测量
    threshold_verbatim: str     # 阈值原文（逐字符继承，C2 锚点）
    direction: str              # le/ge/lt/gt/eq/band/none
    verdict: str                # FAIL / PASS / WITHHELD
    artifact: str               # 验证命令/工件引用
    row_text: str = ""          # 原文行（审计用）
    scenario_key: str = ""      # 报告场景键（report 源）
    mission_id: Any = None      # 报告任务号（report 源）
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CriterionRow":
        return cls(**d)
