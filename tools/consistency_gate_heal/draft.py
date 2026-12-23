"""Task generator: turn classified gaps into hash-stable mission drafts.

A *draft* is the queued, not-yet-dispatched work item that closes one gap.  It
carries the full arm contract (so the provider knows exactly what to produce),
a machine-checkable acceptance block (the gate must be able to re-adjudicate
once the arm lands), and a deterministic digest so that re-running the loop on
the same gap yields the *same* draft (criterion G3 idempotency).

Dual track (criterion G5): a draft is written to a *proposal* directory by
default.  The :class:`DraftWriter` is the only write path and it is
sandboxed -- it refuses to write anywhere outside its base directory, which is
the mechanical negative control that the loop can never reach the campaign
table (or any other live store) through this module.

Fail-closed (criterion G2): :func:`validate_draft` rejects a draft that is
missing any required field, so a malformed draft can never be queued.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Sequence

from backend.services.consistency.metrics import sha256_of

from .contract import ArmContract, validate_contract
from .diagnose import GAP_OK, Gap

__all__ = [
    "DRAFT_SCHEMA",
    "REQUIRED_DRAFT_FIELDS",
    "DraftError",
    "build_draft",
    "validate_draft",
    "generate_drafts",
    "DraftWriter",
]

DRAFT_SCHEMA = "gate_heal_draft.v1"

# A draft is only queue-able if every one of these is present and well-typed.
REQUIRED_DRAFT_FIELDS: tuple = (
    "draft_id", "schema", "case_id", "gap_type", "family", "quantity",
    "contract", "contract_sha256", "goal", "acceptance", "provider_repo",
    "track", "sha256",
)


class DraftError(ValueError):
    """Raised when a draft is structurally unusable (fail-closed)."""


def _draft_id(case_id: str, contract: ArmContract, gap_type: str) -> str:
    """Deterministic id: case + contract anchor + gap type (no clock, no rand)."""
    return sha256_of({"case": case_id, "contract": contract.sha256(),
                      "gap": gap_type})[:16]


def build_draft(gap: Gap, case_id: str, track: str = "proposal") -> Dict[str, Any]:
    """Build one draft for one non-``ok`` gap.

    The goal string embeds the contract fields (family / quantity / tolerance /
    provenance / provider) so a human or a downstream planner can read the
    obligation without re-deriving it; the ``acceptance`` block is the
    machine-checkable part (the gate re-adjudicates, the tolerance and
    provenance must hold).
    """
    if gap.gap_type == GAP_OK:
        raise DraftError("an 'ok' cell has no gap to draft")
    c = gap.contract
    if c is None:
        raise DraftError(f"gap for {gap.family}/{gap.quantity} has no contract")

    contract_dict = c.to_dict()
    draft_id = _draft_id(case_id, c, gap.gap_type)
    goal = (
        f"Supply arm for case '{case_id}': family '{c.family}' must report "
        f"quantity '{c.quantity}' within tolerance {c.tolerance}, carrying "
        f"provenance {list(c.provenance_required)}, provided by repo "
        f"'{c.provider_repo}'. Gap type: {gap.gap_type}."
    )
    acceptance = {
        "gate_readjudicates": True,
        "tolerance": c.tolerance,
        "provenance_required": list(c.provenance_required),
        "expected_gap_type": gap.gap_type,
    }
    body = {
        "draft_id": draft_id,
        "schema": DRAFT_SCHEMA,
        "case_id": case_id,
        "gap_type": gap.gap_type,
        "family": c.family,
        "quantity": c.quantity,
        "contract": contract_dict,
        "contract_sha256": c.sha256(),
        "goal": goal,
        "acceptance": acceptance,
        "provider_repo": c.provider_repo,
        "track": track,
    }
    body["sha256"] = sha256_of(body)
    return body


def validate_draft(draft: Any) -> Dict[str, Any]:
    """Fail-closed schema check for a draft (criterion G2).

    Every required field must be present and well-typed, the embedded contract
    must itself validate, the contract anchor must match the embedded contract,
    and the draft digest must match its body.  Any violation raises
    :class:`DraftError`.
    """
    if not isinstance(draft, dict):
        raise DraftError("draft must be a JSON object")
    missing = [k for k in REQUIRED_DRAFT_FIELDS if k not in draft]
    if missing:
        raise DraftError(f"draft missing required field(s): {missing}")
    if draft["schema"] != DRAFT_SCHEMA:
        raise DraftError(f"draft.schema must be {DRAFT_SCHEMA}")
    if draft["track"] not in ("proposal", "dispatch"):
        raise DraftError("draft.track must be 'proposal' or 'dispatch'")
    # the embedded contract must be a valid contract (re-validate, do not trust)
    contract = validate_contract(draft["contract"])
    if draft["contract_sha256"] != contract.sha256():
        raise DraftError("draft.contract_sha256 does not match embedded contract")
    # digest must match the body (tamper / truncation guard)
    body = {k: v for k, v in draft.items() if k != "sha256"}
    if sha256_of(body) != draft["sha256"]:
        raise DraftError("draft.sha256 does not match draft body")
    return draft


def generate_drafts(gaps: Sequence[Gap], case_id: str,
                    track: str = "proposal") -> List[Dict[str, Any]]:
    """Build + validate a draft for every non-``ok`` gap (deduplicated).

    Dedup is by ``draft_id``: if the same (case, contract, gap_type) appears
    twice, only one draft is emitted -- this is what keeps ``|drafts|`` stable
    across re-runs (criterion G3).
    """
    out: List[Dict[str, Any]] = []
    seen = set()
    for gap in gaps:
        if not gap.is_gap:
            continue
        d = build_draft(gap, case_id, track=track)
        validate_draft(d)
        if d["draft_id"] in seen:
            continue
        seen.add(d["draft_id"])
        out.append(d)
    return out


class DraftWriter:
    """The *only* write path for drafts -- sandboxed to a base directory.

    ``base_dir`` is the proposal (or dispatch) draft directory.  Every write is
    resolved and checked to stay inside it; a path that escapes (``..``, an
    absolute path, a symlink out) raises :class:`DraftError`.  This is the
    mechanical guarantee behind criterion G5: the loop's drafts can land in the
    draft directory and nowhere else, so they can never mutate the campaign
    table or any other live store.
    """

    def __init__(self, base_dir: "str | Path"):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe(self, name: str) -> Path:
        if not name or name.startswith((".", "/")) or ".." in Path(name).parts:
            raise DraftError(f"unsafe draft name: {name!r}")
        p = (self.base_dir / name).resolve()
        if p != self.base_dir and self.base_dir not in p.parents:
            raise DraftError(f"refusing to write outside draft dir: {name}")
        return p

    def write(self, draft: Dict[str, Any]) -> Path:
        validate_draft(draft)
        p = self._safe(f"{draft['draft_id']}.json")
        p.write_text(json.dumps(draft, sort_keys=True, indent=2, ensure_ascii=False),
                     encoding="utf-8")
        return p

    def write_all(self, drafts: Sequence[Dict[str, Any]]) -> List[Path]:
        return [self.write(d) for d in drafts]
