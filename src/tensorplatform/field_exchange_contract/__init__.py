"""Cross-solver field exchange contract (domain-neutral).

This package defines the *interface* through which two solvers hand a field to
each other, and a *validator* that decides whether a handed-over payload honours
that interface.  It deliberately sits on top of :mod:`tools.field_mapper` (the
conservative mapping operator) and adds nothing physical: cells are boxes or
convex polygons, fields carry a declared conservation law, and every tolerance
arrives from the caller.

Public surface
--------------
- :class:`FieldExchangeContract` / :class:`MeshSpec` / :class:`FieldSpec` /
  :class:`BoundaryCondition`  -- the exchange interface (mesh + fields + BCs).
- :class:`ContractValidator` / :class:`ValidationResult` / :class:`Violation`
  -- machine-checkable conformance of a payload to a contract.
- :class:`FieldExchange` / :class:`ExchangeResult` -- perform a validated,
  conservative exchange and report per-field conservation error.
- :class:`LatticeSolver` / :class:`VolumeSolver` / :class:`ElementSolver` --
  three synthetic solvers (box-fine / box-coarse / polygon) used to exercise
  the contract across three different discretisation families.
- :func:`payload_to_json` / :func:`payload_from_json` -- the wire format.

Nothing here knows what a field means physically; the three solvers are
synthetic stand-ins so the contract can be exercised without any domain
semantics leaking into the platform.
"""

from .contract import (
    BoundaryCondition,
    FieldExchangeContract,
    FieldSpec,
    MeshSpec,
)
from .validator import ContractValidator, ValidationCheck, ValidationResult, Violation
from .exchange import ExchangeResult, FieldExchange
from .solvers import ElementSolver, LatticeSolver, VolumeSolver
from .io import payload_from_dict, payload_from_json, payload_to_dict, payload_to_json

__all__ = [
    "BoundaryCondition",
    "FieldExchangeContract",
    "FieldSpec",
    "MeshSpec",
    "ContractValidator",
    "ValidationCheck",
    "ValidationResult",
    "Violation",
    "ExchangeResult",
    "FieldExchange",
    "LatticeSolver",
    "VolumeSolver",
    "ElementSolver",
    "payload_to_dict",
    "payload_from_dict",
    "payload_to_json",
    "payload_from_json",
]
