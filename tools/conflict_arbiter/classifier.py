"""Conflict classifier: group normalized records by (quantity, condition) and
grade cross-node same-quantity multi-value conflicts.

Three conflict grades (per node spec):

  * ``contradiction``   (矛盾) — same quantity, same condition, values differ
    beyond the combined declared precision (hard conflict; one source is wrong).
  * ``suspected``       (疑似) — same quantity, same condition, values differ
    but within declared precision / uncertainty (soft conflict; needs review).
  * ``caliber_difference`` (口径差异) — same quantity, different condition
    tags (different measurement-context axes); the difference is
    an expected measurement-context effect, not a numerical bug.

``consistent`` is the no-conflict grade (values agree within precision).

Mutual arbitration (声明精度互裁): when two records conflict, the arbiter
suggests trusting the record with the *smaller* declared uncertainty (higher
precision) and, as a tie-break, the *higher* evidence level (REAL > MOCK).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .extractor import QuantityRecord

# platform precision standard: >15% relative deviation is unacceptable
HARD_CONTRADICTION_REL = 0.15

EVIDENCE_RANK = {"REAL": 4, "WITHHELD": 3, "MOCK": 2, "STUB": 1, "UNKNOWN": 0}


@dataclass
class ConflictPair:
    """One pairwise conflict between two records of the same quantity."""
    quantity: str
    condition: str
    grade: str                       # contradiction | suspected | caliber_difference | consistent
    rel_diff: float                  # relative deviation between the two values
    a: QuantityRecord
    b: QuantityRecord
    arbitration: str                 # human-readable arbitration suggestion
    arb_winner: str                  # "a" | "b" | "tie" | "n/a"

    def to_dict(self) -> Dict:
        return {
            "quantity": self.quantity,
            "condition": self.condition,
            "grade": self.grade,
            "rel_diff": self.rel_diff,
            "a": self.a.to_dict(),
            "b": self.b.to_dict(),
            "arbitration": self.arbitration,
            "arb_winner": self.arb_winner,
        }


@dataclass
class ConflictLedger:
    """Full conflict ledger for one scan run."""
    generated_at: str = ""
    records_total: int = 0
    records_with_unit: int = 0
    conflicts: List[ConflictPair] = field(default_factory=list)
    by_grade: Dict[str, int] = field(default_factory=dict)
    top_quantities: List[Tuple[str, int]] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "generated_at": self.generated_at,
            "records_total": self.records_total,
            "records_with_unit": self.records_with_unit,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "by_grade": self.by_grade,
            "top_quantities": self.top_quantities,
        }


# ---------------------------------------------------------------------------
# precision helpers
# ---------------------------------------------------------------------------

def _parse_declared_precision(prec: str) -> Optional[float]:
    """Parse a declared-precision string to a relative tolerance.

    ``"1e-12"`` -> 1e-12; ``"1%"`` -> 0.01; ``"0.5"`` -> 0.5 (absolute).
    Returns None when unparseable.
    """
    if not prec:
        return None
    p = prec.strip().replace("±", "").replace("%", "")
    try:
        v = float(p)
    except ValueError:
        return None
    if "%" in prec:
        return v / 100.0
    return v


def _sig_fig_precision(value: float) -> float:
    """Relative precision implied by the number of significant digits.

    ``54.5`` -> ~1e-2; ``0.006418`` -> ~1e-5; ``2.72e-13`` -> ~1e-14.
    """
    if value == 0:
        return 1.0
    s = f"{value:.6g}"
    if "e" in s:
        mant, exp = s.split("e")
        ndig = len(mant.replace(".", "").replace("-", ""))
        return 10.0 ** (-ndig)
    s2 = s.lstrip("-")
    if "." in s2:
        ndig = len(s2.replace(".", ""))
    else:
        ndig = len(s2)
    return 10.0 ** (-ndig)


def _effective_precision(rec: QuantityRecord) -> float:
    """Best-effort relative precision for a record."""
    dp = _parse_declared_precision(rec.declared_precision)
    if dp is not None and dp > 0:
        return dp
    return _sig_fig_precision(rec.value)


# ---------------------------------------------------------------------------
# classification
# ---------------------------------------------------------------------------

def _rel_diff(a: float, b: float) -> float:
    denom = max(abs(a), abs(b), 1e-30)
    return abs(a - b) / denom


def _arbitrate(a: QuantityRecord, b: QuantityRecord) -> Tuple[str, str]:
    """Mutual arbitration: pick the more trustworthy record.

    Winner = higher precision (smaller effective uncertainty); tie-break =
    higher evidence level.
    """
    pa = _effective_precision(a)
    pb = _effective_precision(b)
    if pa < pb * 0.5:          # a is at least 2x more precise
        return "trust_a", "a"
    if pb < pa * 0.5:
        return "trust_b", "b"
    ea = EVIDENCE_RANK.get(a.evidence_level, 0)
    eb = EVIDENCE_RANK.get(b.evidence_level, 0)
    if ea > eb:
        return "trust_a", "a"
    if eb > ea:
        return "trust_b", "b"
    return "tie", "tie"


def classify_pair(
    a: QuantityRecord,
    b: QuantityRecord,
    *,
    hard_threshold: float = HARD_CONTRADICTION_REL,
) -> ConflictPair:
    """Classify one (quantity, condition) pair into a conflict grade."""
    q = a.quantity
    cond = a.condition
    rd = _rel_diff(a.value, b.value)
    if a.condition != b.condition:
        grade = "caliber_difference"
        arb, winner = "n/a", "n/a"
        arbitration = (
            f"口径差异：{a.condition} vs {b.condition} 条件不同，"
            f"相对偏差 {rd:.2%} 属预期测量语境差异，非数值冲突。"
        )
    else:
        pa = _effective_precision(a)
        pb = _effective_precision(b)
        # conflict threshold = the TIGHTER of the two declared precisions:
        # if either record's precision claim is violated, the pair conflicts.
        tighter = min(pa, pb)
        if rd > hard_threshold:
            grade = "contradiction"
        elif rd > tighter:
            grade = "suspected"
        else:
            grade = "consistent"
        if grade == "consistent":
            arb, winner = "n/a", "n/a"
            arbitration = (
                f"一致：相对偏差 {rd:.2%} 在较紧精度 {tighter:.1e} 内，"
                f"两值互不冲突。"
            )
        else:
            arb, winner = _arbitrate(a, b)
            arbitration = (
                f"{'矛盾' if grade == 'contradiction' else '疑似'}："
                f"相对偏差 {rd:.2%} 超出较紧声明精度 {tighter:.1e}；"
                f"仲裁建议 {arb}（{winner} 侧精度/证据更优）。"
            )
    return ConflictPair(
        quantity=q,
        condition=cond,
        grade=grade,
        rel_diff=rd,
        a=a,
        b=b,
        arbitration=arbitration,
        arb_winner=winner,
    )


# ---------------------------------------------------------------------------
# ledger builder
# ---------------------------------------------------------------------------

_DEDUP_REL_TOL = 1e-4


def _dedup_key(
    value: float,
    unit: str,
    seen: Dict[Tuple[float, str], QuantityRecord],
) -> Optional[Tuple[float, str]]:
    """Find an existing dedup bucket for ``value`` (relative tolerance).

    Returns the existing bucket key if ``value`` is within 0.01% of a stored
    value, else ``(value, unit)`` as a fresh key.
    """
    for (v0, u0) in seen:
        if u0 != unit:
            continue
        denom = max(abs(v0), abs(value), 1e-30)
        if abs(v0 - value) / denom < _DEDUP_REL_TOL:
            return (v0, u0)
    return (value, unit)


def build_ledger(
    records: List[QuantityRecord],
    *,
    alias_map: Optional[Dict[str, List[str]]] = None,
    generated_at: str = "",
) -> ConflictLedger:
    """Group records by (canonical quantity, condition) and emit conflicts.

    Only *numeric* records with a recognized unit participate in conflict
    detection (dimensionless ``""`` units are kept — they are comparable).
    """
    from .vocab import canonicalize_quantity

    # canonicalize quantity names + normalize units to SI
    from .units import normalize as _norm_unit

    canon_records: List[QuantityRecord] = []
    for r in records:
        cq = canonicalize_quantity(r.quantity, alias_map)
        # normalize the value to SI (value_si = value * unit_factor)
        nu = _norm_unit(r.unit)
        value_si = r.value * nu.factor if nu.ok else r.value
        # copy with canonical quantity + SI-normalized value
        nr = QuantityRecord(
            quantity=cq,
            value=value_si,
            unit=nu.canonical if nu.ok else r.unit,
            condition=r.condition,
            mission_id=r.mission_id,
            source=r.source,
            source_sha256=r.source_sha256,
            line=r.line,
            channel=r.channel,
            declared_precision=r.declared_precision,
            evidence_level=r.evidence_level,
            extra={**r.extra, "raw_value": r.value, "raw_unit": r.unit},
        )
        canon_records.append(nr)

    # group by (quantity, condition)
    groups: Dict[Tuple[str, str], List[QuantityRecord]] = {}
    for r in canon_records:
        key = (r.quantity, r.condition)
        groups.setdefault(key, []).append(r)

    ledger = ConflictLedger(
        generated_at=generated_at,
        records_total=len(canon_records),
        records_with_unit=sum(1 for r in canon_records if r.unit),
    )

    # within each group, compare distinct values (pairwise, dedup by value).
    # Cap at MAX_PAIRS_PER_GROUP: report the most extreme conflicts (largest
    # relative deviation) so the ledger stays human-reviewable on real data.
    MAX_PAIRS_PER_GROUP = 8
    for (q, cond), recs in sorted(groups.items()):
        # dedup by (value, unit) — same value from same source is not a
        # conflict; use a relative tolerance (0.01%) so near-identical floats
        # (4.49999999 vs 4.5) collapse into one bucket while genuinely
        # different magnitudes stay separate
        seen: Dict[Tuple[float, str], QuantityRecord] = {}
        for r in recs:
            key = _dedup_key(r.value, r.unit, seen)
            if key is not None:
                seen.setdefault(key, r)
        distinct = list(seen.values())
        if len(distinct) < 2:
            continue
        # pairwise compare, keep the most extreme (by rel_diff)
        candidates: List[ConflictPair] = []
        for i in range(1, len(distinct)):
            pair = classify_pair(distinct[0], distinct[i])
            if pair.grade != "consistent":
                candidates.append(pair)
        candidates.sort(key=lambda p: -p.rel_diff)
        ledger.conflicts.extend(candidates[:MAX_PAIRS_PER_GROUP])

    # cross-condition: same quantity in different condition buckets -> caliber
    # difference (expected measurement-context effect, not a numerical bug)
    by_quantity: Dict[str, List[QuantityRecord]] = {}
    for r in canon_records:
        by_quantity.setdefault(r.quantity, []).append(r)
    for q, recs in sorted(by_quantity.items()):
        conds = {r.condition for r in recs}
        if len(conds) < 2:
            continue
        # one representative per condition (first record)
        reps: Dict[str, QuantityRecord] = {}
        for r in recs:
            reps.setdefault(r.condition, r)
        rep_list = list(reps.values())
        for i in range(1, len(rep_list)):
            pair = classify_pair(rep_list[0], rep_list[i])
            if pair.grade == "caliber_difference":
                ledger.conflicts.append(pair)

    # grade histogram
    for c in ledger.conflicts:
        ledger.by_grade[c.grade] = ledger.by_grade.get(c.grade, 0) + 1

    # top quantities by conflict count
    qcount: Dict[str, int] = {}
    for c in ledger.conflicts:
        qcount[c.quantity] = qcount.get(c.quantity, 0) + 1
    ledger.top_quantities = sorted(qcount.items(), key=lambda kv: -kv[1])[:20]

    return ledger
