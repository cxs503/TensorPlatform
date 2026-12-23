"""Synthetic gate-report builder (zero domain semantics).

The diagnoser and the backtest both need gate reports with a *known* gap in a
known cell.  This builder produces them deterministically: it starts from a
fully-``ok`` world (every contracted arm present, traceable, declared) and then
introduces exactly one gap of the requested type in the requested cell.  The
family / quantity / provenance names are synthetic (``solver_alpha``,
``q_scalar_1``, ``input_sha256`` ...) -- no physical vocabulary enters.

The builder is the single source of the ground-truth label, so the G1 accuracy
check and the G7 backtest (and its shuffled-label negative control) are all
measured against the same definition of "what the gap is".
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .contract import ArmContract
from .diagnose import (GAP_INCOMPLETE_PROVENANCE, GAP_MISSING_ARM, GAP_OK,
                       GAP_UNDECLARED_TOLERANCE)

__all__ = ["DEFAULT_FAMILIES", "DEFAULT_QUANTITIES", "DEFAULT_PROV",
           "default_registry", "make_report"]

DEFAULT_FAMILIES: Tuple[str, ...] = ("solver_alpha", "solver_beta")
DEFAULT_QUANTITIES: Tuple[str, ...] = ("q_scalar_1", "q_scalar_2")
DEFAULT_PROV: Tuple[str, ...] = ("input_sha256", "git_commit")


def default_registry(families=DEFAULT_FAMILIES, quantities=DEFAULT_QUANTITIES,
                     prov=DEFAULT_PROV, tolerance: float = 0.05,
                     provider_repo: str = "provider-synth") -> List[ArmContract]:
    """One contract per (family, quantity) cell -- the fully-expected world."""
    out: List[ArmContract] = []
    for fam in families:
        for qty in quantities:
            out.append(ArmContract(family=fam, quantity=qty, tolerance=tolerance,
                                   provenance_required=tuple(prov),
                                   provider_repo=provider_repo))
    return out


def _full_arm(fam: str, qty: str, prov: Tuple[str, ...], value: float) -> Dict[str, Any]:
    """A fully-``ok`` arm: covers ``qty``, complete provenance, declares tolerance."""
    return {
        "arm_id": f"arm_{fam}_{qty}",
        "solver_family": fam,
        "case_id": "case-synth",
        "quantities": {qty: value},
        "provenance": {f: f"v_{fam}_{qty}_{f}" for f in prov},
        "declarations": [f"tolerance declared for {qty}"],
    }


def make_report(case_id: str = "case-synth",
                target_family: str = "solver_alpha",
                target_quantity: str = "q_scalar_1",
                gap_type: str = GAP_OK,
                families=DEFAULT_FAMILIES,
                quantities=DEFAULT_QUANTITIES,
                prov=DEFAULT_PROV,
                value: float = 1.0) -> Dict[str, Any]:
    """Build a report whose (target_family, target_quantity) cell has ``gap_type``.

    Every other contracted cell is left fully ``ok``.  The overall ``verdict`` is
    set to ``withheld`` for the three gap types (the symptom the loop reacts to)
    and to ``consistent`` for the ``ok`` world.
    """
    arms: List[Dict[str, Any]] = []
    for fam in families:
        for qty in quantities:
            arm = _full_arm(fam, qty, prov, value)
            # introduce the single gap in the target cell only
            if fam == target_family and qty == target_quantity:
                if gap_type == GAP_MISSING_ARM:
                    continue  # drop the arm -> family may still be present via other qty
                if gap_type == GAP_INCOMPLETE_PROVENANCE:
                    # blank one required provenance field
                    arm["provenance"][prov[0]] = ""
                elif gap_type == GAP_UNDECLARED_TOLERANCE:
                    arm["declarations"] = []
            arms.append(arm)

    # a missing_arm gap where the family has no other quantity must drop the
    # whole family so the diagnoser sees "family_absent", not "quantity_not_covered"
    if gap_type == GAP_MISSING_ARM:
        other_qty = [q for q in quantities if q != target_quantity]
        if not other_qty:
            arms = [a for a in arms if a["solver_family"] != target_family]

    verdict = "consistent" if gap_type == GAP_OK else "withheld"
    return {
        "case_id": case_id,
        "verdict": verdict,
        "arms": arms,
    }
