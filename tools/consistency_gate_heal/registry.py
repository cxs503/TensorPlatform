"""Arms registry: the sha256-anchored set of arm contracts a case declares.

The registry is the *expected* side of the consistency gate: it says which
(family, quantity) arms a case is supposed to have, with the tolerance and
provenance each one owes.  The gap diagnoser compares the registry (expected)
against a gate report (observed) to find what is missing or under-documented.

The registry is hash-anchored: :meth:`ArmsRegistry.sha256` is the digest of the
canonical contract set, and it is what a draft and an unlock event cite so that
"the arm that landed" can be matched to "the arm that was promised" without
trusting any prose.  Re-adding the same contract set yields the same digest
(criterion G3 idempotency rests on this).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.services.consistency.metrics import sha256_of

from .contract import ArmContract, ContractError, contract_sha256, validate_contract

__all__ = ["ArmsRegistry", "registry_sha256"]


def registry_sha256(contracts: Sequence[ArmContract]) -> str:
    """Digest of the canonical, key-sorted contract set."""
    recs = [c.to_dict() for c in sorted(contracts, key=lambda c: c.key)]
    return sha256_of(recs)


class ArmsRegistry:
    """An immutable, hash-anchored set of arm contracts."""

    def __init__(self, contracts: Sequence[ArmContract]):
        seen: Dict[Tuple[str, str], ArmContract] = {}
        for c in contracts:
            if c.key in seen:
                raise ContractError(f"duplicate contract for {c.key}")
            seen[c.key] = c
        self._contracts = seen
        self._sha256 = registry_sha256(list(seen.values()))

    # ------------------------------------------------------------------ shape
    @property
    def sha256(self) -> str:
        return self._sha256

    @property
    def contracts(self) -> List[ArmContract]:
        return [self._contracts[k] for k in sorted(self._contracts)]

    def __len__(self) -> int:
        return len(self._contracts)

    def __iter__(self):
        return iter(self.contracts)

    # ---------------------------------------------------------------- lookup
    def get(self, family: str, quantity: str) -> Optional[ArmContract]:
        return self._contracts.get((family, quantity))

    def families(self) -> List[str]:
        return sorted({c.family for c in self._contracts})

    def quantities(self) -> List[str]:
        return sorted({c.quantity for c in self._contracts})

    def contract_for(self, family: str, quantity: str) -> Optional[ArmContract]:
        return self.get(family, quantity)

    # ------------------------------------------------------------- (de)serial
    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": "arms_registry.v1",
            "sha256": self._sha256,
            "contracts": [c.to_dict() for c in self.contracts],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ArmsRegistry":
        contracts = [validate_contract(c) for c in d.get("contracts", [])]
        reg = cls(contracts)
        declared = d.get("sha256")
        if declared and declared != reg.sha256:
            raise ContractError(
                f"registry sha256 mismatch: declared {declared} != computed {reg.sha256}")
        return reg
