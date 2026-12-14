"""Reconstruct material velocities from local staggered mass fractions for contact transport."""

import torch
from tensorfvm.two_phase_solver import dual_donor_increment


def dual_average(field, component):
    return (
        0.5 * (field[:, :-1] + field[:, 1:])
        if component == 1
        else 0.5 * (field[:-1] + field[1:])
    )


def phase_velocities(velocity, gas_mass_fraction, *, fraction_rms_floor=0., odd_reflection=False, affine_background=False):
    """Fit a local velocity difference between materials, retaining cell momentum."""
    if not 0. <= fraction_rms_floor <= 1.:
        raise ValueError("mass-fraction RMS floor must lie in [0, 1]")
    fraction = gas_mass_fraction
    padded_fraction = torch.nn.functional.pad(
        fraction[None, None], (1, 1, 1, 1), mode="replicate"
    )[0, 0]
    padded_velocity = torch.nn.functional.pad(
        velocity[None, None], (1, 1, 1, 1), mode="replicate"
    )[0, 0]
    ny, nx = fraction.shape
    fraction_variation = torch.zeros_like(velocity)
    velocity_covariance = torch.zeros_like(velocity)
    if fraction_rms_floor:
        velocity_variation = torch.zeros_like(velocity)
    # On a complete 3x3 stencil the two coordinate columns are orthogonal,
    # each with squared norm six. Project them out to identify a material
    # jump separately from a spatial gradient common to both phases.
    separate_gradient = affine_background and nx > 2 and ny > 2
    if separate_gradient:
        offsets = fraction.new_tensor([(-1,-1),(0,-1),(1,-1),(-1,0),(1,0),(-1,1),(0,1),(1,1)])
        def residuals(patch, centres):
            differences = torch.stack([
                patch[j:j+ny, i:i+nx][1:-1, 1:-1] - centres[1:-1, 1:-1]
                for j,i in ((0,0),(0,1),(0,2),(1,0),(1,2),(2,0),(2,1),(2,2))
            ])
            directions = offsets.to(differences)
            gradient = torch.einsum("ka,kji->aji", directions, differences) / 6
            return differences - torch.einsum("ka,aji->kji", directions, gradient)
        fraction_residual = residuals(padded_fraction, fraction)
        velocity_residual = residuals(padded_velocity, velocity)
    for j, i in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (2, 2)):
        delta = padded_fraction[j : j + ny, i : i + nx] - fraction
        fraction_variation += delta.square()
        dv = padded_velocity[j : j + ny, i : i + nx] - velocity
        velocity_covariance += delta * dv
        if fraction_rms_floor:
            velocity_variation += dv.square()
    eps = torch.finfo(velocity.dtype).eps
    if separate_gradient:
        residual_variation = fraction_residual.square().sum(dim=0)
        interior = (slice(1, -1), slice(1, -1))
        resolved = residual_variation > 1.e-8 * fraction_variation[interior]

        def select_resolved(original, projected):
            replacement = original.clone()
            replacement[interior] = torch.where(resolved, projected, original[interior])
            return replacement

        fraction_variation = select_resolved(fraction_variation, residual_variation)
        velocity_covariance = select_resolved(velocity_covariance, (fraction_residual*velocity_residual).sum(dim=0))
        if fraction_rms_floor:
            velocity_variation = select_resolved(velocity_variation, velocity_residual.square().sum(dim=0))
    if fraction_rms_floor:
        # Eight neighbours contribute to the squared mass-fraction variation.
        # A ridge penalty damps inferred slip when the local contrast is small.
        # A translating material jump is affine in gas mass fraction. Retain
        # that exact fit, damping only the locally unexplained variation.
        product = fraction_variation * velocity_variation
        unexplained = (1. - velocity_covariance.square() /
                       torch.where(product > 0., product, 1.)).clamp(0., 1.)
        unexplained = torch.where(unexplained > 128*eps, unexplained, 0.)
        denominator = fraction_variation + 8*fraction_rms_floor**2*unexplained
        slope = velocity_covariance / denominator.clamp_min(eps**2)
    else:
        slope = torch.where(
            fraction_variation > eps**2,
            velocity_covariance / fraction_variation.clamp_min(eps**2),
            0.0,
        )
    # Both extrapolated material velocities must stay in the observed envelope.
    gas_velocity = velocity + (1.0 - fraction) * slope
    liquid_velocity = velocity - fraction * slope
    if odd_reflection:
        maximum = velocity.abs().amax()
        minimum = -maximum
    else:
        minimum, maximum = velocity.amin(), velocity.amax()
    rise = torch.maximum(gas_velocity, liquid_velocity) - velocity
    fall = velocity - torch.minimum(gas_velocity, liquid_velocity)
    # Divide only where a bound is actually crossed. The correction and
    # available margin have velocity units, so a fixed epsilon here would
    # incorrectly suppress slip when the same field is expressed in large units.
    room_above = maximum - velocity
    room_below = velocity - minimum
    limit_rise = rise > room_above
    limit_fall = fall > room_below
    ones = torch.ones_like(velocity)
    up = torch.where(limit_rise, room_above, ones) / torch.where(limit_rise, rise, ones)
    down = torch.where(limit_fall, room_below, ones) / torch.where(limit_fall, fall, ones)
    factor = torch.minimum(up, down)
    slope = slope * factor
    return velocity + (1.0 - fraction) * slope, velocity - fraction * slope


