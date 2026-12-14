"""Integrate a cell-centred pressure field on the four sides of a rectangular tank."""
import math

import torch


def tank_pressure_load(pressure, dx, dy, *, resolve_walls=False):
    """Return fluid-on-wall pressure force and centre moment per unit depth.

    Pressure is in Pa, spacing in m. Reconstruct each face pressure by linear
    extrapolation from its two adjacent cell means. Integrate linearly varying
    tangential profiles with a second-order correction for their first moment.
    With resolve_walls, return the signed load on each wall after subtracting
    the spatial mean pressure. All moments use the same tank centre.
    """
    if pressure.ndim != 2 or min(pressure.shape) < 2 or not pressure.is_floating_point():
        raise ValueError("expected a floating pressure grid with at least two rows and columns")
    if not all(math.isfinite(s) and s > 0 for s in (dx,dy)):
        raise ValueError("expected positive finite cell spacing")
    # Remove a single gauge value before extrapolation to preserve small differences.
    p = pressure - pressure[0,0]
    horizontal = 1.5*(p[:,-1]-p[:,0]) - .5*(p[:,-2]-p[:,1])
    vertical = 1.5*(p[-1]-p[0]) - .5*(p[-2]-p[1])

    def moment(profile, step):
        coordinate = torch.arange(len(profile), dtype=p.dtype, device=p.device) - (len(profile)-1)/2
        # Within each boundary segment integrate r*p using the local slope.
        slope = torch.empty_like(profile)
        slope[0], slope[-1] = profile[1]-profile[0], profile[-1]-profile[-2]
        slope[1:-1] = .5*(profile[2:]-profile[:-2])
        return step**2*((coordinate*profile).sum()+slope.sum()/12)

    result = dict(force_x_N_per_m=(dy*horizontal.sum()).item(),
                force_y_N_per_m=(dx*vertical.sum()).item(),
                moment_about_centre_N=(moment(vertical,dx)-moment(horizontal,dy)).item())
    if resolve_walls:
        relative = p - p.mean()
        left = -(1.5*relative[:,0] - .5*relative[:,1])
        right = 1.5*relative[:,-1] - .5*relative[:,-2]
        bottom = -(1.5*relative[0] - .5*relative[1])
        top = 1.5*relative[-1] - .5*relative[-2]
        walls = {}
        for name, profile in (("left",left),("right",right)):
            walls[name] = dict(force_x_N_per_m=(dy*profile.sum()).item(), force_y_N_per_m=0.,
                               moment_about_centre_N=-moment(profile,dy).item())
        for name, profile in (("bottom",bottom),("top",top)):
            walls[name] = dict(force_x_N_per_m=0., force_y_N_per_m=(dx*profile.sum()).item(),
                               moment_about_centre_N=moment(profile,dx).item())
        result["walls_relative_to_mean_pressure"] = walls
    return result


def tank_vertical_momentum(alpha, v, dx, dy, rho_liquid, rho_gas):
    """Return mixture mass and vertical momentum per unit depth from SI MAC data.

    Alpha is the cell-mean liquid fraction. Reconstruct the cell velocity by
    averaging its bounding vertical-face speeds; the reported momentum uses
    the resulting product of cell means.
    """
    if alpha.ndim != 2 or v.shape != (alpha.shape[0]+1,alpha.shape[1]):
        raise ValueError("expected cell liquid fractions and bounding vertical-face velocities")
    if not all(math.isfinite(q) and q > 0 for q in (dx,dy,rho_liquid,rho_gas)):
        raise ValueError("spacing and densities must be positive and finite")
    density = rho_gas + (rho_liquid-rho_gas)*alpha
    velocity = .5*(v[:-1]+v[1:])
    area = dx*dy
    return dict(mass_kg_per_m=(area*density.sum()).item(),
                momentum_y_N_s_per_m=(area*(density*velocity).sum()).item())
