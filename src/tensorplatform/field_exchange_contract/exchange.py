"""Perform a validated, conservative field exchange between two solvers.

The exchange is the *use* of the contract: a source solver hands a payload to a
destination solver, and :class:`FieldExchange`

1. validates the source payload against the source contract;
2. maps every contracted field onto the destination mesh with the
   :class:`tools.field_mapper.ConservativeMap` ``overlap`` operator (conservative
   by construction when the destination tiles the source domain);
3. validates the reconstructed destination payload against the destination
   contract;
4. reports the per-field conservation error (measured, never asserted).

No threshold is baked in: the caller compares ``max_conservation_error`` against
its own tolerance.  The operator is a convex redistribution, so it preserves the
declared bounds and creates no new extrema -- which is what lets the destination
contract's bound checks keep passing after the map.

Mesh unification
----------------
The mapping operator's exact-overlap path is defined on convex polygons.  Box
cells are therefore lifted to axis-aligned quads before the map is built, so a
box<->polygon exchange uses the same conservative operator as a polygon<->polygon
one.  (The box<->box fast path is left to the operator; lifting to quads is exact
for axis-aligned boxes, so no accuracy is lost.)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

import numpy as np

from tools.field_mapper import (
    CellSet,
    ConservativeMap,
    Correction,
    MapLaw,
    conserved_total,
)

from .contract import FieldExchangeContract, MeshSpec
from .validator import ContractValidator, ValidationResult


def _box_to_quads(lo: np.ndarray, hi: np.ndarray) -> List[np.ndarray]:
    """Lift axis-aligned boxes to counter-clockwise quads (exact for boxes)."""
    quads = []
    for i in range(lo.shape[0]):
        x0, y0 = lo[i]
        x1, y1 = hi[i]
        quads.append(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=float))
    return quads


def meshspec_to_cellset(mesh: MeshSpec) -> CellSet:
    """Build the mapping-side :class:`CellSet` from a contract :class:`MeshSpec`.

    Always returns a convex-polygon cell family so every exchange (box<->box,
    box<->polygon, polygon<->polygon) runs through the same exact-overlap
    operator.
    """
    if mesh.family == "box":
        lo = np.asarray(mesh.lo, dtype=float)
        hi = np.asarray(mesh.hi, dtype=float)
        return CellSet.from_polygons(_box_to_quads(lo, hi), name=mesh.name)
    if mesh.family == "polygon":
        polys = [np.asarray(p, dtype=float) for p in mesh.polygons]
        return CellSet.from_polygons(polys, name=mesh.name)
    raise ValueError(f"unknown mesh family {mesh.family!r}")


def cellset_to_meshspec(cs: CellSet) -> MeshSpec:
    """Inverse of :func:`meshspec_to_cellset` (for building the destination payload)."""
    if cs.family == "box":
        return MeshSpec(
            family="box",
            dim=cs.dim,
            n_cells=cs.n_cells,
            measure=[float(v) for v in cs.measure],
            centers=[[float(v) for v in row] for row in cs.centers],
            lo=[[float(v) for v in row] for row in cs.lo],
            hi=[[float(v) for v in row] for row in cs.hi],
            name=cs.name,
        )
    return MeshSpec(
        family="polygon",
        dim=cs.dim,
        n_cells=cs.n_cells,
        measure=[float(v) for v in cs.measure],
        centers=[[float(v) for v in row] for row in cs.centers],
        polygons=[[[float(v) for v in vert] for vert in poly] for poly in cs.polygons],
        name=cs.name,
    )


@dataclass
class ExchangeResult:
    """Outcome of one source->destination exchange."""

    ok: bool
    source_solver: str
    dest_solver: str
    source_validation: ValidationResult
    dest_validation: ValidationResult
    conservation: Dict[str, float] = field(default_factory=dict)
    max_conservation_error: float = 0.0
    contract_pass: bool = False
    dest_payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "source_solver": self.source_solver,
            "dest_solver": self.dest_solver,
            "contract_pass": self.contract_pass,
            "max_conservation_error": self.max_conservation_error,
            "conservation": dict(self.conservation),
            "source_validation": self.source_validation.to_dict(),
            "dest_validation": self.dest_validation.to_dict(),
        }


class FieldExchange:
    """Validated conservative exchange between two contracted solvers."""

    def __init__(self, validator: ContractValidator | None = None, operator: str = "overlap"):
        self.validator = validator or ContractValidator()
        self.operator = operator

    def exchange(
        self,
        source_payload: Dict[str, Any],
        source_contract: FieldExchangeContract,
        dest_contract: FieldExchangeContract,
    ) -> ExchangeResult:
        # 1. source must honour its own contract
        src_val = self.validator.validate_payload(source_payload, source_contract)

        src_mesh = MeshSpec.from_dict(source_payload["mesh"])
        dst_mesh = dest_contract.mesh
        if src_mesh.dim != dst_mesh.dim:
            raise ValueError(
                f"dimension mismatch: source {src_mesh.dim}-D vs destination {dst_mesh.dim}-D"
            )

        src_cs = meshspec_to_cellset(src_mesh)
        dst_cs = meshspec_to_cellset(dst_mesh)
        cmap = ConservativeMap(src_cs, dst_cs, operator=self.operator)

        # 2. map every contracted field (conservative by construction)
        conservation: Dict[str, float] = {}
        dest_fields: Dict[str, List[float]] = {}
        for spec in source_contract.fields:
            values = np.asarray(source_payload["fields"][spec.name], dtype=float).reshape(-1)
            law = MapLaw(spec.law)
            mapped = cmap.apply(values, law=law, correction=Correction.NONE)
            total_src = conserved_total(values, src_cs.measure, law)
            total_dst = conserved_total(mapped, dst_cs.measure, law)
            denom = max(abs(total_src), np.finfo(float).tiny)
            conservation[spec.name] = abs(total_dst - total_src) / denom
            dest_fields[spec.name] = [float(v) for v in mapped]

        # 3. destination payload must honour the destination contract
        dest_payload: Dict[str, Any] = {
            "solver_id": dest_contract.solver_id,
            "mesh": dst_mesh.to_dict(),
            "fields": dest_fields,
            "boundary_conditions": [bc.to_dict() for bc in dest_contract.boundary_conditions],
            "metadata": {
                "exchanged_from": source_contract.solver_id,
                "operator": self.operator,
                "source_metadata": dict(source_payload.get("metadata", {})),
            },
        }
        dst_val = self.validator.validate_payload(dest_payload, dest_contract)

        max_err = max(conservation.values()) if conservation else 0.0
        contract_pass = src_val.ok and dst_val.ok
        ok = contract_pass
        return ExchangeResult(
            ok=ok,
            source_solver=source_contract.solver_id,
            dest_solver=dest_contract.solver_id,
            source_validation=src_val,
            dest_validation=dst_val,
            conservation=conservation,
            max_conservation_error=max_err,
            contract_pass=contract_pass,
            dest_payload=dest_payload,
        )
