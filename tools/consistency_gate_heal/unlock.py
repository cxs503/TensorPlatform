"""Re-adjudication trigger: turn a ``withheld`` verdict into a pass/fail.

The consistency gate reports ``withheld`` when it cannot adjudicate (too few
arms, or a required family is absent).  That used to be a *terminal* state --
the case sat there forever.  The trigger makes it a *queue*: once the missing
arm's artifact lands, the trigger (a) validates the new arm against its
contract, (b) re-runs the gate, and (c) records an audit event carrying the
before/after verdict and the evidence hash (criterion G4).

The verdict is collapsed to a three-way class so the unlock is unambiguous:

``pass``      consistent / acceptable -- the arms now agree within band.
``fail``      inconsistent / acceptable_undeclared -- the arms now disagree, or
              the deviation is not declared (a fail, not a pass).
``withheld``  still not adjudicable.

An unlock is exactly the transition ``withheld -> (pass | fail)``.  If the new
arm is under-documented (missing a contract-required provenance field) the
trigger reports the issue and does *not* claim an unlock (fail-closed): a gate
that cannot trust the new evidence must not be told the case is closed.

Zero domain semantics: families, quantities and provenance field names are
injected; the trigger only compares them.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from backend.services.consistency.gate import ConsistencyGate

from .registry import ArmsRegistry

__all__ = ["verdict_class", "re_adjudicate", "append_jsonl"]

_PASS = ("consistent", "acceptable")
_FAIL = ("inconsistent", "acceptable_undeclared")


def _utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def verdict_class(verdict: str) -> str:
    """Collapse the gate's five-way verdict to pass / fail / withheld."""
    if verdict in _PASS:
        return "pass"
    if verdict in _FAIL:
        return "fail"
    return "withheld"


def append_jsonl(path: "str | Path", record: Dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def _provenance_issues(arms: Sequence[Dict[str, Any]], registry: ArmsRegistry) -> List[Dict[str, Any]]:
    """Contract check on the *new* arms: every (family, quantity) they carry must
    have all contract-required provenance fields present and non-blank."""
    issues: List[Dict[str, Any]] = []
    for arm in arms:
        fam = arm.get("solver_family")
        prov = arm.get("provenance") or {}
        for qty in (arm.get("quantities") or {}):
            contract = registry.get(fam, qty)
            if contract is None:
                continue
            missing = [f for f in contract.provenance_required
                       if not str(prov.get(f, "")).strip()]
            if missing:
                issues.append({"arm_id": arm.get("arm_id"), "family": fam,
                               "quantity": qty, "missing_provenance": missing})
    return issues


def re_adjudicate(config: Dict[str, Any],
                  arms_before: Sequence[Dict[str, Any]],
                  arms_after: Sequence[Dict[str, Any]],
                  registry: ArmsRegistry,
                  log_path: Optional["str | Path"] = None) -> Dict[str, Any]:
    """Re-run the gate with the supplemented arms and record the transition.

    Returns the audit event.  ``unlocked`` is True iff the case moved from
    ``withheld`` to ``pass`` or ``fail`` *and* the new arms are fully
    traceable per their contracts.
    """
    gate = ConsistencyGate(config)
    report_before = gate.run(list(arms_before))
    report_after = gate.run(list(arms_after))

    before_ids = {a.get("arm_id") for a in arms_before}
    added = [a for a in arms_after if a.get("arm_id") not in before_ids]
    prov_issues = _provenance_issues(added, registry)

    before_class = verdict_class(report_before["verdict"])
    after_class = verdict_class(report_after["verdict"])
    unlocked = (before_class == "withheld"
                and after_class in ("pass", "fail")
                and not prov_issues)

    event = {
        "case_id": config.get("case_id"),
        "before_verdict": report_before["verdict"],
        "after_verdict": report_after["verdict"],
        "before_class": before_class,
        "after_class": after_class,
        "unlocked": unlocked,
        "added_arms": [a.get("arm_id") for a in added],
        "provenance_issues": prov_issues,
        "before_hash": report_before.get("sha256"),
        "evidence_hash": report_after.get("sha256"),
        "timestamp": _utc(),
    }
    if log_path is not None:
        append_jsonl(log_path, event)
    return event
