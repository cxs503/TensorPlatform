"""Integration builder: TensorFEM SIMP compliance sensitivity w.r.t. density.

Well-posed set-up (trap 1 avoided): the *entire left edge* is clamped.
(A single-node pin on a 2-D plate is a mechanism -- the perturbation is
amplified and the FD comparison is distorted; see synthesis.md section 4.)

Objective: J(rho) = f . u with u = K(rho_filtered)^{-1} f, all in torch
(dense solver, fp64). Parameter: element density vector (interior of [0,1]).
"""

from __future__ import annotations

import torch


def _load_simp_topology():
    """Load simp_topology from a checkout.

    The package __init__ of TensorFEM is eager and heavy; simp_topology
    itself has no intra-package imports, so a file-based load is exact and
    cheap. ``GC_TENSORFEM_SRC`` points at the checkout's src/tensorfem
    directory (set by the integration driver); otherwise the normal
    package import is used.
    """
    import importlib.util
    import os

    src_dir = os.environ.get("GC_TENSORFEM_SRC")
    if src_dir:
        path = os.path.join(src_dir, "simp_topology.py")
        spec = importlib.util.spec_from_file_location(
            "gc_tensorfem_simp_topology", path)
        mod = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = mod  # dataclasses resolve via sys.modules
        spec.loader.exec_module(mod)
        return mod
    from tensorfem import simp_topology
    return simp_topology


def build():
    mod = _load_simp_topology()
    (SIMPConfig, assemble_global_stiffness, build_density_filter,
     compute_element_stiffness_base, make_rectangular_mesh,
     simp_interpolate, solve_system) = (
        mod.SIMPConfig, mod.assemble_global_stiffness,
        mod.build_density_filter, mod.compute_element_stiffness_base,
        mod.make_rectangular_mesh, mod.simp_interpolate, mod.solve_system)

    cfg = SIMPConfig()  # E0=1, E_min=1e-9, p=3, linear filter, dense, fp64
    nx, ny = 8, 4
    nodes, elements = make_rectangular_mesh(nx, ny, length=2.0, height=1.0,
                                            dtype=cfg.dtype)
    n_dofs = 2 * nodes.shape[0]
    left = torch.where(nodes[:, 0] < 1e-10)[0]
    fixed_dofs = torch.cat([2 * left, 2 * left + 1]).long()
    forces = torch.zeros(n_dofs, dtype=cfg.dtype)
    tip = torch.where((nodes[:, 0] > 2.0 - 1e-10) & (nodes[:, 1].abs() < 1e-10))[0]
    forces[2 * tip + 1] = -1.0 / max(len(tip), 1)

    ke0 = compute_element_stiffness_base(nodes, elements, cfg.E0, cfg.nu,
                                         cfg.thickness, cfg.plane, cfg.dtype)
    filt = build_density_filter(nodes, elements, cfg.r_min, cfg.filter_type,
                                cfg.dtype)

    def J(rho):
        rho = rho.reshape(-1)
        rho_t = filt.apply(rho)
        ke = simp_interpolate(rho_t, ke0, cfg.E_min, cfg.E0, cfg.p)
        K = assemble_global_stiffness(elements, ke, n_dofs)
        u = solve_system(K, forces, fixed_dofs)
        return forces @ u

    ne = elements.shape[0]
    rho0 = torch.full((ne,), 0.5, dtype=cfg.dtype)
    return J, rho0, {
        "repo": "TensorFEM",
        "module": "tensorfem.simp_topology",
        "nx": nx, "ny": ny, "n_dofs": n_dofs,
        "n_fixed_dofs": int(fixed_dofs.numel()),
        "filter": cfg.filter_type, "solver": cfg.solver,
        "setup": "left edge fully clamped (well-posed, trap 1 avoided)",
    }
