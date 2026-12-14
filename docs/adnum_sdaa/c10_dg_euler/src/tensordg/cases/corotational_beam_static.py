"""Integration case: static cantilever beam using CorotationalBeam2D.

This case exercises the ``tensordg.corotational_beam_2d`` solver from the
``tensordg.cases`` namespace, satisfying the L3 integration_caller gate.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

# Ensure the repo root is on the path
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tensordg.corotational_beam_2d import straight_beam

CLAMP = [(0, "x"), (0, "y"), (0, "theta")]
A_SECTION = 1.2e5
L = 1.0
EI = 1.0
RHOA = 1.0


def solve_cantilever_tip_load(n_elem: int = 8, lam: float = 0.004):
    """Solve a small-deflection cantilever under a tip transverse load.

    Returns
    -------
    q : np.ndarray
        Nodal displacement vector.
    rec : NewtonRec
        Newton convergence record.
    """
    P = lam * EI / L**2
    b = straight_beam(
        L,
        n_elem,
        E=EI,
        A=A_SECTION,
        I=EI,
        rho=RHOA,
        bc=CLAMP,
        formulation="consistent",
    )
    q, rec = b.solve_static({b.n_node - 1: (0.0, -P, 0.0)}, n_steps=1)
    return q, rec, b


def run():
    """Run the case and print results."""
    q, rec, b = solve_cantilever_tip_load()
    dy = b.tip_deflection(q)[1] / L
    ref_dy = -0.004 / 3.0
    print(f"Tip deflection: {dy:.10f} (ref: {ref_dy:.10f}, err: {abs(dy - ref_dy)/abs(ref_dy)*100:.6f}%)")
    print(f"Newton iterations: {rec.iterations}, converged: {rec.converged}")
    return q, rec


if __name__ == "__main__":
    run()
