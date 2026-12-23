"""Consistency-gate arm-supply self-healing loop (node P219-N06).

The cross-solver consistency gate (``backend.services.consistency``) adjudicates
the arms it is handed and reports ``withheld`` when it cannot.  This package
turns that terminal state into a *queue*:

    registry  -- the sha256-anchored arm contracts a case is supposed to have
    diagnose  -- classify every expected (family, quantity) cell:
                 missing_arm / incomplete_provenance / undeclared_tolerance / ok
    draft     -- turn each real gap into a hash-stable mission draft, written
                 only to a sandboxed proposal directory (never the campaign table)
    unlock    -- when the missing arm lands, re-run the gate and record the
                 withheld -> pass/fail transition with its evidence hash
    backtest  -- G7: accuracy + per-class P/R on a withheld set, with a
                 shuffled-label AUC negative control

Zero domain semantics throughout: families, quantities and provenance field
names are injected by the caller; nothing physical is hard-coded.
"""
from __future__ import annotations

from .contract import (ArmContract, ContractError, REQUIRED_CONTRACT_FIELDS,
                       contract_sha256, validate_contract)
from .registry import ArmsRegistry, registry_sha256
from .diagnose import (GAP_INCOMPLETE_PROVENANCE, GAP_MISSING_ARM, GAP_OK,
                       GAP_TYPES, GAP_UNDECLARED_TOLERANCE, Gap, build_coverage_matrix,
                       diagnose, summarize)
from .draft import (DRAFT_SCHEMA, DraftError, DraftWriter, build_draft,
                    generate_drafts, validate_draft)
from .unlock import append_jsonl, re_adjudicate, verdict_class
from .backtest import auc, run_backtest
from .synthetic import default_registry, make_report

__all__ = [
    "ArmContract", "ContractError", "REQUIRED_CONTRACT_FIELDS",
    "contract_sha256", "validate_contract",
    "ArmsRegistry", "registry_sha256",
    "GAP_MISSING_ARM", "GAP_INCOMPLETE_PROVENANCE", "GAP_UNDECLARED_TOLERANCE",
    "GAP_OK", "GAP_TYPES", "Gap", "build_coverage_matrix", "diagnose", "summarize",
    "DRAFT_SCHEMA", "DraftError", "DraftWriter", "build_draft",
    "generate_drafts", "validate_draft",
    "append_jsonl", "re_adjudicate", "verdict_class",
    "auc", "run_backtest",
    "default_registry", "make_report",
]
