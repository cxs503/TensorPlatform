"""扫描器：capability_audit 的 WITHHELD 条目 + 报告误差表的 FAIL/PASS 行 → 判据四元组。

两个来源：
1. ``scan_audit``：能力审计产物（tools/audit/capability_audit_cli.py 写出的
   ``capabilities.json``）中 graded_level == WITHHELD 的条目；
2. ``scan_report``：已发布报告 markdown 中的误差表/结果表行——
   带机器可查判决（PASS/FAIL/WITHHELD）且阈值单元格非空的行。

本模块只认**表格结构约定**（判决列/阈值列的列名模式），不含任何领域词条。
"""
from __future__ import annotations

import json
import re
import subprocess
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from tools.cure_orchestrator.criteria import (
    CriterionRow,
    detect_verdict,
    normalize,
    parse_direction,
    NON_CRITERION_CELLS,
)

# 列名角色模式（平台报告格式约定）
_VERDICT_HEADER = re.compile(r"结果|判定|判决|结论|裁决|verdict|status|状态", re.I)
_THRESHOLD_HEADER = re.compile(r"判据|阈值|门限|标准|要求|验收|criterion|threshold|limit|gate", re.I)
_MEASURED_HEADER = re.compile(r"实测|计算值|测量|got|model|measured", re.I)
_ERROR_HEADER = re.compile(r"误差|偏差|error|deviation|vs\s*\d|(?:^|\s)vs\b", re.I)

_PSQL_HOST = "127.0.0.1"
_PSQL_USER = "foundation"


# ── 来源 1：能力审计产物 ─────────────────────────────────────────────────────
def scan_audit(capabilities_json: Dict[str, Any],
               target_level: str = "REAL") -> List[CriterionRow]:
    """graded_level == WITHHELD 的能力 → 清偿判据行。

    阈值原文 = 目标等级记号（如 ``REAL``），逐字符取自等级枚举本身；
    比较方向 = ge（等级序 NOT_SUPPORTED<STUB<MOCK<WITHHELD<REAL）。
    """
    rows: List[CriterionRow] = []
    for cap in capabilities_json.get("capabilities", []):
        if cap.get("graded_level") != "WITHHELD":
            continue
        cap_id = cap.get("id", "")
        rows.append(CriterionRow(
            source_kind="audit",
            source_id=str(cap_id),
            row_index=-1,
            measured=f"{cap_id}.evidence_level",
            threshold_verbatim=target_level,
            direction="ge",
            verdict="WITHHELD",
            artifact=f"o7:{cap_id}",
            row_text=json.dumps({k: cap.get(k) for k in ("id", "claimed_level", "graded_level")},
                                ensure_ascii=False),
            extra={"claimed_level": cap.get("claimed_level"),
                   "divergence": cap.get("divergence")},
        ))
    return rows


# ── 来源 2：报告误差表 ───────────────────────────────────────────────────────
def _split_table_blocks(lines: List[str]) -> List[List[int]]:
    """连续的 ``|`` 开头行 → 表块（行号区间）。"""
    blocks: List[List[int]] = []
    cur: List[int] = []
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("|"):
            cur.append(i)
        else:
            if cur:
                blocks.append(cur)
                cur = []
    if cur:
        blocks.append(cur)
    return blocks


def _cells(line: str) -> List[str]:
    # markdown 转义竖线 \| 先替换为占位符，切分后还原，避免单元格内竖线错位
    flat = line.strip().strip("|").replace("\\|", "\x00")
    parts = flat.split("|")
    return [c.strip().replace("\x00", "|") for c in parts]


