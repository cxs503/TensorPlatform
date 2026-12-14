"""Use projected half-face velocities for phase transport on a parent Hysing mesh."""
from dataclasses import replace
from functools import partial

import torch

from .hysing_rt0 import ImplicitStressWorkTrial
from .hysing_standard import make_hysing_solver


class SubfaceStressSolver(ImplicitStressWorkTrial):
    """Couple a 2×2 RT0 Stokes pressure grid to the parent PLIC phase flux."""

    retain_subfaces = True
    retain_refined_velocity = False

    def __init__(self, mesh, config, *, subface_transport=True, directional_momentum=False):
        if config.plic_linear_face_flux or config.momentum_advection_scheme != "plic_material_fct":
            raise ValueError("use material PLIC transport with piecewise-constant half-face speeds")
        config = replace(config, plic_half_face_velocities=subface_transport,
                         directional_plic_momentum=directional_momentum or config.directional_plic_momentum)
        super().__init__(mesh, config, refinement=2)
        self._step_start_velocity = None
        self._accepted_velocity = None
        self._pending_velocity = None
        self._accepted_profiles = None
        self._pending_profiles = None

    def _project_rt0(self, *args, **kwargs):
        if self.retain_refined_velocity:
            kwargs["retain_refined_velocity"] = True
            kwargs["previous_velocity"] = self._step_start_velocity
        result = super()._project_rt0(*args, **kwargs)
        if self.retain_refined_velocity:
            self._pending_velocity = result.refined_velocity
        self._pending_profiles = (torch.from_numpy(result.subface_u), torch.from_numpy(result.subface_v))
        return result

    def _projection_step(self, dt):
        if self.retain_refined_velocity and self._profiles_match(self.u, self.v):
            self._step_start_velocity = self._accepted_velocity
        try:
            stats = super()._projection_step(dt)
            self._accepted_velocity = self._pending_velocity
            self._accepted_profiles = self._pending_profiles
            return stats
        finally:
            self._step_start_velocity = None
            self._pending_velocity = None
            self._pending_profiles = None

    def _profiles_match(self, u, v):
        if self._accepted_profiles is None:
            return False
        strips_u, strips_v = self._accepted_profiles
        return torch.equal(u, strips_u.mean(dim=-1)) and torch.equal(v, strips_v.mean(dim=-1))

    def _plic_transport_velocities(self, u, v):
        if not self.tp.plic_half_face_velocities:
            return u, v
        if self._profiles_match(u, v):
            return self._accepted_profiles
        # A prescribed initial or replacement field carries only parent means.
        return u.unsqueeze(-1).expand(-1, -1, 2), v.unsqueeze(-1).expand(-1, -1, 2)


class RetainedSubfaceStressSolver(SubfaceStressSolver):
    """Carry accepted fine-scale velocity across material and pressure updates."""

    retain_refined_velocity = True


def make_hysing_subface_solver(case_number, cells_per_diameter, *, unit_scales=None, retain_refined_velocity=False,
                              subface_transport=True, directional_momentum=False):
    """Select the PLIC flux resolution independently of Stokes velocity retention."""
    solver_type = RetainedSubfaceStressSolver if retain_refined_velocity else SubfaceStressSolver
    factory = partial(solver_type, subface_transport=subface_transport, directional_momentum=directional_momentum)
    return make_hysing_solver(case_number, cells_per_diameter, "plic", solver_type=factory,
                              exact_disc=True, material_momentum=True, conservative_stress=True,
                              harmonic_vertex=True, curvature="height_parabola", unit_scales=unit_scales)
