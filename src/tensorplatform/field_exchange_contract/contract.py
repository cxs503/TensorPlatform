"""Field exchange contract: the interface a solver must expose to hand a field over.

A :class:`FieldExchangeContract` is a serialisable description of *what* a
solver is willing to give and take:

- ``mesh``  -- the discretisation the fields live on (box or convex-polygon
  cells, explicit measure, cell centres);
- ``fields``-- the field quantities, each with a declared conservation law
  (``density`` / ``extensive`` / ``scalar``) and optional physical bounds;
- ``boundary_conditions`` -- named conditions attached to specific cells.

The contract is pure data (``to_dict`` / ``from_dict``) so it can travel as
JSON between processes.  It carries no physical meaning and no thresholds:
bounds are *declared* by the exporting solver and checked by the validator,
they are not baked in here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

CONTRACT_VERSION = "xfe-contract/1"

#: Conservation laws a field may declare (mirrors ``tools.field_mapper.MapLaw``).
FIELD_LAWS = ("density", "extensive", "scalar")

#: Cell families the contract understands (mirrors ``tools.field_mapper``).
MESH_FAMILIES = ("box", "polygon")

#: Boundary-condition kinds.
BC_KINDS = ("dirichlet", "neumann", "periodic")


@dataclass
class MeshSpec:
    """Discretisation a field lives on.

    ``family="box"``     -> ``lo``/``hi`` are ``(n, d)`` arrays, ``measure`` is
                            the per-cell volume/area/length.
    ``family="polygon"`` -> ``polygons`` is a list of ``(k, d)`` vertex arrays
                            (convex), ``measure`` is the per-cell area/length.
    ``centers`` is always present (``(n, d)``) and is what nearest-neighbour
    operators and diagnostics use.
    """

    family: str
    dim: int
    n_cells: int
    measure: List[float]
    centers: List[List[float]]
    lo: Optional[List[List[float]]] = None
    hi: Optional[List[List[float]]] = None
    polygons: Optional[List[List[List[float]]]] = None
    name: str = "mesh"

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "family": self.family,
            "dim": self.dim,
            "n_cells": self.n_cells,
            "measure": list(self.measure),
            "centers": [list(c) for c in self.centers],
            "name": self.name,
        }
        if self.lo is not None:
            d["lo"] = [list(r) for r in self.lo]
        if self.hi is not None:
            d["hi"] = [list(r) for r in self.hi]
        if self.polygons is not None:
            d["polygons"] = [[[float(v) for v in vert] for vert in poly] for poly in self.polygons]
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MeshSpec":
        return cls(
            family=str(d["family"]),
            dim=int(d["dim"]),
            n_cells=int(d["n_cells"]),
            measure=[float(x) for x in d["measure"]],
            centers=[[float(x) for x in row] for row in d["centers"]],
            lo=[[float(x) for x in row] for row in d["lo"]] if d.get("lo") is not None else None,
            hi=[[float(x) for x in row] for row in d["hi"]] if d.get("hi") is not None else None,
            polygons=(
                [[[float(v) for v in vert] for vert in poly] for poly in d["polygons"]]
                if d.get("polygons") is not None
                else None
            ),
            name=str(d.get("name", "mesh")),
        )


@dataclass
class FieldSpec:
    """One exchanged field quantity.

    ``law`` declares how the value relates to the conserved total:

    - ``density``   value per unit measure; conserved total is ``sum(f * V)``;
    - ``extensive`` value already integrated over the cell; total is ``sum(f)``;
    - ``scalar``    intensive point value; *not* conserved (the validator only
                    checks finiteness/bounds, never a sum constraint).

    ``bounds`` (optional ``[lo, hi]``) is a physical admissibility window the
    exporting solver declares; the validator rejects values outside it.
    """

    name: str
    law: str
    units: str = "-"
    bounds: Optional[Tuple[float, float]] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {"name": self.name, "law": self.law, "units": self.units}
        if self.bounds is not None:
            d["bounds"] = [float(self.bounds[0]), float(self.bounds[1])]
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FieldSpec":
        bounds = d.get("bounds")
        return cls(
            name=str(d["name"]),
            law=str(d["law"]),
            units=str(d.get("units", "-")),
            bounds=(float(bounds[0]), float(bounds[1])) if bounds is not None else None,
        )


@dataclass
class BoundaryCondition:
    """A named condition attached to a set of cells.

    ``cells`` are indices into the mesh; ``value`` is a number (dirichlet /
    neumann) or the string ``"periodic"`` marker (periodic carries no value).
    """

    name: str
    kind: str
    cells: List[int]
    value: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "cells": [int(c) for c in self.cells],
            "value": None if self.value is None else float(self.value),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "BoundaryCondition":
        return cls(
            name=str(d["name"]),
            kind=str(d["kind"]),
            cells=[int(c) for c in d["cells"]],
            value=None if d.get("value") is None else float(d["value"]),
        )


@dataclass
class FieldExchangeContract:
    """The full exchange interface: mesh + fields + boundary conditions."""

    contract_version: str
    solver_id: str
    mesh: MeshSpec
    fields: List[FieldSpec]
    boundary_conditions: List[BoundaryCondition] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "solver_id": self.solver_id,
            "mesh": self.mesh.to_dict(),
            "fields": [f.to_dict() for f in self.fields],
            "boundary_conditions": [b.to_dict() for b in self.boundary_conditions],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FieldExchangeContract":
        return cls(
            contract_version=str(d.get("contract_version", CONTRACT_VERSION)),
            solver_id=str(d["solver_id"]),
            mesh=MeshSpec.from_dict(d["mesh"]),
            fields=[FieldSpec.from_dict(f) for f in d.get("fields", [])],
            boundary_conditions=[BoundaryCondition.from_dict(b) for b in d.get("boundary_conditions", [])],
            metadata=dict(d.get("metadata", {})),
        )
