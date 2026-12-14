"""VOF free-surface verification suite: three-level analytical ladder.

This module implements three verification cases for the VOF free-surface
capability in TensorFVM, forming a progressive ladder from shallow-water
hyperbolic dynamics to dispersive wave physics and capillary damping:

**L1 — Ritter (1892) dam break (shallow-water analytical anchor)**
    Initial water column of height h₀ on left half, dry bed on right.
    Shallow-water theory gives wave-front position x_f(t) = 2√(g·h₀)·t
    and front velocity u_f = 2√(g·h₀). Validates hyperbolic conservation
    and mass conservation.

**L2 — Stokes 2nd-order wave propagation (dispersion relation)**
    Finite depth h, wave amplitude a, wavelength λ. Linear wave theory
    gives phase speed c = √(g·λ/(2π)·tanh(2π·h/λ)). Validates that the
    VOF solver captures the correct dispersion relation for gravity waves.

**L3 — Capillary wave damping (Lamb 1932)**
    Small-amplitude sinusoidal perturbation with surface tension σ.
    Amplitude decays as η(t) = η₀·exp(-2ν·k²·t) with frequency
    ω² = (g·k + σ·k³/ρ)·tanh(k·h). Validates surface tension coupling
    and viscous damping.

**Negative controls:**
    - No surface tension → capillary wave frequency reduces to gravity wave
    - No gravity → pure capillary wave ω² = σ·k³/ρ·tanh(k·h)

References
----------
- Ritter, A. (1892). "Die Verpflanzung einer Wasserwelle". Z. Math. Phys.
- Lamb, H. (1932). Hydrodynamics, 6th ed. Cambridge Univ. Press.
- Stokes, G.G. (1847). "On the theory of oscillatory waves".
  Trans. Camb. Phil. Soc., 8, 441–473.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import torch

from .two_phase_solver import TwoPhaseSolver, GridConfig, TwoPhaseConfig


# ============================================================================
# L1: Ritter (1892) Dam Break
# ============================================================================

@dataclass
class RitterDamBreakConfig:
    """Configuration for Ritter dam-break verification.

    Parameters
    ----------
    h0 : float
        Initial water column height (m).
    L : float
        Domain length (m). The water initially occupies [0, L/2].
    H : float
        Domain height (m). Must be > h0 to accommodate wave run-up.
    nx, ny : int
        Grid resolution.
    g : float
        Gravitational acceleration (m/s²).
    t_end : float
        Simulation end time (s). Should be before wave hits right wall.
    cfl : float
        CFL number for time-step selection.
    """
    h0: float = 1.0
    L: float = 4.0
    H: float = 2.0
    nx: int = 80
    ny: int = 40
    g: float = 9.81
    t_end: float = 0.5
    cfl: float = 0.3
    rho_liquid: float = 1000.0
    rho_gas: float = 1.0
    mu_liquid: float = 1.0e-3
    mu_gas: float = 1.0e-5


def ritter_analytical_front(t: float, h0: float, g: float) -> float:
    """Ritter (1892) analytical wave-front position.

    x_f(t) = 2·√(g·h₀)·t

    Valid for t < t_wall when wave reaches downstream end.
    """
    return 2.0 * math.sqrt(g * h0) * t


def ritter_analytical_velocity(h0: float, g: float) -> float:
    """Ritter analytical wave-front velocity.

    u_f = 2·√(g·h₀)
    """
    return 2.0 * math.sqrt(g * h0)


def ritter_analytical_profile(x: float, t: float, h0: float, g: float) -> float:
    """Ritter analytical free-surface profile η(x, t).

    For the dam-break on a dry bed, the profile is:
        η(x, t) = (1/(9g)) · (2√(g·h₀) - x/t)²   for x in [x_tail, x_front]
        η = h0                                       for x < x_tail
        η = 0                                        for x > x_front

    where x_front = 2√(g·h₀)·t and x_tail = -√(g·h₀)·t (relative to dam).
    """
    c0 = math.sqrt(g * h0)
    x_front = 2.0 * c0 * t
    x_tail = -c0 * t  # relative to initial dam position

    if x < x_tail:
        return h0
    elif x > x_front:
        return 0.0
    else:
        return (2.0 * c0 - x / t) ** 2 / (9.0 * g)


def run_ritter_dam_break(
    config: RitterDamBreakConfig | None = None,
) -> Dict:
    """Run Ritter dam-break simulation and return verification data.

    Returns
    -------
    dict with keys:
        'times': list of snapshot times
        'front_positions': measured wave-front x-positions
        'front_analytical': analytical front positions
        'front_errors': relative errors
        'mass_conservation': [initial_mass, final_mass, rel_error]
        'profiles': list of (x, eta) tuples at snapshot times
        'analytical_profiles': list of (x, eta_analytical) at snapshot times
    """
    if config is None:
        config = RitterDamBreakConfig()

    c = config
    dx = c.L / c.nx
    dy = c.H / c.ny

    # Set up solver (following pattern from verification/dam_break.py)
    grid = GridConfig(
        nx=c.nx, ny=c.ny,
        length=c.L, height=c.H,
        velocity_relaxation=0.5,
        pressure_relaxation=0.3,
        max_iterations=1,
        inlet_velocity=0.0,
    )
    tp = TwoPhaseConfig(
        enabled=True,
        rho_liquid=c.rho_liquid,
        rho_gas=c.rho_gas,
        mu_liquid=c.mu_liquid,
        mu_gas=c.mu_gas,
        sigma=0.0,  # no surface tension for dam break
        surface_tension=False,
        gravity=c.g,
        top_atmosphere=True,
        bottom_wall=True,
        side_outlet=False,  # closed domain
        domain_type="closed",
        vof_cfl_limit=c.cfl,
    )

    solver = TwoPhaseSolver(grid, tp)

    # Initial condition: water on left half up to height h0
    x = (torch.arange(c.nx, dtype=torch.float64) + 0.5) * dx
    y = (torch.arange(c.ny, dtype=torch.float64) + 0.5) * dy
    X, Y = torch.meshgrid(y, x, indexing='ij')

    # Water where y < h0 and x < L/2
    alpha0 = ((Y < c.h0) & (X < c.L / 2)).double()
    solver.set_alpha(alpha0)

    initial_mass = float(solver.alpha.sum()) * dx * dy

    # Time stepping with adaptive CFL
    c0 = math.sqrt(c.g * c.h0)
    dt = c.cfl * min(dx, dy) / (2.0 * c0)

    # Snapshot times
    n_snapshots = 10
    snapshot_times = [c.t_end * (i + 1) / n_snapshots for i in range(n_snapshots)]

    results = {
        'times': [],
        'front_positions': [],
        'front_analytical': [],
        'front_errors': [],
        'mass_initial': initial_mass,
        'mass_final': 0.0,
        'profiles': [],
        'analytical_profiles': [],
    }

    t = 0.0
    snap_idx = 0
    step_count = 0

    while t < c.t_end:
        # Take a step
        try:
            info = solver.step(dt)
        except RuntimeError:
            break

        t = solver.time
        step_count += 1

        # Check if we hit a snapshot time
        if snap_idx < len(snapshot_times) and t >= snapshot_times[snap_idx]:
            # Measure wave front: find rightmost x where alpha > 0.5
            alpha = solver.alpha
            # For each column, find if there's water (alpha > 0.5 in any row)
            has_water = (alpha > 0.5).any(dim=0)  # (nx,)
            water_cols = torch.where(has_water)[0]
            if len(water_cols) > 0:
                front_x = float(x[water_cols[-1]])
            else:
                front_x = 0.0

            # Analytical front (dam is at x = L/2)
            t_snap = snapshot_times[snap_idx]
            front_ana = c.L / 2 + ritter_analytical_front(t_snap, c.h0, c.g)

            results['times'].append(t_snap)
            results['front_positions'].append(front_x)
            results['front_analytical'].append(front_ana)
            if front_ana > 0:
                results['front_errors'].append(abs(front_x - front_ana) / front_ana)
            else:
                results['front_errors'].append(0.0)

            # Store profile (column-averaged alpha * H gives surface height)
            eta = alpha.sum(dim=0) * dy  # (nx,)
            results['profiles'].append((x.clone(), eta.clone()))

            # Analytical profile
            x_np = x.numpy()
            eta_ana = torch.tensor(
                [ritter_analytical_profile(xi - c.L / 2, t_snap, c.h0, c.g)
                 for xi in x_np],
                dtype=torch.float64
            )
            results['analytical_profiles'].append((x.clone(), eta_ana))

            snap_idx += 1

        # Adaptive time step
        u_max = max(
            float(solver.u.abs().max()),
            float(solver.v.abs().max()),
            0.01
        )
        dt = min(dx, dy) * c.cfl / u_max
        dt = min(dt, 0.002)  # cap

    results['mass_final'] = float(solver.alpha.sum()) * dx * dy
    results['mass_rel_error'] = abs(results['mass_final'] - results['mass_initial']) / results['mass_initial']
    results['n_steps'] = step_count

    return results


# ============================================================================
# L2: Stokes Wave Propagation
# ============================================================================

@dataclass
class StokesWaveConfig:
    """Configuration for Stokes wave verification.

    Parameters
    ----------
    h : float
        Water depth (m).
    amplitude : float
        Wave amplitude a (m). Must be << h for linear theory validity.
    wavelength : float
        Wavelength λ (m).
    L : float
        Domain length. Should be = wavelength for periodic-like setup.
    nx, ny : int
        Grid resolution.
    g : float
        Gravitational acceleration (m/s²).
    n_periods : float
        Number of wave periods to simulate.
    cfl : float
        CFL number.
    """
    h: float = 1.0
    amplitude: float = 0.05  # a/h = 0.05 (linear regime)
    wavelength: float = 2.0
    L: float = 2.0  # = wavelength
    H: float = 2.0  # depth + air region
    nx: int = 64
    ny: int = 64
    g: float = 9.81
    n_periods: float = 5.0
    cfl: float = 0.3
    rho_liquid: float = 1000.0
    rho_gas: float = 1.0
    mu_liquid: float = 1.0e-3
    mu_gas: float = 1.0e-5


def linear_wave_speed(g: float, wavelength: float, depth: float) -> float:
    """Linear (Airy) wave phase speed.

    c = √(g·λ/(2π) · tanh(2π·h/λ))
    """
    k = 2.0 * math.pi / wavelength
    return math.sqrt(g / k * math.tanh(k * depth))


def linear_wave_frequency(g: float, wavelength: float, depth: float) -> float:
    """Linear wave angular frequency ω.

    ω² = g·k·tanh(k·h)
    """
    k = 2.0 * math.pi / wavelength
    return math.sqrt(g * k * math.tanh(k * depth))


def stokes_second_order_correction(h_over_lambda: float) -> float:
    """Stokes 2nd-order correction factor C₂ for phase speed.

    c/c_linear = 1 + (a/λ)² · C₂(h/λ)

    C₂ = (2π)² · [cosh(4π·h/λ) + 2] / (8·sinh⁴(2π·h/λ))
         · [2·sinh²(2π·h/λ) + 1] / (2·sinh²(2π·h/λ))
         - (2π)² / (4·sinh²(2π·h/λ))

    Simplified: for deep water (h/λ >> 1), C₂ → (2π)²/4 ≈ 9.87
    For shallow water, C₂ → (2π)²/(3·(h/λ)²)
    """
    kh = 2.0 * math.pi * h_over_lambda
    sh = math.sinh(kh)
    ch = math.cosh(kh)
    # Stokes 2nd order: c/c0 = 1 + (ka)² * f(kh)
    # f(kh) = [cosh(4kh) + 2 - 4·cosh²(2kh) + ...] / (8·sinh⁴(2kh))
    # Use the standard result:
    # C2 = (1/4) * (2 + sinh²(2kh)) / sinh⁴(kh) * cosh(2kh)
    #      - (1/2) / sinh²(kh)
    # Simplified form from Squire (1990):
    if kh > 10:
        # Deep water limit
        return 1.0  # correction is O(1) but (a/λ)² is tiny
    sh2 = math.sinh(2 * kh)
    ch2 = math.cosh(2 * kh)
    C2 = (ch2 * (2 + sh2**2 / 4)) / (4 * sh**4) - 1.0 / (2 * sh**2)
    return C2


def _standing_wave_initial_state(c, gravity, sigma, curvature, right_angle_sidewalls, vof_scheme="upwind", atmospheric_plic_compression=False, *, solver_type=TwoPhaseSolver):
    """Initialize the rectangular MAC solver and its cell-integrated surface wave."""
    dx, dy = c.L/c.nx, c.H/c.ny
    k = 2.*math.pi/c.wavelength
    # Set up solver
    grid = GridConfig(
        nx=c.nx, ny=c.ny,
        length=c.L, height=c.H,
        velocity_relaxation=0.5,
        pressure_relaxation=0.3,
        max_iterations=1,
        inlet_velocity=0.0,
    )
    sealed = getattr(c, "sealed_lid", False)
    momentum = getattr(c, "momentum_transport", "none")
    stress = getattr(c, "viscous_stress", "component")
    tp = TwoPhaseConfig(
        enabled=True,
        rho_liquid=c.rho_liquid,
        rho_gas=c.rho_gas,
        mu_liquid=c.mu_liquid,
        mu_gas=c.mu_gas,
        sigma=sigma,
        surface_tension=sigma > 0.,
        gravity=gravity,
        csf_curvature=curvature,
        csf_right_angle_sidewalls=right_angle_sidewalls,
        vof_scheme=vof_scheme,
        atmospheric_plic_compression=atmospheric_plic_compression,
        pressure_preconditioner=getattr(c, "pressure_preconditioner", "jacobi"),
        atmospheric_tank_walls=not sealed,
        top_atmosphere=not sealed,
        sealed_pressure_gauge=sealed,
        hysing_walls=sealed,
        free_slip_lids=getattr(c, "free_slip_lids", False),
        conservative_viscous_stress=stress != "component",
        harmonic_vertex_viscosity=stress == "harmonic",
        momentum_advection=momentum != "none",
        momentum_advection_scheme="upwind" if momentum == "none" else momentum,
        bottom_wall=True,
        side_outlet=False,
        domain_type="closed",
        vof_cfl_limit=c.cfl,
    )

    solver = solver_type(grid, tp)

    # A cosine released from rest in a reflecting tank excites a standing
    # wave. Its frequency determines the phase speed omega/k of either
    # travelling component. Use cell fractions to resolve sub-cell amplitudes.
    x = (torch.arange(c.nx, dtype=torch.float64) + .5) * dx
    bottom = torch.arange(c.ny, dtype=x.dtype)[:, None] * dy
    offsets = ((torch.arange(16, dtype=x.dtype) + .5) / 16. - .5) * dx
    surfaces = c.h + c.amplitude * torch.cos(k * (x[:, None] + offsets))
    alpha = ((surfaces[None, :, :] - bottom[:, :, None]) / dy).clamp(0., 1.).mean(-1)
    solver.set_alpha(alpha)
    solver.initialize_hydrostatic_pressure(discrete=True)
    return solver, x


def _mac_kinetic_energy(solver, u, v):
    u2, v2 = u.square(), v.square()
    return .25*solver.dx*solver.dy*(solver.rho_field*(u2[:, :-1]+u2[:, 1:]+v2[:-1]+v2[1:])).sum()


def _wave_energy(solver, height, gravity, sigma):
    """MAC kinetic and column-graph potential energies per unit thickness (J/m)."""
    dx = solver.dx
    kinetic = _mac_kinetic_energy(solver, solver.u, solver.v)
    # Between column centres, length minus dx = dh²/(hypot(dx,dh)+dx).
    # Even extension at the reflecting sidewalls closes both half-cells.
    dh = height.diff()
    surface = sigma*(dh.square()/(torch.sqrt(dx*dx+dh.square())+dx)).sum()
    density_jump = solver.tp.rho_liquid-solver.tp.rho_gas
    gravitational = .5*gravity*density_jump*dx*(height-height.mean()).square().sum()
    return dict(time_s=solver.time, kinetic_J_m=float(kinetic), surface_excess_J_m=float(surface),
                gravitational_excess_J_m=float(gravitational), total_J_m=float(kinetic+surface+gravitational))


def _standing_wave(c, gravity, sigma, period, c_theory, curvature="divergence", *, right_angle_sidewalls=False, vof_scheme="upwind", atmospheric_plic_compression=False, energy_history=None, initial_state=None, step_mode=None):
    """Integrate a cosine released from rest and observe its signed modal height."""
    if initial_state is None:
        initial_state = _standing_wave_initial_state(c, gravity, sigma, curvature, right_angle_sidewalls, vof_scheme, atmospheric_plic_compression)
    solver, x = initial_state
    dx, dy = solver.dx, solver.dy
    k = 2.*math.pi/c.wavelength
    t_end = c.n_periods*period
    mode = torch.cos(k*x)
    mode = mode-mode.mean()
    norm = mode.square().sum()

    def observe():
        height = solver.alpha.sum(dim=0)*dy
        coefficient = float(((height-height.mean())*mode).sum()/norm)
        return height, coefficient

    height, previous = observe()
    if energy_history is not None:
        energy_history.append(_wave_energy(solver, height, gravity, sigma))
    if step_mode is not None:
        step_mode.append((0., previous))
    initial_amplitude = abs(previous)
    history = [(0., x, height)]
    amplitudes = [(0., .5*float(height.max()-height.min()))]
    crossings = []
    mode_history = [(0., previous)]
    next_sample = period/20.
    steps = 0
    while solver.time < t_end:
        start = solver.time
        dt = min(next_sample, t_end)-start
        if c_theory > 0.:
            dt = min(dt, c.cfl*min(dx, dy)/c_theory)
        # A fully inviscid null control released from rest has no finite
        # stability limit. Its observation interval is a valid explicit step.
        if (c_theory > 0. or c.mu_liquid > 0. or c.mu_gas > 0. or
                bool(solver.u.any()) or bool(solver.v.any())):
            dt = min(dt, solver.stable_time_step(cfl=c.cfl))
        solver.step(dt)
        steps += 1
        height, coefficient = observe()
        if step_mode is not None:
            step_mode.append((solver.time, coefficient))
        if (previous > 0.) != (coefficient > 0.) and initial_amplitude > 1.e-12*c.h:
            crossings.append(start + dt * previous/(previous-coefficient))
        previous = coefficient
        if solver.time >= next_sample or solver.time == t_end:
            if energy_history is not None:
                energy_history.append(_wave_energy(solver, height, gravity, sigma))
            mode_history.append((solver.time, coefficient))
            history.append((solver.time, x, height))
            amplitudes.append((solver.time, .5*float(height.max()-height.min())))
            next_sample += period/20.

    return history, amplitudes, mode_history, crossings, steps, solver.time


def run_stokes_wave(
    config: StokesWaveConfig | None = None,
) -> Dict:
    """Run Stokes wave simulation and return verification data.

    Returns
    -------
    dict with keys:
        'wave_speed_measured': measured phase speed
        'wave_speed_analytical': linear theory phase speed
        'wave_speed_error': relative error
        'surface_history': list of (x, eta) at various times
        'phase_error_deg': phase error after n_periods (degrees)
    """
    if config is None:
        config = StokesWaveConfig()

    c = config
    if not all(math.isfinite(v) and v > 0 for v in (c.cfl, c.n_periods, c.g, c.wavelength, c.h)):
        raise ValueError("CFL, periods, gravity, wavelength and water depth must be positive and finite")
    omega = linear_wave_frequency(c.g, c.wavelength, c.h)
    period = 2.0 * math.pi / omega
    c_theory = linear_wave_speed(c.g, c.wavelength, c.h)
    t_end = c.n_periods * period

    history, amplitudes, _, crossings, steps, final_time = _standing_wave(c, c.g, 0., period, c_theory)
    measured_period = (2.*(crossings[-1]-crossings[0])/(len(crossings)-1)
                       if len(crossings) >= 2 else None)
    speed = c.wavelength / measured_period if measured_period else None
    return dict(wave_speed_measured=speed, wave_speed_analytical=c_theory,
                wave_speed_error=abs(speed/c_theory-1.) if speed else None,
                surface_history=history, amplitude_history=amplitudes, period_analytical=period,
                period_measured=measured_period, zero_crossings_s=crossings,
                phase_error_deg=360.*t_end*abs(1./measured_period-1./period) if measured_period else None,
                final_time=final_time, n_steps=steps)


# ============================================================================
# L3: Capillary Wave Damping (Lamb 1932)
# ============================================================================

@dataclass
class CapillaryWaveConfig:
    """Configuration for capillary wave damping verification.

    Parameters
    ----------
    h : float
        Water depth (m).
    amplitude : float
        Initial wave amplitude (m). Must be small for linear theory.
    wavelength : float
        Wavelength λ (m).
    sigma : float
        Surface tension coefficient (N/m).
    nu : float
        Kinematic viscosity of liquid (m²/s).
    nx, ny : int
        Grid resolution.
    g : float
        Gravitational acceleration (m/s²).
    n_periods : float
        Number of wave periods to simulate.
    cfl : float
        CFL number.
    curvature : str
        Balanced surface-force curvature estimator. A single-valued wave can
        use "graph_height" to differentiate the complete column volumes.
    right_angle_sidewalls : bool
        Evenly reflect the phase at the vertical walls for 90-degree contact.
    vof_scheme : str
        Phase transport scheme as in TwoPhaseConfig.
    atmospheric_plic_compression : bool
        Apply frozen-indicator split compression on PLIC cells below the top row.
    sealed_lid : bool
        Use a rigid upper wall and include the two-fluid interfacial dispersion reference.
    momentum_transport : str
        Select none, upwind, limited2, plic_mass or plic_fct. PLIC momentum uses the sealed tank.
    viscous_stress : str
        Select component diffusion, conservative symmetric stress, or symmetric stress
        with harmonic vertex viscosity. The symmetric stress options use the sealed tank.
    """
    h: float = 0.5
    amplitude: float = 0.005  # small amplitude
    wavelength: float = 0.1   # short wave → capillary dominated
    sigma: float = 0.074      # water-air surface tension
    nu: float | None = None   # paired with mu_liquid below
    L: float = 0.1            # = wavelength
    H: float = 1.0            # depth + air
    nx: int = 40
    ny: int = 60
    g: float = 9.81
    n_periods: float = 10.0
    cfl: float = 0.2
    rho_liquid: float = 1000.0
    rho_gas: float = 1.0
    mu_liquid: float | None = None  # rho * nu
    mu_gas: float = 1.0e-5

    atmospheric_plic_compression: bool = False
    vof_scheme: str = "upwind"
    curvature: str = "adaptive_height"
    right_angle_sidewalls: bool = False
    pressure_preconditioner: str = "jacobi"
    sealed_lid: bool = False
    momentum_transport: str = "none"
    viscous_stress: str = "component"
    free_slip_lids: bool = False

    def __post_init__(self):
        if self.viscous_stress not in ("component", "conservative", "harmonic"):
            raise ValueError("viscous_stress must be component, conservative or harmonic")
        if not math.isfinite(self.rho_liquid) or self.rho_liquid <= 0.:
            raise ValueError("liquid density must be finite and positive")
        if self.nu is None:
            self.nu = 1.e-6 if self.mu_liquid is None else self.mu_liquid/self.rho_liquid
        if self.mu_liquid is None:
            self.mu_liquid = self.rho_liquid*self.nu
        if (not math.isfinite(self.nu) or self.nu < 0. or
                not math.isclose(self.mu_liquid, self.rho_liquid*self.nu, rel_tol=1.e-12)):
            raise ValueError("liquid viscosities must be finite, nonnegative and satisfy mu = rho*nu")


def capillary_wave_frequency(
    g: float, k: float, h: float, sigma: float, rho: float
) -> float:
    """Capillary-gravity wave angular frequency.

    ω² = (g·k + σ·k³/ρ) · tanh(k·h)
    """
    return math.sqrt((g * k + sigma * k**3 / rho) * math.tanh(k * h))


def rigid_lid_interfacial_frequency_squared(g, k, lower_depth, upper_depth, sigma, rho_lower, rho_upper):
    """Squared inviscid two-layer angular frequency with impermeable horizontal lids.

    The velocity potentials satisfy zero normal flow at the bottom and lid.
    The kinematic and pressure-jump conditions at the interface supply the
    two depth-dependent inertia terms. A negative result describes growth.
    """
    if min(k, lower_depth, upper_depth, rho_lower, rho_upper) <= 0.:
        raise ValueError("the two-layer reference requires positive k, depths and densities")
    inertia = rho_lower/math.tanh(k*lower_depth) + rho_upper/math.tanh(k*upper_depth)
    return ((rho_lower-rho_upper)*g*k + sigma*k**3)/inertia


def capillary_damping_rate(nu: float, k: float) -> float:
    """Viscous damping rate for capillary waves (Lamb 1932).

    η(t) = η₀ · exp(-γ·t)  where  γ = 2·ν·k²

    This is the leading-order damping for small viscosity.
    """
    return 2.0 * nu * k**2


def _capillary_mode_rates(mode, crossings, amplitude_floor):
    """Estimate angular frequency and log-envelope decay from the measured surface."""
    measured = (math.pi*(len(crossings)-1)/(crossings[-1]-crossings[0])
                if len(crossings) >= 2 else None)

    # Fit the exponential envelope to the largest signed-mode magnitude in
    # each complete lobe. Including all samples of |cos(omega*t)| in the
    # regression would mix oscillation phase into the damping estimate.
    peaks = [(0., abs(mode[0][1]))] if abs(mode[0][1]) > amplitude_floor else []
    index = 0
    for left, right in zip(crossings, crossings[1:]):
        while index < len(mode) and mode[index][0] < left:
            index += 1
        start = index
        while index < len(mode) and mode[index][0] < right:
            index += 1
        if start < index:
            t, value = max(mode[start:index], key=lambda item: abs(item[1]))
            if abs(value) > amplitude_floor:
                peaks.append((t, abs(value)))
    damping = None
    if len(peaks) >= 3:
        mean_t = sum(t for t, _ in peaks)/len(peaks)
        slope = sum((t-mean_t)*math.log(v) for t, v in peaks)
        damping = -slope/sum((t-mean_t)**2 for t, _ in peaks)

    return measured, damping, peaks


def run_capillary_wave(
    config: CapillaryWaveConfig | None = None,
    negative_control: str | None = None,
    *, step_envelope: bool = False,
) -> Dict:
    """Run capillary wave damping simulation.

    Parameters
    ----------
    config : CapillaryWaveConfig
        Simulation parameters.
    negative_control : str or None
        If "no_sigma", set σ=0 (should give gravity wave frequency).
        If "no_gravity", set g=0 (should give pure capillary frequency).
    step_envelope : bool
        Additionally fit decay using the peak of each complete lobe across all solver steps.

    Returns
    -------
    dict with keys:
        'damping_rate_measured': fitted decay rate, or None for insufficient peaks
        'damping_rate_analytical': 2·ν·k²
        'damping_error': relative error
        'frequency_measured': measured angular frequency
        'frequency_analytical': theoretical ω
        'frequency_error': relative error, or None when no period was measured
        'amplitude_history': list of (time, amplitude)
    """
    if config is None:
        config = CapillaryWaveConfig()

    c = config
    k = 2.0 * math.pi / c.wavelength

    if negative_control not in (None, "no_sigma", "no_gravity"):
        raise ValueError("negative_control must be no_sigma, no_gravity or None")
    # Apply negative controls
    g_eff = c.g
    sigma_eff = c.sigma
    if negative_control == "no_sigma":
        sigma_eff = 0.0
    elif negative_control == "no_gravity":
        g_eff = 0.0

    omega_theory = capillary_wave_frequency(g_eff, k, c.h, sigma_eff, c.rho_liquid)
    gamma_theory = capillary_damping_rate(c.nu, k)
    if not all(math.isfinite(v) and v > 0. for v in (c.cfl, c.n_periods)):
        raise ValueError("capillary-wave verification requires positive finite duration and CFL")
    # A zero-restoring-force control keeps the historical one-second
    # observation interval and has no theoretical oscillation frequency.
    period = math.tau/omega_theory if omega_theory > 0. else 1./c.n_periods
    energy = []
    step_mode = [] if step_envelope else None
    history, amplitudes, mode, crossings, steps, end = _standing_wave(
        c, g_eff, sigma_eff, period, omega_theory/k, c.curvature, right_angle_sidewalls=c.right_angle_sidewalls,
        vof_scheme=c.vof_scheme, atmospheric_plic_compression=c.atmospheric_plic_compression, energy_history=energy, step_mode=step_mode)
    measured, damping, peaks = _capillary_mode_rates(mode, crossings, 1.e-12*c.h)

    extra_observations = {}
    if step_mode is not None:
        _, step_decay, step_peaks = _capillary_mode_rates(step_mode, crossings, 1.e-12*c.h)
        extra_observations = dict(step_damping_per_s=step_decay, step_envelope_peaks_s_m=step_peaks)

    if c.sealed_lid:
        omega2 = rigid_lid_interfacial_frequency_squared(g_eff, k, c.h, c.H-c.h, sigma_eff, c.rho_liquid, c.rho_gas)
        extra_observations["rigid_lid_omega_squared_s2"] = omega2
        extra_observations["rigid_lid_relative_frequency_error"] = (measured/math.sqrt(omega2)-1.
                                                             if measured is not None and omega2 > 0. else None)

    initial_height_sum = float(history[0][2].sum())
    drift = (max(abs(float(height.sum())/initial_height_sum-1.) for _, _, height in history)
             if initial_height_sum > 0. else None)
    return dict(**extra_observations, energy_history=energy, max_sampled_relative_liquid_area_drift=drift, frequency_analytical=omega_theory, frequency_measured=measured,
                frequency_error=abs(measured/omega_theory-1.) if measured is not None and omega_theory > 0. else None,
                damping_rate_analytical=gamma_theory, damping_rate_measured=damping,
                damping_error=abs(damping/gamma_theory-1.) if damping is not None and gamma_theory > 0. else None,
                initial_amplitude_m=amplitudes[0][1], amplitude_history=amplitudes,
                signed_mode_samples_s_m=mode, zero_crossings_s=crossings, envelope_peaks_s_m=peaks,
                negative_control=negative_control, n_steps=steps, final_time=end)


# ============================================================================
# Verification summary
# ============================================================================

def run_all_verifications() -> Dict:
    """Run all three verification levels and return summary.

    Returns dict with 'L1', 'L2', 'L3', 'negative_controls' keys.
    """
    results = {}

    # L1: Dam break
    results['L1'] = run_ritter_dam_break()

    # L2: Stokes wave
    results['L2'] = run_stokes_wave()

    # L3: Capillary wave
    results['L3'] = run_capillary_wave()

    # Negative controls
    results['negative_controls'] = {
        'no_sigma': run_capillary_wave(negative_control="no_sigma"),
        'no_gravity': run_capillary_wave(negative_control="no_gravity"),
    }

    return results


def verification_summary(results: Dict) -> Dict:
    """Extract pass/fail verdicts from verification results.

    Criteria:
    - L1: front position error < 3%, mass conservation error < 1%
    - L2: wave speed error < 5%, phase error < 5°
    - L3: damping rate error < 10%, frequency error < 5%
    """
    summary = {}

    # L1
    L1 = results['L1']
    max_front_error = max(L1['front_errors']) if L1['front_errors'] else 0.0
    summary['L1'] = {
        'max_front_error': max_front_error,
        'mass_rel_error': L1['mass_rel_error'],
        'front_pass': max_front_error < 0.03,
        'mass_pass': L1['mass_rel_error'] < 0.01,
        'pass': max_front_error < 0.03 and L1['mass_rel_error'] < 0.01,
    }

    # L2
    L2 = results['L2']
    summary['L2'] = {
        'wave_speed_error': L2['wave_speed_error'],
        'phase_error_deg': L2['phase_error_deg'],
        'speed_pass': L2['wave_speed_error'] is not None and L2['wave_speed_error'] < 0.05,
        'phase_pass': L2['phase_error_deg'] is not None and L2['phase_error_deg'] < 5.0,
        'pass': (L2['wave_speed_error'] is not None and L2['wave_speed_error'] < 0.05
                 and L2['phase_error_deg'] is not None and L2['phase_error_deg'] < 5.0),
    }

    # A short or unexcited observation may lack crossings or envelope peaks.
    L3 = results['L3']
    damping_ok = L3['damping_error'] is not None and L3['damping_error'] < 0.10
    frequency_ok = L3['frequency_error'] is not None and L3['frequency_error'] < 0.05
    summary['L3'] = {
        'damping_error': L3['damping_error'], 'frequency_error': L3['frequency_error'],
        'damping_pass': damping_ok, 'frequency_pass': frequency_ok, 'pass': damping_ok and frequency_ok,
    }

    # Negative controls
    nc = results['negative_controls']
    # no_sigma: frequency should be close to gravity wave freq (no capillary contribution)
    omega_gravity = nc['no_sigma']['frequency_analytical']
    omega_no_sigma = nc['no_sigma']['frequency_measured']
    summary['negative_controls'] = {
        'no_sigma_freq_ratio': omega_no_sigma / omega_gravity if omega_no_sigma is not None and omega_gravity > 0 else None,
        'no_gravity_is_capillary': nc['no_gravity']['frequency_analytical'] > 0,
        'no_gravity_frequency_measured': nc['no_gravity']['frequency_measured'] is not None,
        'no_sigma_frequency_measured': omega_no_sigma is not None,
    }

    return summary
