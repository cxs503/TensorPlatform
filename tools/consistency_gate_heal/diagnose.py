"""Gap diagnoser: turn a gate report + arms registry into a classified gap list.

The consistency gate can only *adjudicate* the arms it is handed; when a verdict
lands on ``withheld`` it does not say *why*.  The diagnoser closes that gap: it
compares the registry (the arms a case is *supposed* to have) against a gate
report (the arms that *actually* showed up) and classifies every expected
(family, quantity) cell into exactly one of four states:

``missing_arm``            the family is absent, or present but does not cover
                           this quantity -- there is nothing to adjudicate.
``incomplete_provenance``  the arm covers the quantity but one or more of the
                           contract's required provenance fields are absent/blank.
``undeclared_tolerance``   the arm covers the quantity and is fully traceable,
                           but no arm declared the tolerance the contract owes.
``ok``                     the arm is present, traceable, and declared.

The classification is deterministic and priority-ordered (a missing arm is
reported as missing even if its provenance is also thin), which is what makes
the 12/12 accuracy criterion (G1) machine-checkable: each synthetic report has
one dominant gap and the diagnoser must name it.

Zero domain semantics: the diagnoser reads ``solver_family`` / quantity names /
provenance field names that the caller injects; it never interprets them.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .contract import ArmContract
from .registry import ArmsRegistry

__all__ = [
    "GAP_MISSING_ARM",
    "GAP_INCOMPLETE_PROVENANCE",
    "GAP_UNDECLARED_TOLERANCE",
    "GAP_OK",
    "GAP_TYPES",
    "Gap",
    "build_coverage_matrix",
    "diagnose",
]

GAP_MISSING_ARM = "missing_arm"
GAP_INCOMPLETE_PROVENANCE = "incomplete_provenance"
GAP_UNDECLARED_TOLERANCE = "undeclared_tolerance"
GAP_OK = "ok"

GAP_TYPES = (GAP_MISSING_ARM, GAP_INCOMPLETE_PROVENANCE, GAP_UNDECLARED_TOLERANCE, GAP_OK)


class Gap:
    """One classified (family, quantity) cell."""

    __slots__ = ("family", "quantity", "gap_type", "evidence", "contract")

    def __init__(self, family: str, quantity: str, gap_type: str,
                 evidence: Dict[str, Any], contract: Optional[ArmContract]):
        self.family = family
        self.quantity = quantity
        self.gap_type = gap_type
        self.evidence = evidence
        self.contract = contract

    @property
    def is_gap(self) -> bool:
        return self.gap_type != GAP_OK

    def to_dict(self) -> Dict[str, Any]:
        return {
            "family": self.family,
            "quantity": self.quantity,
            "gap_type": self.gap_type,
            "evidence": self.evidence,
            "contract_sha256": self.contract.sha256() if self.contract else None,
        }


def _arms_by_family(report: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for arm in report.get("arms", []) or []:
        fam = arm.get("solver_family")
        if fam is None:
            continue
        out.setdefault(fam, []).append(arm)
    return out


def build_coverage_matrix(report: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """family -> {quantity -> {"present": bool, "arm_id": str|None}}.

    The "coverage matrix" the task names: for every family that appears in the
    report, which quantities it actually carries (and via which arm).  Families
    that never appear are simply absent from the matrix -- that absence *is* the
    ``missing_arm`` signal.
    """
    matrix: Dict[str, Dict[str, Any]] = {}
    for fam, arms in _arms_by_family(report).items():
        cell: Dict[str, Any] = {}
        for arm in arms:
            aid = arm.get("arm_id")
            for q in (arm.get("quantities") or {}):
                # first arm to claim a quantity wins; later ones are noted
                if q in cell:
                    cell[q]["extra_arms"].append(aid)
                else:
                    cell[q] = {"present": True, "arm_id": aid, "extra_arms": []}
        matrix[fam] = cell
    return matrix


def _provenance_missing(arm: Dict[str, Any], contract: ArmContract) -> List[str]:
    prov = arm.get("provenance") or {}
    return [f for f in contract.provenance_required
            if not str(prov.get(f, "")).strip()]


def _declares_tolerance(arm: Dict[str, Any], quantity: str) -> bool:
    """An arm declares a tolerance for a quantity iff it carries a non-empty
    declaration that names the quantity (the gate's ``declared`` flag is per
    quantity, so the diagnoser checks the arm's declaration list)."""
    decls = arm.get("declarations") or []
    for d in decls:
        if isinstance(d, str) and quantity in d:
            return True
        if isinstance(d, dict) and d.get("quantity") == quantity and d.get("declared"):
            return True
    return False


def _arm_for(report_arms: List[Dict[str, Any]], family: str, quantity: str) -> Optional[Dict[str, Any]]:
    for arm in report_arms:
        if arm.get("solver_family") == family and quantity in (arm.get("quantities") or {}):
            return arm
    return None


def diagnose(report: Dict[str, Any], registry: ArmsRegistry) -> List[Gap]:
    """Classify every expected (family, quantity) cell in ``registry``.

    Returns one :class:`Gap` per contract, in registry order.  The overall gate
    verdict is *not* an input to the per-cell classification (a ``withheld``
    verdict is the *symptom*; the cells are the *cause*), but it is echoed into
    each gap's evidence so an audit can tie a cell back to the report that
    produced it.
    """
    if not isinstance(report, dict):
        raise TypeError("gate report must be a dict")
    arms = report.get("arms", []) or []
    by_family = _arms_by_family(report)
    verdict = report.get("verdict")
    case_id = report.get("case_id")

    gaps: List[Gap] = []
    for contract in registry.contracts:
        fam, qty = contract.key
        family_arms = by_family.get(fam, [])
        arm = _arm_for(arms, fam, qty)

        base_evidence = {
            "case_id": case_id,
            "gate_verdict": verdict,
            "family_present": fam in by_family,
        }

        if arm is None:
            # family absent, or present but does not cover this quantity
            gaps.append(Gap(fam, qty, GAP_MISSING_ARM, {
                **base_evidence,
                "reason": ("family_absent" if fam not in by_family
                           else "quantity_not_covered"),
            }, contract))
            continue

        prov_missing = _provenance_missing(arm, contract)
        if prov_missing:
            gaps.append(Gap(fam, qty, GAP_INCOMPLETE_PROVENANCE, {
                **base_evidence,
                "arm_id": arm.get("arm_id"),
                "missing_provenance": prov_missing,
            }, contract))
            continue

        if not _declares_tolerance(arm, qty):
            gaps.append(Gap(fam, qty, GAP_UNDECLARED_TOLERANCE, {
                **base_evidence,
                "arm_id": arm.get("arm_id"),
            }, contract))
            continue

        gaps.append(Gap(fam, qty, GAP_OK, {
            **base_evidence,
            "arm_id": arm.get("arm_id"),
        }, contract))

    return gaps


def summarize(gaps: Sequence[Gap]) -> Dict[str, Any]:
    """Count gaps by type (for the diagnosis.json artifact)."""
    counts = {t: 0 for t in GAP_TYPES}
    for g in gaps:
        counts[g.gap_type] += 1
    return {
        "n_cells": len(gaps),
        "n_gaps": sum(1 for g in gaps if g.is_gap),
        "by_type": counts,
        "all_ok": all(not g.is_gap for g in gaps),
    }
