"""Three synthetic solvers that exercise the exchange contract.

They are deliberately *synthetic* (no domain semantics): three different
discretisation families over the same unit square, standing in for three real
solvers so the contract can be validated across families.

- :class:`LatticeSolver`  -- fine box lattice   (40 x 40), family ``box``;
- :class:`VolumeSolver`   -- coarse box volume   (20 x 20), family ``box``;
- :class:`ElementSolver`  -- coarse quad element (10 x 10), family ``polygon``.

Each solver owns a mesh, declares a :class:`FieldExchangeContract` (its
interface), and can ``export`` a payload (mesh + fields + BCs) or ``import`` a
payload (validate it against its own contract).  The exchanged field is a
smooth synthetic profile so that any measured conservation error is attributable
to the exchange operator, not to a discontinuous source.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

from .contract import (
    CONTRACT_VERSION,
    BoundaryCondition,
    FieldExchangeContract,
    FieldSpec,
    MeshSpec,
)
from .validator import ContractValidator, ValidationResult


def _smooth_profile(centers: np.ndarray) -> np.ndarray:
    """A smooth, strictly positive synthetic field on the unit square."""
    x = centers[:, 0]
    y = centers[:, 1]
    return 2.0 + np.sin(np.pi * x) * np.cos(np.pi * y)


class _BaseSolver:
    """Common plumbing: mesh, contract, export/import."""

    solver_id: str = "solver"

    def __init__(self, mesh: MeshSpec, bounds: tuple = (0.0, 10.0)):
        self.mesh = mesh
        self._bounds = bounds
        self._validator = ContractValidator()

    # -- interface -----------------------------------------------------------
    def contract(self) -> FieldExchangeContract:
        """The exchange interface this solver exposes."""
        return FieldExchangeContract(
            contract_version=CONTRACT_VERSION,
            solver_id=self.solver_id,
            mesh=self.mesh,
            fields=[
                FieldSpec(name="q", law="density", units="-", bounds=self._bounds),
                FieldSpec(name="e", law="extensive", units="-"),
            ],
            boundary_conditions=self._boundary_conditions(),
            metadata={"family": self.mesh.family, "n_cells": self.mesh.n_cells},
        )

    def _boundary_conditions(self) -> List[BoundaryCondition]:
        """Pin the four corner cells (dirichlet) -- a minimal, valid BC set."""
        n = self.mesh.n_cells
        corners = [0, n - 1, n // 2 - 1, n // 2]
        return [
            BoundaryCondition(name="corner_pin", kind="dirichlet", cells=corners, value=2.0)
        ]

    # -- data ----------------------------------------------------------------
    def initial_field(self) -> Dict[str, List[float]]:
        """The synthetic field this solver 'computed' on its own mesh."""
        centers = np.asarray(self.mesh.centers, dtype=float)
        q = _smooth_profile(centers)
        measure = np.asarray(self.mesh.measure, dtype=float)
        e = q * measure  # cell-integrated companion quantity
        return {"q": [float(v) for v in q], "e": [float(v) for v in e]}

    def export(self) -> Dict[str, Any]:
        """Hand over mesh + fields + BCs as a serialisable payload."""
        return {
            "solver_id": self.solver_id,
            "mesh": self.mesh.to_dict(),
            "fields": self.initial_field(),
            "boundary_conditions": [bc.to_dict() for bc in self.contract().boundary_conditions],
            "metadata": {"exported_by": self.solver_id},
        }

    def import_(self, payload: Dict[str, Any]) -> ValidationResult:
        """Receive a payload and check it against this solver's contract."""
        return self._validator.validate_payload(payload, self.contract())


def _box_mesh(nx: int, ny: int, name: str) -> MeshSpec:
    """Structured box mesh of the unit square."""
    xs = np.linspace(0.0, 1.0, nx + 1)
    ys = np.linspace(0.0, 1.0, ny + 1)
    lo = np.array([[x, y] for x in xs[:-1] for y in ys[:-1]])
    hi = np.array([[x, y] for x in xs[1:] for y in ys[1:]])
    measure = np.prod(hi - lo, axis=1)
    centers = 0.5 * (lo + hi)
    return MeshSpec(
        family="box",
        dim=2,
        n_cells=lo.shape[0],
        measure=[float(v) for v in measure],
        centers=[[float(v) for v in row] for row in centers],
        lo=[[float(v) for v in row] for row in lo],
        hi=[[float(v) for v in row] for row in hi],
        name=name,
    )


def _quad_polygon_mesh(nx: int, ny: int, name: str) -> MeshSpec:
    """Structured convex-quad polygon mesh of the unit square."""
    xs = np.linspace(0.0, 1.0, nx + 1)
    ys = np.linspace(0.0, 1.0, ny + 1)
    polygons: List[List[List[float]]] = []
    centers: List[List[float]] = []
    measure: List[float] = []
    for i in range(nx):
        for j in range(ny):
            x0, x1 = xs[i], xs[i + 1]
            y0, y1 = ys[j], ys[j + 1]
            # counter-clockwise quad
            quad = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            polygons.append(quad)
            centers.append([0.5 * (x0 + x1), 0.5 * (y0 + y1)])
            measure.append((x1 - x0) * (y1 - y0))
    return MeshSpec(
        family="polygon",
        dim=2,
        n_cells=len(polygons),
        measure=measure,
        centers=centers,
        polygons=polygons,
        name=name,
    )


class LatticeSolver(_BaseSolver):
    """Fine box lattice (40 x 40)."""

    solver_id = "lattice_solver"

    def __init__(self, nx: int = 40, ny: int = 40):
        super().__init__(_box_mesh(nx, ny, name="lattice_40x40"))


class VolumeSolver(_BaseSolver):
    """Coarse box volume (20 x 20)."""

    solver_id = "volume_solver"

    def __init__(self, nx: int = 20, ny: int = 20):
        super().__init__(_box_mesh(nx, ny, name="volume_20x20"))


class ElementSolver(_BaseSolver):
    """Coarse convex-quad element mesh (10 x 10)."""

    solver_id = "element_solver"

    def __init__(self, nx: int = 10, ny: int = 10):
        super().__init__(_quad_polygon_mesh(nx, ny, name="element_10x10"))
