"""Arm contract: the machine-checkable promise a solver arm must keep.

An *arm* is one solver run that feeds the consistency gate.  A *contract* is the
declared, hash-anchored promise that lets the self-healing loop (a) tell a
genuinely missing arm from an arm that is present but under-documented, and
(b) re-adjudicate a gate verdict once the promised evidence lands.

Zero domain semantics: a contract names a *family* (a solver class), a
*quantity* (a scalar the gate compares), a *tolerance*, the *provenance fields*
that must be present, and the *provider repo* that owes the arm.  None of these
carry physical meaning -- the same contract shape governs a synthetic scalar as
it would a real one.  The caller injects the names; this module never invents
them.

Fail-closed discipline: :func:`validate_contract` raises on *any* missing or
malformed required field.  A contract that cannot be validated is a contract
that cannot be trusted, and the loop must not draft work from it (criterion G2).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from backend.services.consistency.metrics import sha256_of

__all__ = [
    "REQUIRED_CONTRACT_FIELDS",
    "ArmContract",
    "ContractError",
    "contract_sha256",
    "validate_contract",
]

# The five fields a contract must carry.  Missing any one of them makes the
# contract unusable (fail-closed) -- this is the G2 "required field" set.
REQUIRED_CONTRACT_FIELDS: Tuple[str, ...] = (
    "family",
    "quantity",
    "tolerance",
    "provenance_required",
    "provider_repo",
)


class ContractError(ValueError):
    """Raised when a contract record is structurally unusable (fail-closed)."""


@dataclass(frozen=True)
class ArmContract:
    """A hash-anchored promise for one (family, quantity) arm."""

    family: str
    quantity: str
    tolerance: float
    provenance_required: Tuple[str, ...]
    provider_repo: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "family": self.family,
            "quantity": self.quantity,
            "tolerance": float(self.tolerance),
            "provenance_required": list(self.provenance_required),
            "provider_repo": self.provider_repo,
        }

    @property
    def key(self) -> Tuple[str, str]:
        """Identity of the arm: (family, quantity)."""
        return (self.family, self.quantity)

    def sha256(self) -> str:
        return contract_sha256(self)


def contract_sha256(contract: "ArmContract | Dict[str, Any]") -> str:
    """sha256 of the canonical contract record (the anchor the loop trusts)."""
    if isinstance(contract, ArmContract):
        return sha256_of(contract.to_dict())
    return sha256_of(_normalise(contract))


def _normalise(d: Dict[str, Any]) -> Dict[str, Any]:
    """Project a raw record onto the required fields (order-insensitive)."""
    return {
        "family": d["family"],
        "quantity": d["quantity"],
        "tolerance": float(d["tolerance"]),
        "provenance_required": list(d["provenance_required"]),
        "provider_repo": d["provider_repo"],
    }


def validate_contract(record: Any) -> ArmContract:
    """Validate a raw contract record; raise :class:`ContractError` if unusable.

    Fail-closed: every required field must be present and well-typed.  A
    non-positive tolerance, an empty provenance list, or a blank family/quantity
    all reject -- a contract that cannot be checked is not a contract.
    """
    if not isinstance(record, dict):
        raise ContractError("contract must be a JSON object")
    missing = [k for k in REQUIRED_CONTRACT_FIELDS if k not in record]
    if missing:
        raise ContractError(f"contract missing required field(s): {missing}")

    family = record["family"]
    quantity = record["quantity"]
    provider_repo = record["provider_repo"]
    for name, val in (("family", family), ("quantity", quantity),
                     ("provider_repo", provider_repo)):
        if not isinstance(val, str) or not val.strip():
            raise ContractError(f"contract.{name} must be a non-empty string")

    tol = record["tolerance"]
    if isinstance(tol, bool) or not isinstance(tol, (int, float)):
        raise ContractError("contract.tolerance must be numeric")
    tol = float(tol)
    if not (0.0 < tol <= 1.0):
        raise ContractError("contract.tolerance must be in (0, 1]")

    prov = record["provenance_required"]
    if not isinstance(prov, (list, tuple)) or not prov:
        raise ContractError("contract.provenance_required must be a non-empty list")
    for p in prov:
        if not isinstance(p, str) or not p.strip():
            raise ContractError("contract.provenance_required entries must be non-empty strings")

    return ArmContract(
        family=family.strip(),
        quantity=quantity.strip(),
        tolerance=tol,
        provenance_required=tuple(p.strip() for p in prov),
        provider_repo=provider_repo.strip(),
    )
