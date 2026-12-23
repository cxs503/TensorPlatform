"""Unified mesh representation: structured / unstructured / particle sets.

One vocabulary for the three discretisation families a cross-solver exchange
meets:

* :class:`StructuredMesh` — tensor-product box grid (LBM lattices, FVM boxes);
* :class:`UnstructuredMesh` — 2-D convex polygonal cells (FEM elements);
* :class:`ParticleMesh` — point set with an explicit per-particle measure
  (DEM grains; the measure is the volume each grain represents).

Every family exposes the same four attributes — ``centers``, ``measure``,
``family``, ``dim`` — which is exactly what the mapping operators consume.
Keeping the measure explicit is what makes a 1-D, 2-D and 3-D mesh the same
object to the rest of the package, and what makes a particle set a first-class
mapping target instead of a special case.
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import numpy as np

from tools.field_mapper.geometry import polygon_area, polygon_centroid

__all__ = ["MeshError", "StructuredMesh", "UnstructuredMesh", "ParticleMesh"]


class MeshError(ValueError):
    """Raised when a mesh description is unusable."""


# --------------------------------------------------------------------------- #
# Structured (tensor-product box) grid
# --------------------------------------------------------------------------- #
class StructuredMesh:
    """A regular tensor-product grid of axis-aligned box cells.

    ``shape`` is the cell count per axis, ``lo``/``hi`` the domain corners.
    Cell ``i`` (flat index) has corners derived from the per-axis cell size;
    the measure is the cell volume (area in 2-D, length in 1-D).
    """

    family = "structured"

    def __init__(self, shape: Sequence[int], lo: Sequence[float], hi: Sequence[float],
                 name: str = "structured"):
        shape = [int(s) for s in shape]
        lo = np.asarray(lo, dtype=float).reshape(-1)
        hi = np.asarray(hi, dtype=float).reshape(-1)
        if len(shape) != lo.size or lo.size != hi.size:
            raise MeshError("shape/lo/hi must have the same length")
        if any(s < 1 for s in shape):
            raise MeshError("every axis needs at least one cell")
        if np.any(hi <= lo):
            raise MeshError("structured mesh needs hi > lo on every axis")
        self.shape = shape
        self.dim = lo.size
        self.lo = lo
        self.hi = hi
        self.name = name
        self._cell_lo, self._cell_hi, self._centers, self._measure = self._build()

    def _build(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        n = int(np.prod(self.shape))
        idx = np.indices(self.shape).reshape(self.dim, -1).T  # (n, dim) multi-index
        d = self.hi - self.lo
        dx = d / np.asarray(self.shape, dtype=float)
        lo_c = self.lo + idx * dx
        hi_c = lo_c + dx[None, :]
        centers = 0.5 * (lo_c + hi_c)
        measure = np.prod(dx, axis=None) * np.ones(n)
        return lo_c, hi_c, centers, measure

    # ------------------------------------------------------------- properties
    @property
    def n_cells(self) -> int:
        return int(np.prod(self.shape))

    @property
    def centers(self) -> np.ndarray:
        return self._centers

    @property
    def measure(self) -> np.ndarray:
        return self._measure

    @property
    def cell_lo(self) -> np.ndarray:
        return self._cell_lo

    @property
    def cell_hi(self) -> np.ndarray:
        return self._cell_hi

    @property
    def total_measure(self) -> float:
        return float(self._measure.sum())

    def to_contract_mesh(self) -> dict:
        return {
            "type": "structured",
            "dim": self.dim,
            "n_cells": self.n_cells,
            "shape": list(self.shape),
            "lo": [float(v) for v in self.lo],
            "hi": [float(v) for v in self.hi],
        }


# --------------------------------------------------------------------------- #
# Unstructured convex-polygon mesh (2-D)
# --------------------------------------------------------------------------- #
class UnstructuredMesh:
    """2-D mesh of convex polygonal cells (FEM elements, cut cells)."""

    family = "unstructured"

    def __init__(self, polygons: Sequence[Sequence[Sequence[float]]], name: str = "unstructured"):
        polys: List[np.ndarray] = []
        for p in polygons:
            arr = np.asarray(p, dtype=float)
            if arr.ndim != 2 or arr.shape[1] != 2 or arr.shape[0] < 3:
                raise MeshError("every polygon needs >= 3 (x, y) vertices")
            polys.append(arr)
        if not polys:
            raise MeshError("unstructured mesh needs at least one polygon")
        self.polygons = polys
        self.dim = 2
        self.name = name
        self._measure = np.array([polygon_area(p) for p in polys], dtype=float)
        self._centers = np.array([polygon_centroid(p) for p in polys], dtype=float)
        if np.any(self._measure <= 0.0):
            raise MeshError("every polygon needs positive area")

    @property
    def n_cells(self) -> int:
        return len(self.polygons)

    @property
    def centers(self) -> np.ndarray:
        return self._centers

    @property
    def measure(self) -> np.ndarray:
        return self._measure

    @property
    def total_measure(self) -> float:
        return float(self._measure.sum())

    def to_contract_mesh(self) -> dict:
        return {
            "type": "unstructured",
            "dim": 2,
            "n_cells": self.n_cells,
            "polygons": [[[float(v) for v in row] for row in p] for p in self.polygons],
        }


# --------------------------------------------------------------------------- #
# Particle set (DEM grains)
# --------------------------------------------------------------------------- #
class ParticleMesh:
    """A point set with an explicit per-particle measure.

    For a DEM grain set the measure is the volume each grain represents
    (e.g. the total domain volume divided by the grain count, or a Voronoi
    cell volume).  The measure is what turns the particle set into a
    conservative mapping target: the conserved total is ``Σ f_p · V_p``.
    """

    family = "particles"

    def __init__(self, positions: Sequence[Sequence[float]],
                 volumes: Optional[Sequence[float]] = None, name: str = "particles"):
        pos = np.atleast_2d(np.asarray(positions, dtype=float))
        if pos.shape[0] < 1:
            raise MeshError("particle mesh needs at least one particle")
        if not np.all(np.isfinite(pos)):
            raise MeshError("particle positions must be finite")
        self.positions = pos
        self.dim = pos.shape[1]
        self.name = name
        if volumes is None:
            # uniform partition of the bounding-box measure is the neutral default
            span = pos.max(axis=0) - pos.min(axis=0)
            total = float(np.prod(span)) if self.dim > 1 else float(span.max())
            if total <= 0.0:
                raise MeshError("cannot infer particle volumes from a degenerate set")
            volumes = [total / pos.shape[0]] * pos.shape[0]
        vols = np.asarray(volumes, dtype=float).reshape(-1)
        if vols.size != pos.shape[0]:
            raise MeshError("volumes length must match the particle count")
        if np.any(vols <= 0.0) or not np.all(np.isfinite(vols)):
            raise MeshError("every particle volume must be positive and finite")
        self._measure = vols

    @property
    def n_cells(self) -> int:
        return int(self.positions.shape[0])

    @property
    def centers(self) -> np.ndarray:
        return self.positions

    @property
    def measure(self) -> np.ndarray:
        return self._measure

    @property
    def total_measure(self) -> float:
        return float(self._measure.sum())

    def to_contract_mesh(self) -> dict:
        return {
            "type": "particles",
            "dim": self.dim,
            "n_cells": self.n_cells,
            "positions": [[float(v) for v in row] for row in self.positions],
            "volumes": [float(v) for v in self._measure],
        }


# --------------------------------------------------------------------------- #
# Contract -> mesh
# --------------------------------------------------------------------------- #
def mesh_from_contract(side: dict) -> object:
    """Build a mesh object from a contract ``side`` (``source``/``target``)."""
    mesh = side["mesh"]
    mtype = mesh["type"]
    if mtype == "structured":
        return StructuredMesh(mesh["shape"], mesh["lo"], mesh["hi"],
                              name=side.get("solver_id", "structured"))
    if mtype == "unstructured":
        return UnstructuredMesh(mesh["polygons"], name=side.get("solver_id", "unstructured"))
    if mtype == "particles":
        return ParticleMesh(mesh["positions"], mesh.get("volumes"),
                            name=side.get("solver_id", "particles"))
    raise MeshError(f"unknown mesh type {mtype!r}")