def _is_separator(cells: List[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c != "") and any(cells)


def scan_report(report_id: Any, markdown: str,
                scenario_key: str = "", mission_id: Any = None) -> List[CriterionRow]:
    """单份报告 → 判据行列表（FAIL 与 PASS 都返回；清偿任务只由 FAIL/WITHHELD 生成）。"""
    lines = markdown.splitlines()
    rows: List[CriterionRow] = []
    for block in _split_table_blocks(lines):
        if len(block) < 3:  # 表头 + 分隔 + 至少 1 数据行
            continue
        header = _cells(lines[block[0]])
        v_hdr = [i for i, h in enumerate(header) if h and _VERDICT_HEADER.search(h)]
        if not v_hdr:
            # 无判决列名的表：若数据行末单元格是判决词（| ... | FAIL | 门清单风格），
            # 仍按误差表处理（判决列 = 末单元格）；否则整表跳过（参数表等）
            probe_rows = [ln for ln in block[2:2 + 4]]
            last_cell_verdict = any(
                detect_verdict((_cells(lines[ln]) or [""])[-1])
                for ln in probe_rows)
            if last_cell_verdict:
                v_hdr = [len(header) - 1]
            else:
                continue
        v_idx = v_hdr[0]
        t_idx = next((i for i, h in enumerate(header)
                      if h and _THRESHOLD_HEADER.search(h)), -1)
        m_idx = next((i for i, h in enumerate(header)
                      if h and _MEASURED_HEADER.search(h)), -1)
        for ln in block[2:]:  # 跳过表头与分隔行
            cells = _cells(lines[ln])
            if not cells or _is_separator(cells):
                continue
            verdict_cell = cells[v_idx] if v_idx < len(cells) else ""
            verdict = detect_verdict(verdict_cell)
            if verdict is None:
                # 列错位回退（如未转义的数学竖线 max|p| 导致单元格偏移）：
                # 在行内任一单元格找判决词，并以该单元格右移对齐
                for k, c in enumerate(cells):
                    if detect_verdict(c):
                        verdict = detect_verdict(c)
                        v_idx = k
                        break
            if verdict is None:
                continue
            # 阈值：优先判据列；否则回扫行内含方向记号的单元格
            threshold = ""
            if t_idx >= 0 and t_idx < len(cells):
                threshold = cells[t_idx]
            if (not threshold or threshold.strip() in NON_CRITERION_CELLS):
                threshold = ""
                for c in cells:
                    if c and c not in NON_CRITERION_CELLS and parse_direction(c) != "none":
                        threshold = c
                        break
            implicit_gate = False
            if not threshold or threshold.strip() in NON_CRITERION_CELLS:
                # 无显式阈值列：若行内存在误差列（数值型误差/偏差），视为隐含门
                # （判决 + 误差 vs 参考值 = 机器精度/参考一致性门），阈值原文记空串。
                e_idx = next((i for i, h in enumerate(header)
                              if h and _ERROR_HEADER.search(h)), -1)
                has_err = (e_idx >= 0 and e_idx < len(cells)
                           and re.search(r"\d", cells[e_idx] or ""))
                if not has_err:
                    continue
                threshold = ""
                implicit_gate = True
            measured = cells[0] if cells else ""
            if m_idx >= 0 and m_idx < len(cells):
                measured = f"{measured}|{cells[m_idx]}"
            rows.append(CriterionRow(
                source_kind="report",
                source_id=str(report_id),
                row_index=ln,
                measured=measured,
                threshold_verbatim=threshold,
                direction=parse_direction(threshold) if threshold else "none",
                verdict=verdict,
                artifact=f"report:{report_id}#L{ln}",
                row_text=lines[ln],
                scenario_key=scenario_key,
                mission_id=mission_id,
                extra={"implicit_gate": implicit_gate},
            ))
    return rows


# ── 报告拉取（psql 只读，与 tools/validation_debt_ledger.py 同一口径） ───────
def fetch_reports_psql(limit: int = 600, pool: int = 2000,
                       seed: int = 34573) -> List[Dict[str, Any]]:
    """确定性抽样：最近 ``pool`` 份含表格与判决词的报告里固定种子抽 ``limit`` 份。"""
    sql = (
        "SELECT setseed(:seed);"
        " SELECT json_agg(t) FROM ("
        " SELECT id, mission_id, scenario_key, title, markdown FROM ("
        "  SELECT id, mission_id, scenario_key, title, markdown FROM tensor_reports"
        "   WHERE markdown LIKE '%|%' AND (markdown ILIKE '%FAIL%' OR markdown ILIKE '%PASS%')"
        "   ORDER BY id DESC LIMIT :pool"
        " ) cand ORDER BY random() LIMIT :limit"
        ") t;"
    )
    env = dict(os.environ)
    env.setdefault("PATH", "/usr/bin:/bin")
    p = subprocess.run(
        ["psql", "-h", _PSQL_HOST, "-U", _PSQL_USER, "-d", "tensorplatform",
         "-v", "ON_ERROR_STOP=1", "-tAc",
         sql.replace(":pool", str(int(pool))).replace(":limit", str(int(limit)))
            .replace(":seed", str((int(seed) % 10000) / 10001.0))],
        capture_output=True, text=True, env=env, timeout=300)
    if p.returncode != 0:
        raise SystemExit(f"psql 失败: {p.stderr.strip()[:400]}")
    data = json.loads(p.stdout or "[]")
    return data or []


def scan_reports(reports: Iterable[Dict[str, Any]]) -> List[CriterionRow]:
    out: List[CriterionRow] = []
    for r in reports:
        out.extend(scan_report(r["id"], r.get("markdown", ""),
                               scenario_key=r.get("scenario_key") or "",
                               mission_id=r.get("mission_id")))
    return out