def phase_increment(
    field,
    component,
    old_gas,
    new_gas,
    gas_fluxes,
    liquid_fluxes,
    gas_density,
    liquid_density,
    forward=(None, None),
    *,
    fraction_rms_floor=0.,
    odd_reflection=False,
    relative_momentum=False,
    affine_background=False,
    previous_slip=None,
    return_slip=False,
):
    """Transport material velocities and optionally return gas-minus-liquid velocity.

    previous_slip is the prior accepted step's interior dual-face field on this
    same mesh and component. Pure old faces bootstrap from the stencil fit.
    A common acceleration of both phases preserves their velocity difference.
    """
    old = dual_average(old_gas, component)
    new = dual_average(new_gas, component)
    if relative_momentum:
        mass_scale = max(gas_density, liquid_density)
        gas_density = gas_density / mass_scale
        liquid_density = liquid_density / mass_scale
    old_density = gas_density * old + liquid_density * (1.0 - old)
    new_density = gas_density * new + liquid_density * (1.0 - new)
    interior = (
        (slice(None), slice(1, -1)) if component == 1 else (slice(1, -1), slice(None))
    )
    u = field[interior]
    gas_mass_fraction = gas_density * old / old_density
    material = phase_velocities(u, gas_mass_fraction,
                                fraction_rms_floor=fraction_rms_floor, odd_reflection=odd_reflection,
                                affine_background=affine_background)
    momentum = torch.zeros_like(u)
    floor = 128 * torch.finfo(u.dtype).eps
    if previous_slip is not None:
        if previous_slip.shape != u.shape:
            raise ValueError("previous material slip must match the interior dual faces")
        mixed = (old > floor) & (1.0 - old > floor)
        material = (
            torch.where(mixed, u + (1.0 - gas_mass_fraction) * previous_slip, material[0]),
            torch.where(mixed, u - gas_mass_fraction * previous_slip, material[1]),
        )
    transported_velocities = [] if return_slip else None
    for state, previous, volume, fluxes, rho, positive in zip(
        material,
        (old, 1.0 - old),
        (new, 1.0 - new),
        (gas_fluxes, liquid_fluxes),
        (gas_density, liquid_density),
        forward,
    ):
        face = field.clone()
        face[interior] = state
        # The projection residual and PLIC compression can change the volume
        # relative to the face-flux balance. Advect on the geometric balance,
        # then assign the actual volume the transported material velocity.
        divergence = fluxes[0].diff(dim=1) + fluxes[1].diff(dim=0)
        capacity = (previous - dual_average(divergence, component)).clamp_min(
            0.0
        ) + floor
        change = dual_donor_increment(
            face,
            component,
            *fluxes,
            capacity,
            throughflow=True,
            multidimensional=True,
            forward=positive,
        )
        # Relative transport forms the change in momentum in the local moving
        # frame, avoiding subtraction of two large bulk velocities.
        transported = (state - u) + change if relative_momentum else state + change
        if return_slip:
            transported_velocities.append(state + change)
        momentum += rho * volume * transported
    velocity = momentum / new_density
    increment = velocity if relative_momentum else velocity - u
    if return_slip:
        return increment, transported_velocities[0] - transported_velocities[1]
    return increment


