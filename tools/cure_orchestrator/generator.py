"""生成器：判据行 → 『不降标』清偿验证任务。

* C2 阈值逐字符继承：任务里的阈值字符串与源判定表逐字符一致（程序断言，违例=0）。
* C3 每个任务 ≥1 负控 + ≥1 收敛判据（100%）。
* C4 去重：与既有节点/提案语料（seed-corpus/v1）的字符 3-gram Jaccard ≥0.8 视为重复，
  重复率 ≤5%。
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from tools.cure_orchestrator.criteria import CriterionRow, normalize

SHINGLE_SIZE = 3
DEDUP_JACCARD = 0.8
REPRO_TOLERANCE_VERBATIM = "≤1%"  # 复算一致性收敛阈（新增判据，非继承判据）


@dataclass
class CureTask:
    task_id: str
    kind: str                      # capability_withheld | report_fail
    subject: str                   # 能力 id 或 report:<id>#L<row>
    measured: str
    threshold_verbatim: str        # C2：与源判定表逐字符一致
    direction: str
    artifact: str
    source_refs: List[Dict[str, Any]] = field(default_factory=list)
    negative_controls: List[Dict[str, Any]] = field(default_factory=list)
    convergence_criteria: List[Dict[str, Any]] = field(default_factory=list)
    command: Optional[List[str]] = None
    status: str = "generated"      # generated | executed | deferred
    dedup_max_jaccard: float = 0.0
    dedup_violation: bool = False
    c2_inherited_verbatim: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CureTask":
        return cls(**d)


def _task_id(*parts: Any) -> str:
    h = hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return f"cure-{h[:12]}"


# ── 字符 3-gram Jaccard（与平台去重同族口径） ────────────────────────────────
@lru_cache(maxsize=200_000)
def _shingles(text: str, size: int = SHINGLE_SIZE) -> Tuple[str, ...]:
    flat = re_ws = __import__("re").sub(r"\s+", "", normalize(text))
    if not flat:
        return ()
    if len(flat) <= size:
        return (flat,)
    return tuple(flat[i:i + size] for i in range(len(flat) - size + 1))


def jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    inter = len(sa & sb)
    return inter / (len(sa) + len(sb) - inter)


def build_corpus_index(corpus_texts: Sequence[str]) -> List[Tuple[int, Tuple[str, ...]]]:
    # 去重 shingle（Jaccard 按集合语义，避免重复 n-gram 高估并集）
    return [(i, tuple(sorted(set(_shingles(t))))) for i, t in enumerate(corpus_texts)]


def max_jaccard(task_text: str, corpus: Sequence[Tuple[int, Tuple[str, ...]]],
                corpus_texts: Sequence[str]) -> Tuple[float, int]:
    """返回 (最大 Jaccard, 命中的语料下标)；用共享 shingle 倒排剪枝。"""
    task_sh = set(_shingles(task_text))
    if not task_sh:
        return 0.0, -1
    counts: Counter = Counter()
    for sh in task_sh:
        for ci, _ in corpus:  # noqa: B007 — 由下方倒排替代
            pass
    # 倒排索引（惰性构建一次）
    inv: Dict[str, List[int]] = {}
    for ci, shs in corpus:
        for sh in set(shs):
            inv.setdefault(sh, []).append(ci)
    counts = Counter()
    for sh in task_sh:
        for ci in inv.get(sh, ()):
            counts[ci] += 1
    best, best_i = 0.0, -1
    lt = len(task_sh)
    for ci, c in counts.items():
        if c == 0:
            continue
        lb = len(corpus[ci][1])
        union = lt + lb - c
        j = c / union if union else 0.0
        if j > best:
            best, best_i = j, ci
    return best, best_i


# ── 任务生成 ─────────────────────────────────────────────────────────────────
def _negative_controls(row: CriterionRow) -> List[Dict[str, Any]]:
    """负控：故意使输入无效/参考劣化，验证面必须拒绝或判 FAIL（防永远通过）。"""
    if row.source_kind == "audit":
        return [{
            "name": "nc_invalid_input",
            "spec": "以越界/非法输入调用该能力端点，响应必须被拒绝（4xx）或判决 FAIL；"
                    "若返回 200 且判决 PASS 则负控失败（疑似永远通过的假验证面）。",
            "expected": "reject_or_fail",
        }]
    return [{
        "name": "nc_perturbed_reference",
        "spec": "对参考值施加显著超出继承阈值的扰动后重跑同一测量，判决必须为 FAIL；"
                "若仍 PASS 则负控失败。",
        "expected": "fail",
    }]


def _convergence_criteria(row: CriterionRow) -> List[Dict[str, Any]]:
    """收敛判据：复算一致性 + 加密复测仍满足继承阈值（不降标）。"""
    return [
        {
            "name": "conv_reproducibility",
            "threshold_verbatim": REPRO_TOLERANCE_VERBATIM,
            "spec": f"两次独立复算的相对差 {REPRO_TOLERANCE_VERBATIM}（新增一致性判据，"
                    f"不替代继承阈值）。",
        },
        {
            "name": "conv_refined_recheck",
            "threshold_verbatim": row.threshold_verbatim,
            "spec": "加密/加细验证设置后复测，继承阈值原样再判一次，判决必须仍为 PASS"
                    "（不降标：阈值字符串逐字符复用）。",
        },
    ]


def _probe_command(row: CriterionRow, probe_registry: Dict[str, List[str]]) -> Optional[List[str]]:
    if row.source_kind == "audit":
        return probe_registry.get(row.source_id)
    return None


def generate_tasks(rows: Iterable[CriterionRow],
                   corpus_texts: Sequence[str] = (),
                   probe_registry: Optional[Dict[str, List[str]]] = None,
                   ) -> Dict[str, Any]:
    """判据行 → 清偿任务（FAIL/WITHHELD 生成任务；PASS 行仅登记不生成）。"""
    probe_registry = probe_registry or {}
    corpus = build_corpus_index(list(corpus_texts))
    tasks: List[CureTask] = []
    pass_rows = 0
    c2_violations: List[Dict[str, Any]] = []
    for row in rows:
        if row.verdict == "PASS":
            pass_rows += 1
            continue
        kind = "capability_withheld" if row.source_kind == "audit" else "report_fail"
        subject = row.source_id if kind == "capability_withheld" else f"report:{row.source_id}#L{row.row_index}"
        task = CureTask(
            task_id=_task_id(kind, subject, row.measured, row.threshold_verbatim),
            kind=kind,
            subject=subject,
            measured=row.measured,
            threshold_verbatim=row.threshold_verbatim,
            direction=row.direction,
            artifact=row.artifact,
            source_refs=[{"source_kind": row.source_kind, "source_id": str(row.source_id),
                          "row_index": row.row_index, "verdict": row.verdict,
                          "scenario_key": row.scenario_key, "mission_id": row.mission_id}],
            negative_controls=_negative_controls(row),
            convergence_criteria=_convergence_criteria(row),
            command=_probe_command(row, probe_registry),
        )
        # C2：逐字符继承断言
        if task.threshold_verbatim != row.threshold_verbatim:
            task.c2_inherited_verbatim = False
            c2_violations.append({"task_id": task.task_id,
                                  "task_threshold": task.threshold_verbatim,
                                  "source_threshold": row.threshold_verbatim})
        # C4：与既有节点/提案去重
        text = " ".join([task.kind, task.subject, task.measured, task.threshold_verbatim])
        mj, _idx = max_jaccard(text, corpus, corpus_texts)
        task.dedup_max_jaccard = round(mj, 6)
        task.dedup_violation = mj >= DEDUP_JACCARD
        tasks.append(task)
    n = len(tasks)
    violations = sum(1 for t in tasks if t.dedup_violation)
    return {
        "tasks": tasks,
        "stats": {
            "rows_total": len(list(rows)) if not tasks and pass_rows == 0 else n + pass_rows,
            "tasks_generated": n,
            "pass_rows_registered": pass_rows,
            "c2_violations": len(c2_violations),
            "c2_violation_details": c2_violations,
            "c3_coverage": 1.0 if n == 0 else sum(
                1 for t in tasks
                if len(t.negative_controls) >= 1 and len(t.convergence_criteria) >= 1) / n,
            "c4_dedup_violation_rate": (violations / n) if n else 0.0,
            "c4_dedup_violations": violations,
        },
    }


def load_corpus_nodes(path: str) -> List[str]:
    """seed-corpus/v1 节点语料（ext_id + goal）。"""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return [f"{n.get('ext_id', '')} {n.get('goal', '')}" for n in data.get("nodes", [])]
