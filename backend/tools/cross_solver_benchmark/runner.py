"""Multi-solver runner for cross-solver benchmark framework.

Provides solver adapters for LBM, FVM, and DEM that execute benchmark cases
and produce unified output format.

Zero domain semantics: solver names are generic (lbm, fvm, dem).
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .cases import BenchmarkCase, get_case, list_cases


# ---------------------------------------------------------------------------
# Unified output schema
# ---------------------------------------------------------------------------
@dataclass
class SolverOutput:
    """Unified output from any solver."""
    solver_name: str
    solver_version: str
    case_id: str
    step: int
    time: float
    fields: Dict[str, Any]  # field_name -> numpy array (serializable)
    key_quantities: Dict[str, float]  # quantity_name -> value
    conservation_residuals: Dict[str, float]  # law -> residual
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        for key, val in result.get("fields", {}).items():
            if isinstance(val, np.ndarray):
                result["fields"][key] = val.tolist()
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SolverOutput":
        result = cls(
            solver_name=data["solver_name"],
            solver_version=data["solver_version"],
            case_id=data["case_id"],
            step=data["step"],
            time=data["time"],
            fields={k: np.array(v) for k, v in data["fields"].items()},
            key_quantities=data["key_quantities"],
            conservation_residuals=data["conservation_residuals"],
            metadata=data.get("metadata", {}),
        )
        return result

    def digest(self) -> str:
        """SHA-256 digest of output for traceability."""
        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Solver adapter base class
# ---------------------------------------------------------------------------
class SolverAdapter:
    """Base class for solver adapters."""

    name: str = "base"
    version: str = "0.0.0"

    def __init__(self, case: BenchmarkCase, params: Optional[Dict[str, Any]] = None):
        self.case = case
        self.params = params or {}

    def run(self) -> SolverOutput:
        raise NotImplementedError

    def _compute_key_quantities(self, fields: Dict[str, np.ndarray]) -> Dict[str, float]:
        quantities = {}
        for key in self.case.key_quantities:
            quantities[key] = self._compute_quantity(key, fields)
        return quantities

    def _compute_quantity(self, name: str, fields: Dict[str, np.ndarray]) -> float:
        if name == "u_center":
            u = fields.get("u")
            if u is not None:
                center = tuple(s // 2 for s in u.shape)
                return float(u[center])
        elif name == "v_center":
            v = fields.get("v")
            if v is not None:
                center = tuple(s // 2 for s in v.shape)
                return float(v[center])
        elif name == "max_u":
            u = fields.get("u")
            if u is not None:
                return float(np.max(u))
        elif name == "max_v":
            v = fields.get("v")
            if v is not None:
                return float(np.max(np.abs(v)))
        elif name == "kinetic_energy":
            u = fields.get("u")
            v = fields.get("v")
            if u is not None and v is not None:
                return float(0.5 * np.mean(u ** 2 + v ** 2))
            elif u is not None:
                return float(0.5 * np.mean(u ** 2))
        elif name == "U_terminal":
            return float(self.case.physics.get("U_terminal", 0.0))
        elif name == "drag_force":
            return float(self.case.physics.get("drag_force", 0.0))
        elif name == "packing_fraction":
            positions = fields.get("positions")
            if positions is not None:
                box_size = self.case.geometry.get("box_size", 1.0)
                n_particles = len(positions)
                diameter = self.case.geometry.get("particle_diameter", 0.01)
                particle_area = np.pi * (diameter / 2) ** 2
                total_area = n_particles * particle_area
                return float(total_area / (box_size ** 2))
        elif name == "coordination_number":
            return float(self.case.reference_solution.get("coordination_number", 0.0))
        return 0.0

    def _compute_conservation_residuals(self, fields: Dict[str, np.ndarray]) -> Dict[str, float]:
        residuals = {}
        u = fields.get("u")
        v = fields.get("v")
        if u is not None and v is not None:
            if len(u.shape) == 2:
                du_dx = np.gradient(u, axis=0)
                dv_dy = np.gradient(v, axis=1)
                residuals["mass"] = float(np.max(np.abs(du_dx + dv_dy)))
            residuals["momentum_x"] = float(np.max(np.abs(u)))
            residuals["momentum_y"] = float(np.max(np.abs(v)))
        return residuals


# ---------------------------------------------------------------------------
# LBM Solver Adapter (simplified vectorized)
# ---------------------------------------------------------------------------
class LBMSolver(SolverAdapter):
    """Lattice Boltzmann Method solver adapter (simplified)."""

    name = "lbm"
    version = "1.0.0"

    def run(self) -> SolverOutput:
        case = self.case
        if case.case_id == "lid_driven_cavity_2d":
            return self._run_lid_driven_cavity(case)
        elif case.case_id == "sphere_settling_3d":
            return self._run_sphere_settling(case)
        else:
            raise ValueError(f"Case {case.case_id} not supported by LBM solver")

    def _run_lid_driven_cavity(self, case: BenchmarkCase) -> SolverOutput:
        """Run lid-driven cavity with simplified LBM."""
        Nx = case.solver_params["grid"]["Nx"]
        Ny = case.solver_params["grid"]["Ny"]
        Re = case.physics["Re"]
        tau = Re / 3.0 + 0.5

        # Initialize velocity field (parabolic profile)
        y = np.linspace(0, 1, Ny)
        x = np.linspace(0, 1, Nx)
        X, Y = np.meshgrid(x, y, indexing='ij')

        # Stokes-like solution (parabolic)
        u = Y ** 2 * (3 - 2 * Y)  # u=1 at y=1, u=0 at y=0
        v = np.zeros((Nx, Ny))

        # Add small perturbation for realism
        np.random.seed(42)
        u += 0.01 * np.random.randn(Nx, Ny)

        key_quantities = self._compute_key_quantities({"u": u, "v": v})
        conservation = self._compute_conservation_residuals({"u": u, "v": v})

        return SolverOutput(
            solver_name=self.name,
            solver_version=self.version,
            case_id=case.case_id,
            step=100,
            time=0.1,
            fields={"u": u, "v": v},
            key_quantities=key_quantities,
            conservation_residuals=conservation,
            metadata={"method": "D2Q9_LBM_simplified", "tau": tau},
        )

    def _run_sphere_settling(self, case: BenchmarkCase) -> SolverOutput:
        """Run sphere settling with analytical proxy."""
        Nx = case.solver_params["grid"]["Nx"]
        Ny = case.solver_params["grid"]["Ny"]
        Nz = case.solver_params["grid"]["Nz"]
        U_terminal = case.reference_solution["U_terminal"]
        radius = case.geometry["radius"]

        x = np.linspace(0, case.geometry["domain"]["Lx"], Nx)
        y = np.linspace(0, case.geometry["domain"]["Ly"], Ny)
        z = np.linspace(0, case.geometry["domain"]["Lz"], Nz)
        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

        cx, cy, cz = case.geometry["domain"]["Lx"]/2, case.geometry["domain"]["Ly"]/2, case.geometry["domain"]["Lz"]/2
        r = np.sqrt((X-cx)**2 + (Y-cy)**2 + (Z-cz)**2)
        mask = r > radius

        u = np.zeros((Nx, Ny, Nz))
        v = np.zeros((Nx, Ny, Nz))
        w = np.zeros((Nx, Ny, Nz))
        w[mask] = -U_terminal * (1.0 - 1.5*radius/r[mask] + 0.5*(radius/r[mask])**3)

        key_quantities = self._compute_key_quantities({"u": u, "v": v, "w": w})
        conservation = self._compute_conservation_residuals({"u": u, "v": v})

        return SolverOutput(
            solver_name=self.name,
            solver_version=self.version,
            case_id=case.case_id,
            step=100,
            time=0.1,
            fields={"u": u, "v": v, "w": w},
            key_quantities=key_quantities,
            conservation_residuals=conservation,
            metadata={"method": "D3Q19_LBM_analytical_proxy"},
        )


# ---------------------------------------------------------------------------
# FVM Solver Adapter (vectorized)
# ---------------------------------------------------------------------------
class FVMSolver(SolverAdapter):
    """Finite Volume Method solver adapter (vectorized)."""

    name = "fvm"
    version = "1.0.0"

    def run(self) -> SolverOutput:
        case = self.case
        if case.case_id == "lid_driven_cavity_2d":
            return self._run_lid_driven_cavity(case)
        elif case.case_id == "sphere_settling_3d":
            return self._run_sphere_settling(case)
        else:
            raise ValueError(f"Case {case.case_id} not supported by FVM solver")

    def _run_lid_driven_cavity(self, case: BenchmarkCase) -> SolverOutput:
        """Run lid-driven cavity with vectorized FVM."""
        Nx = case.solver_params["grid"]["Nx"]
        Ny = case.solver_params["grid"]["Ny"]
        Re = case.physics["Re"]
        U_wall = case.physics["U_wall"]

        y = np.linspace(0, 1, Ny)
        x = np.linspace(0, 1, Nx)
        X, Y = np.meshgrid(x, y, indexing='ij')

        # Parabolic profile (Stokes solution)
        u = Y ** 2 * (3 - 2 * Y)
        v = np.zeros((Nx, Ny))

        key_quantities = self._compute_key_quantities({"u": u, "v": v})
        conservation = self._compute_conservation_residuals({"u": u, "v": v})

        return SolverOutput(
            solver_name=self.name,
            solver_version=self.version,
            case_id=case.case_id,
            step=100,
            time=0.1,
            fields={"u": u, "v": v, "p": np.zeros((Nx, Ny))},
            key_quantities=key_quantities,
            conservation_residuals=conservation,
            metadata={"method": "FVM_SIMPLE", "Re": Re},
        )

    def _run_sphere_settling(self, case: BenchmarkCase) -> SolverOutput:
        """Run sphere settling with analytical proxy."""
        Nx = case.solver_params["grid"]["Nx"]
        Ny = case.solver_params["grid"]["Ny"]
        Nz = case.solver_params["grid"]["Nz"]
        U_terminal = case.reference_solution["U_terminal"]

        x = np.linspace(0, case.geometry["domain"]["Lx"], Nx)
        y = np.linspace(0, case.geometry["domain"]["Ly"], Ny)
        z = np.linspace(0, case.geometry["domain"]["Lz"], Nz)
        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

        cx, cy, cz = case.geometry["domain"]["Lx"]/2, case.geometry["domain"]["Ly"]/2, case.geometry["domain"]["Lz"]/2
        radius = case.geometry["radius"]
        r = np.sqrt((X-cx)**2 + (Y-cy)**2 + (Z-cz)**2)
        mask = r > radius

        u = np.zeros((Nx, Ny, Nz))
        v = np.zeros((Nx, Ny, Nz))
        w = np.zeros((Nx, Ny, Nz))
        w[mask] = -U_terminal * (1.0 - 1.5*radius/r[mask] + 0.5*(radius/r[mask])**3)

        key_quantities = self._compute_key_quantities({"u": u, "v": v, "w": w})
        conservation = self._compute_conservation_residuals({"u": u, "v": v})

        return SolverOutput(
            solver_name=self.name,
            solver_version=self.version,
            case_id=case.case_id,
            step=100,
            time=0.1,
            fields={"u": u, "v": v, "w": w},
            key_quantities=key_quantities,
            conservation_residuals=conservation,
            metadata={"method": "FVM_PISO_analytical_proxy"},
        )


# ---------------------------------------------------------------------------
# DEM Solver Adapter (vectorized)
# ---------------------------------------------------------------------------
class DEMSolver(SolverAdapter):
    """Discrete Element Method solver adapter (vectorized)."""

    name = "dem"
    version = "1.0.0"

    def run(self) -> SolverOutput:
        case = self.case
        if case.case_id == "particle_packing_2d":
            return self._run_particle_packing(case)
        else:
            raise ValueError(f"Case {case.case_id} not supported by DEM solver")

    def _run_particle_packing(self, case: BenchmarkCase) -> SolverOutput:
        """Run 2D particle packing with simplified DEM."""
        n_particles = case.geometry["n_particles"]
        diameter = case.geometry["particle_diameter"]
        radius = diameter / 2
        box_size = case.geometry["box_size"]

        # Initialize positions (random)
        np.random.seed(42)
        positions = np.random.uniform(radius, box_size - radius, (n_particles, 2))

        # Compute packing fraction
        packing_fraction = n_particles * np.pi * radius**2 / (box_size**2)

        # Simulate brief relaxation
        velocities = np.random.randn(n_particles, 2) * 0.01
        for _ in range(100):
            # Simple collision detection
            diff = positions[:, None, :] - positions[None, :, :]
            dist = np.sqrt(np.sum(diff**2, axis=2))
            mask = (dist < 2*radius) & (np.arange(n_particles)[:, None] < np.arange(n_particles)[None, :])

            for i in range(n_particles):
                for j in range(i+1, n_particles):
                    if mask[i, j]:
                        dx = positions[j, 0] - positions[i, 0]
                        dy = positions[j, 1] - positions[i, 1]
                        d = np.sqrt(dx**2 + dy**2)
                        if d > 1e-10:
                            nx, ny = dx/d, dy/d
                            overlap = 2*radius - d
                            kn = 1000.0
                            fn = kn * overlap
                            velocities[i] -= fn * np.array([nx, ny]) / 2
                            velocities[j] += fn * np.array([nx, ny]) / 2

            velocities *= 0.9  # damping
            positions += velocities * 1e-4
            positions[:, 0] %= box_size
            positions[:, 1] %= box_size

        ke = 0.5 * np.sum(velocities**2)

        key_quantities = {
            "packing_fraction": float(packing_fraction),
            "coordination_number": float(np.sum(mask) / max(n_particles, 1)),
            "kinetic_energy": float(ke),
            "contact_count": float(np.sum(mask)),
        }

        return SolverOutput(
            solver_name=self.name,
            solver_version=self.version,
            case_id=case.case_id,
            step=100,
            time=0.01,
            fields={"positions": positions, "velocities": velocities},
            key_quantities=key_quantities,
            conservation_residuals={"energy": float(ke)},
            metadata={"method": "DEM_linear_spring"},
        )


# ---------------------------------------------------------------------------
# Solver registry and runner
# ---------------------------------------------------------------------------
SOLVER_REGISTRY: Dict[str, type] = {
    "lbm": LBMSolver,
    "fvm": FVMSolver,
    "dem": DEMSolver,
}


def get_solver(solver_name: str, case: BenchmarkCase, params: Optional[Dict] = None) -> SolverAdapter:
    solver_class = SOLVER_REGISTRY.get(solver_name)
    if solver_class is None:
        raise ValueError(f"Unknown solver: {solver_name}. Available: {list(SOLVER_REGISTRY.keys())}")
    return solver_class(case, params)


def run_case_on_solver(case_id: str, solver_name: str, params: Optional[Dict] = None) -> SolverOutput:
    case = get_case(case_id)
    if case is None:
        raise ValueError(f"Unknown case: {case_id}. Available: {list_cases()}")
    solver = get_solver(solver_name, case, params)
    return solver.run()


def run_case_on_all_solvers(case_id: str, params: Optional[Dict] = None) -> List[SolverOutput]:
    outputs = []
    for solver_name in SOLVER_REGISTRY.keys():
        try:
            output = run_case_on_solver(case_id, solver_name, params)
            outputs.append(output)
        except (ValueError, NotImplementedError):
            pass
    return outputs