def symmetry_phase_increment(field, component, old_gas, new_gas, gas_fluxes, liquid_fluxes,
                             gas_density, liquid_density, *, fraction_rms_floor=0., relative_momentum=False,
                             affine_background=False, previous_slip=None, return_slip=False):
    """Increment on a left half tank with a free-slip symmetry plane at the right."""
    nx = old_gas.shape[1]
    width = min(nx, 4)  # material fit, throughflow and bounded dual correction
    if component not in (0, 1):
        raise ValueError("expected a horizontal or vertical MAC component")
    if any(torch.any(flux[:, -1] != 0.) for flux in (gas_fluxes[0], liquid_fluxes[0])):
        raise ValueError("horizontal phase flux must vanish on the symmetry plane")
    if component == 1 and torch.any(field[:, -1] != 0.):
        raise ValueError("normal velocity must vanish on the symmetry plane")

    def extend(value, normal_face=False):
        # Odd staggered reflection retains the centreline face only once.
        if normal_face:
            ghost = -value[:, -width-1:-1].flip((1,))
        else:
            ghost = value[:, -width:].flip((1,))
        return torch.cat((value, ghost), dim=1)

    def extend_flux(pair):
        return extend(pair[0], True), extend(pair[1])

    if previous_slip is not None:
        expected = (field.shape[0], nx-1) if component == 1 else (field.shape[0]-2, nx)
        if previous_slip.shape != expected:
            raise ValueError("previous material slip must match the interior dual faces")
        if component == 1:
            # Only interior faces carry slip. Insert the zero normal slip on
            # the symmetry plane before the sign-reversed interior ghosts.
            ghost = -previous_slip.flip((1,))[:, :width-1]
            wall = previous_slip.new_zeros((previous_slip.shape[0], 1))
            previous_slip = torch.cat((previous_slip, wall, ghost), dim=1)
        else:
            previous_slip = extend(previous_slip)
    result = phase_increment(
        extend(field, component == 1), component, extend(old_gas), extend(new_gas),
        extend_flux(gas_fluxes), extend_flux(liquid_fluxes), gas_density, liquid_density,
        fraction_rms_floor=fraction_rms_floor, odd_reflection=component == 1,
        relative_momentum=relative_momentum, affine_background=affine_background,
        previous_slip=previous_slip, return_slip=return_slip,
    )
    end = nx - int(component == 1)
    if return_slip:
        increment, slip = result
        return increment[:, :end], slip[:, :end].contiguous()
    return result[:, :end]


def periodic_phase_increment(
    field,
    component,
    old_gas,
    new_gas,
    gas_fluxes,
    liquid_fluxes,
    gas_density,
    liquid_density,
    forward=(None, None),
    *,
    fraction_rms_floor=0.,
    relative_momentum=False,
    affine_background=False,
):
    """Return the material momentum velocity increment on all periodic MAC faces.

    The staggered inputs repeat the seam in their face-normal direction.
    Extend the material fit and dual flux limiter across both periodic seams
    and return one increment per supplied velocity, including the repeated face.
    """
    if component not in (0, 1) or old_gas.ndim != 2 or new_gas.shape != old_gas.shape:
        raise ValueError("expected two-dimensional gas fractions and a MAC component")
    ny, nx = old_gas.shape
    # Four halo cells cover the material-velocity fit and dual FCT stencil.
    halo = 4
    iy = torch.arange(-halo, ny + halo + 1, device=field.device) % ny
    ix = torch.arange(-halo, nx + halo + 1, device=field.device) % nx

    def extend(value, face=None):
        rows = ny + int(face == 0)
        cols = nx + int(face == 1)
        if value.shape != (rows, cols):
            raise ValueError("incompatible periodic cell or staggered-face shape")
        if face is not None and not torch.equal(
            value.select(face, 0), value.select(face, -1)
        ):
            raise ValueError("periodic staggered face must repeat the seam")
        return value.index_select(0, iy[: rows + 2 * halo]).index_select(
            1, ix[: cols + 2 * halo]
        )

    def faces(pair):
        return (extend(pair[0], 1), extend(pair[1], 0)) if pair is not None else None

    increment = phase_increment(
        extend(field, component),
        component,
        extend(old_gas),
        extend(new_gas),
        faces(gas_fluxes),
        faces(liquid_fluxes),
        gas_density,
        liquid_density,
        forward=tuple(faces(pair) for pair in forward),
        relative_momentum=relative_momentum, affine_background=affine_background,
        fraction_rms_floor=fraction_rms_floor,
    )
    # phase_increment returns only the interior staggered faces, so index
    # zero in its normal dimension corresponds to extended face index one.
    row = halo - int(component == 0)
    col = halo - int(component == 1)
    return increment[row : row + field.shape[0], col : col + field.shape[1]]
