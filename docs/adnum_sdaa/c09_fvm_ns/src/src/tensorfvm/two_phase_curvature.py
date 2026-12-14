"""Height-function interface curvature for VOF fields (2-D).

Why this module exists
----------------------
``tensorfvm.two_phase_vof.interface_curvature`` differentiates the *cell
centred* normals with central differences: ``kappa = div(n)``, ``n = -grad(alpha)/|grad(alpha)|``.
That estimator is the historical default and is exact for a linear profile, but
it is not a convergent curvature estimator for a VOF colour function: the
magnitude is a grid-noise amplifier, and the band-averaged error of a static
circle does not fall with refinement.  Measured on the platform's own
verification case (R = 0.2 m, sigma/R = 0.35 Pa, ``docs/two-phase-surface-tension-audit``)
the band-mean error is

    n =  24   32   48   64
        +0.3% +10.0% +30.6% +2.4%

i.e. non-monotone and > 30% at n = 48.  That is a *verification* gap, not a
solver instability (the Young-Laplace pressure jump is inside 3% on all four
grids), but it blocks the claim "discrete curvature converges".

The fix implemented here is the height-function (HF) method, the standard VOF
curvature technique of Cummins, Francois & Kothe (2005), Francois et al. (2006)
and Popinet (2009):

* for each interface cell pick the scan direction in which the interface is
  most nearly perpendicular to the scan lines (``|n_y| >= |n_x|`` -> vertical
  scan); the height function is then single-valued,
* sample the interface height on three adjacent scan lines as the column sum
  of the volume fraction over a ``2m+1`` window,
* differentiate the height function twice with the central stencil and use the
  graph formula ``kappa = ± h'' / (1 + h'^2)^{3/2}``.

A smoothed normal selects the graph axis. All neighbouring column sums in
one derivative stencil use a common orientation. Reversing the phase side
reverses both the signed graph height and the normal factor in the curvature,
so the formula can be evaluated directly from the liquid-column sums.

Conventions match :func:`tensorfvm.two_phase_vof.interface_curvature`: the
normal points from liquid (``alpha ~ 1``) to gas (``alpha ~ 0``) and
``kappa = div(n)``, so for a circular drop of radius ``R`` the sign is
``kappa = +1/R`` everywhere on the interface.

References
----------
* Cummins, Francois & Kothe, Comput. Struct. 83 (2005) 425-434.
* Francois et al., J. Comput. Phys. 213 (2006) 141-173 (balanced CSF forces).
* Popinet, J. Comput. Phys. 228 (2009) 5838-5867 (height-function curvature).

All tensors are ``float64``, consistent with :mod:`tensorfvm.two_phase_vof`.
"""

from __future__ import annotations

import torch

from .two_phase_vof import interface_curvature, interface_normal as _normal, smooth_alpha

__all__ = [
    "HEIGHT_FUNCTION_STENCIL",
    "height_function",
    "height_function_curvature",
    "graph_height_curvature",
    "adaptive_height_curvature",
    "facet_normal_curvature",
]

#: half width (in cells) of the column-sum window used to sample the interface
#: height.  ``2*3+1 = 7`` cells is the value recommended by Popinet (2009) for
#: a second-order height function.
HEIGHT_FUNCTION_STENCIL = 3


def _central(a: torch.Tensor, axis: int, spacing: float) -> torch.Tensor:
    """First derivative along *axis* (1 = x, 0 = y), central interior."""
    d = torch.zeros_like(a)
    if axis == 1:
        d[:, 1:-1] = (a[:, 2:] - a[:, :-2]) / (2.0 * spacing)
        d[:, 0] = (a[:, 1] - a[:, 0]) / spacing
        d[:, -1] = (a[:, -1] - a[:, -2]) / spacing
    else:
        d[1:-1, :] = (a[2:, :] - a[:-2, :]) / (2.0 * spacing)
        d[0, :] = (a[1, :] - a[0, :]) / spacing
        d[-1, :] = (a[-1, :] - a[-2, :]) / spacing
    return d


def _window_sum(alpha: torch.Tensor, half: int, axis: int) -> torch.Tensor:
    """Sum of *alpha* over a ``2*half+1`` window along *axis* (0 = y, 1 = x).

    The domain edges are padded by replication, so the sum saturates (instead
    of collapsing) where the window leaves the box; the corresponding height is
    then a clipped value, which is the standard height-function treatment of
    scan lines that miss the interface.
    """
    a = alpha if axis == 0 else alpha.T
    n = a.shape[0]
    padded = torch.cat([a[:1].repeat(half, 1), a, a[-1:].repeat(half, 1)], dim=0)
    total = torch.zeros_like(a)
    for k in range(2 * half + 1):
        total += padded[k : k + n]
    return total if axis == 0 else total.T


def height_function(
    alpha: torch.Tensor,
    spacing: float,
    axis: int,
    *,
    half: int = HEIGHT_FUNCTION_STENCIL,
    normal: torch.Tensor | None = None,
) -> torch.Tensor:
    """Interface height sampled on every scan line of one direction.

    Parameters
    ----------
    alpha : (ny, nx) volume fraction (``1`` liquid, ``0`` gas).
    spacing : cell size along the scan direction (``dy`` for ``axis=0``).
    axis : ``0`` -> height measured in ``y`` on column scans (interface mostly
        horizontal); ``1`` -> height measured in ``x`` on row scans.
    half : half width of the summation window.
    normal : optional ``(ny, nx, 2)`` from a smoothed field, used to choose
        between the "liquid below/left" and "liquid above/right" branch.  When
        omitted it is built from *alpha* itself (fine for well resolved
        interfaces, ambiguous in pure-phase cells).

    Returns
    -------
    (ny, nx) tensor with the interface coordinate (in metres) for each scan
    line, clipped where the interface is outside the window.  The returned
    field is constant along the scan direction, so its derivatives along the
    scan lines are the derivatives of the interface shape.
    """
    ny, nx = alpha.shape
    if normal is None:
        n = _normal(alpha, 1.0, 1.0)
    else:
        n = normal
    comp = n[..., 1] if axis == 0 else n[..., 0]

    sums = _window_sum(alpha, half, axis)
    width = float(2 * half + 1)
    idx = torch.arange(ny if axis == 0 else nx, dtype=alpha.dtype, device=alpha.device)
    idx = idx[:, None] if axis == 0 else idx[None, :]
    base = (idx - half) * spacing
    # ``liquid on the low side of the interface`` (n_component > 0) -> the
    # interface sits at the top of the liquid column; otherwise the gas column
    # is below it and the interface sits at the top of the gas.
    lower = base + sums * spacing
    upper = base + (width - sums) * spacing
    return torch.where(comp > 0, lower, upper)


def height_function_curvature(
    alpha: torch.Tensor,
    dx: float,
    dy: float,
    *,
    half: int = HEIGHT_FUNCTION_STENCIL,
    smoothing: int = 2,
) -> torch.Tensor:
    """Mean curvature ``kappa = div(n)`` of the interface in a VOF field.

    Second-order height-function estimator (Cummins et al. 2005; Popinet 2009).
    Returns a ``(ny, nx)`` tensor; pure-phase cells (``|grad(alpha)| ~ 0``) are
    set to zero, matching :func:`tensorfvm.two_phase_vof.interface_curvature`.

    ``smoothing`` is the number of ``[1/4, 1/2, 1/4]`` passes applied to a copy
    of the colour field used to choose the scan axis. A value of zero
    selects the axis from the unsmoothed field.
    """
    ny, nx = alpha.shape
    half = int(max(1, min(half, (min(ny, nx) - 1) // 2)))

    guide = alpha if smoothing <= 0 else smooth_alpha(alpha, int(smoothing))
    n = _normal(guide, dx, dy)
    nx_c = n[..., 0]
    ny_c = n[..., 1]

    # The graph is either the lower boundary plus the liquid column or the
    # upper boundary minus it. With a common orientation the corresponding
    # normal factor cancels this sign throughout the derivative stencil.
    hv = _window_sum(alpha, half, 0) * dy
    hv1 = _central(hv, 1, dx)
    hv2 = _central(hv1, 1, dx)
    k_v = -hv2 / (1.0 + hv1 * hv1) ** 1.5

    hh = _window_sum(alpha, half, 1) * dx
    hh1 = _central(hh, 0, dy)
    hh2 = _central(hh1, 0, dy)
    k_h = -hh2 / (1.0 + hh1 * hh1) ** 1.5

    kappa = torch.where(ny_c.abs() >= nx_c.abs(), k_v, k_h)

    mag = torch.hypot(_central(alpha, 1, dx), _central(alpha, 0, dy))
    scale = float(mag.max())
    if scale > 0.0:
        kappa = torch.where(mag > 1e-8 * scale, kappa, torch.zeros_like(kappa))
    return kappa


def _variational_graph_curvature(heights, spacing):
    """Derivative of the discrete graph length per unit column width."""
    jump = heights.diff(dim=-1)
    tangent = jump / torch.sqrt(spacing**2 + jump.square())
    return -tangent.diff(dim=-1) / spacing


def _circular_graph_curvature(left, centre, right, spacing, fallback, *, return_support=False):
    """Fit a circular graph to three column means in units of one column width."""
    dl = (centre-left)/spacing
    dr = (right-centre)/spacing
    slope = (dl+dr)/2
    coefficient = (dr-dl)/(1+slope.square())
    # The graph satisfies y = p*x + K*(x²+y²)/2, with arbitrary height datum.
    # Mean differences remove that datum. Four-point Gauss quadrature resolves
    # each column without subtracting nearly identical circle primitives.
    points = slope.new_tensor([-.8611363115940526, -.3399810435848563,
                                .3399810435848563, .8611363115940526])/2
    weights = slope.new_tensor([.3478548451374539, .6521451548625461,
                               .6521451548625461, .3478548451374539])/2
    x = points + slope.new_tensor([[-1.], [0.], [1.]])
    valid = torch.ones_like(slope, dtype=torch.bool)
    tol = 64*torch.finfo(slope.dtype).eps
    for iteration in range(7):
        p, k = slope[:, None, None], coefficient[:, None, None]
        # Check the whole stencil. The quadratic discriminant is concave.
        valid = valid & (1-3*(slope*coefficient).abs()-2.25*coefficient.square() > .01)
        root = (1-2*p*k*x-(k*x).square()).clamp_min(.01).sqrt()
        y = (2*p*x+k*x.square())/(1+root)
        means = (y*weights).sum(-1)
        residual = means.diff(dim=-1)-torch.stack((dl, dr), dim=-1)
        if iteration == 6 or bool((~valid | (residual.abs().amax(dim=-1) <= tol)).all()):
            break
        # Implicit derivatives of y with respect to p and K.
        a,b = ((x/root*weights).sum(-1).diff(dim=-1)).unbind(-1)
        c,d = (((x.square()+y.square())/(2*root)*weights).sum(-1).diff(dim=-1)).unbind(-1)
        det = a*d-b*c
        valid = valid & (det.abs() > tol)
        det = torch.where(valid, det, 1.)
        r,s = residual.unbind(-1)
        slope = torch.where(valid, slope-(d*r-c*s)/det, slope)
        coefficient = torch.where(valid, coefficient-(a*s-b*r)/det, coefficient)
    fitted = valid & (residual.abs().amax(dim=-1) <= tol)
    value = torch.where(fitted, -coefficient/(spacing*(1+slope.square()).sqrt()), fallback)
    return (value, fitted) if return_support else value


def _parabolic_facet_fallback(fields, dx, dy, missing, fallback, bracketed=False, weighted_frame=False, facet_midpoint=False, integrate_segments=False, projected_average=False, arc_average=False, tangent_force=False):
    """Fit a quadratic to oriented PLIC facets around cells without a height graph."""
    h = min(dx, dy)
    nearby_length = torch.nn.functional.max_pool2d(fields[:1], 5, stride=1, padding=2)[
        0
    ]
    active = missing & (nearby_length > 0.0)
    if not torch.any(active):
        return fallback
    patches = torch.nn.functional.pad(fields, (2,) * 4).unfold(1, 5, 1).unfold(2, 5, 1)
    length, x, y, nx, ny = patches[:, active].unbind(0)
    shift = torch.arange(-2, 3, dtype=x.dtype, device=x.device)
    x = x + shift * (dx / h)
    y = y + shift[:, None] * (dy / h)
    if weighted_frame:
        # Kernel distances are in units of the smaller cell spacing. A short
        # facet disappearing at a vertex contributes continuously to the frame.
        kernel = length / (1. + x.square() + y.square()).square()
        mass = kernel.sum((-2, -1), keepdim=True).clamp_min(1.e-30)
        kernel = kernel / mass
        u = (kernel * nx).sum((-2, -1), keepdim=True)
        v = (kernel * ny).sum((-2, -1), keepdim=True)
        coherence = torch.hypot(u, v)
        u = u / coherence.clamp_min(1.e-30)
        v = v / coherence.clamp_min(1.e-30)
        x = x - (kernel * x).sum((-2, -1), keepdim=True)
        y = y - (kernel * y).sum((-2, -1), keepdim=True)
    else:
        nearest = (
            (x.square() + y.square())
            .masked_fill(length <= 0.0, torch.inf)
            .flatten(1)
            .argmin(1, keepdim=True)
        )

        def at_nearest(field):
            return field.flatten(1).gather(1, nearest).unsqueeze(-1)

        x = x - at_nearest(x)
        y = y - at_nearest(y)
        u, v = at_nearest(nx), at_nearest(ny)
    tangent = -v * x + u * y
    height = u * x + v * y
    alignment = (nx * u + ny * v).clamp_min(0.0)
    weight = length * alignment.square() / (1.0 + tangent.square() + height.square())
    total = weight.sum((-2, -1), keepdim=True).clamp_min(1.0e-30)

    def centred(field):
        return field - (weight * field).sum((-2, -1), keepdim=True) / total

    def weighted_sum(field):
        return (weight * field).sum((-2, -1))

    # Fit z=a+b*t+c*t². Centre the positional equations to eliminate a.
    # A segment contributes an additional squared tangent residual with
    # its centred second moment, length²/12, as the relative weight.
    t = centred(tangent)
    z = centred(height)
    segment_variance = length.square() / 12.0
    derivative_weight = segment_variance * alignment.square()
    # The projected tangential offset is uniform on each straight facet.
    # Its second moment shifts the mean of t² away from the midpoint value.
    q = centred(tangent.square() + derivative_weight) if integrate_segments else centred(tangent.square())
    normal_tangent = -nx * v + ny * u
    derivative_rhs = -segment_variance * alignment * normal_tangent
    tt = weighted_sum(t.square() + derivative_weight)
    tq = weighted_sum(t * q + 2 * tangent * derivative_weight)
    qq = weighted_sum(q.square() + 4 * tangent.square() * derivative_weight)
    if integrate_segments:
        # Var(offset²) = projected_length⁴/180 = (4/5) E[offset²]².
        qq = qq + weighted_sum((4./5.) * derivative_weight.square())
    tz = weighted_sum(t * z + derivative_rhs)
    qz = weighted_sum(q * z + 2 * tangent * derivative_rhs)
    determinant = tt * qq - tq.square()
    valid = (determinant > 1.0e-6 * tt * qq) & (tt > 1.0e-6) & (qq > 1.0e-6)
    if bracketed:
        # Two-sided slope support within 45 degrees of the central normal.
        support = (length > 0.) & (alignment >= 2.**-.5)
        valid &= (support & (tangent <= -.5)).any((-2,-1))
        valid &= (support & (tangent >= .5)).any((-2,-1))
    denominator = torch.where(valid, determinant, 1.0)
    slope = (qq * tz - tq * qz) / denominator
    second = 2.0 * (tt * qz - tq * tz) / denominator
    if facet_midpoint:
        # The intercept is at the fit origin. Evaluate the derivative at the
        # receiving segment centre when the cell actually contains a facet.
        target = torch.where(length[:, 2, 2] > 0., tangent[:, 2, 2], 0.)
        slope = slope + second * target
    estimate = -second / (h * (1.0 + slope.square()) ** 1.5)
    if projected_average or arc_average or tangent_force:
        # Project the actual receiver segment onto the tangent of the fit.
        half_span = .5 * length[:, 2, 2] * (nx[:, 2, 2] * u.flatten() + ny[:, 2, 2] * v.flatten()).abs()
        lo = slope - second * half_span
        hi = slope + second * half_span
        a, b = torch.asinh(lo), torch.asinh(hi)
        middle, half_gap = .5 * (b+a), .5 * (b-a)
        if arc_average:
            # Signed curvature integrates to tangent rotation. Divide by the
            # parabolic arc length over the same two projected endpoints.
            gap = 2 * second * half_span
            turn = torch.atan2(gap, 1 + lo * hi)
            turn_per_gap = torch.where(gap == 0, 1 / (1 + slope.square()),
                                       turn / torch.where(gap == 0, 1., gap))
            # Integral mean of sqrt(1+p²) with p=sinh(u). This form also
            # covers nearly coincident slopes without subtracting lengths.
            ratio = torch.where(half_gap == 0, 1., half_gap / torch.where(
                half_gap == 0, 1., torch.sinh(half_gap)))
            arc_per_projection = .5 * (ratio + torch.cosh(2*middle)*torch.cosh(half_gap)) / torch.cosh(middle)
            mean_factor = turn_per_gap / arc_per_projection
        else:
            # Exact divided difference of p/hypot(1,p).
            mean_factor = (torch.cosh(half_gap) / torch.cosh(middle)
                           / torch.cosh(a) / torch.cosh(b))
            if tangent_force:
                # Project the endpoint unit-tangent jump onto the chord normal.
                # The two tangent-component divided differences share a factor.
                mean_factor = mean_factor * (torch.cosh(middle) / torch.hypot(
                    torch.ones_like(slope), slope)).square()
        estimate = torch.where(half_span > 0, -second * mean_factor / h, estimate)
    if weighted_frame:
        # Opposing facets have a small resultant. Reduce the parabola's
        # contribution continuously where the frame is poorly determined.
        estimate = torch.lerp(fallback[active], estimate, coherence.flatten().square().clamp(max=1.))
    result = fallback.clone()
    result[active] = torch.where(valid, estimate, fallback[active])
    return result


def _bracket_facet_estimate(fields, source_weight, curvature, estimate, receivers, dx, dy):
    """Interpolate graph curvature across the receiving PLIC facet's tangent."""
    paired = torch.zeros_like(receivers)
    if not receivers.any():
        return estimate, paired

    def patch(field):
        padded = torch.nn.functional.pad(field, (2, 2, 2, 2))
        return padded.unfold(0, 5, 1).unfold(1, 5, 1)[receivers].flatten(1)

    shift = torch.arange(-2, 3, dtype=curvature.dtype, device=curvature.device)
    oy, ox = torch.meshgrid(shift, shift, indexing="ij")
    h = min(dx, dy)
    rx = patch(fields[1]) - fields[1][receivers][:, None] + ox.flatten() * (dx/h)
    ry = patch(fields[2]) - fields[2][receivers][:, None] + oy.flatten() * (dy/h)
    nx = fields[3][receivers][:, None]
    ny = fields[4][receivers][:, None]
    tangent = nx*ry - ny*rx
    across = nx*rx + ny*ry
    aligned = nx*patch(fields[3]) + ny*patch(fields[4]) > 2**-.5
    valid = (patch(source_weight) > 0.) & aligned & (across.abs() <= tangent.abs())
    distance = rx.square() + ry.square()
    left = distance.masked_fill(~(valid & (tangent < 0.)), torch.inf)
    right = distance.masked_fill(~(valid & (tangent > 0.)), torch.inf)
    li, ri = left.argmin(1, keepdim=True), right.argmin(1, keepdim=True)
    bracket = torch.isfinite(left.gather(1, li)) & torch.isfinite(right.gather(1, ri))
    lt, rt = tangent.gather(1, li), tangent.gather(1, ri)
    samples = patch(curvature)
    linear = (rt*samples.gather(1, li) - lt*samples.gather(1, ri)) / torch.where(bracket, rt-lt, 1.)
    paired[receivers] = bracket.flatten()
    estimate = estimate.clone()
    estimate[paired] = linear[bracket]
    return estimate, paired


def _limited_graph_increment(curvature, source_weight, normal, axis, forward):
    """Extrapolate a donor's curvature only across two agreeing, aligned differences."""
    values = curvature.movedim(axis, 0)
    supported = (source_weight > 0).movedim(axis, 0)
    directions = normal.movedim(axis, 0)
    if not forward:
        values, supported, directions = (x.flip((0,)) for x in (values, supported, directions))
    change = torch.zeros_like(values)
    near = values[2:] - values[1:-1]
    far = values[1:-1] - values[:-2]
    aligned = (directions[1:] * directions[:-1]).sum(-1) > 2**-.5
    valid = supported[2:] & supported[1:-1] & supported[:-2] & aligned[1:] & aligned[:-1]
    limited = torch.sign(near) * torch.minimum(near.abs(), far.abs())
    change[2:] = torch.where(valid & (near*far > 0.), limited, 0.)
    if not forward:
        change = change.flip((0,))
    return change.movedim(0, axis)


def adaptive_height_curvature(alpha, dx, dy, *, smoothing=3, facet_fallback=False, fourth_order=False,
                              variational=False, coverage=None, parabola_fallback=False, bracketed=False, weighted_frame=False, circular_graph=False, extend_circular_graph=False, fitted_donors=False, resolved_donors=False, length_weighted_donors=False, angular_donors=False, include_receiver_facet=False, opposite_donors=False, facet_midpoint=False, integrate_segments=False, projected_average=False, arc_average=False, tangent_force=False, limited_extension=False):
    """Use three neighbouring, single-interface heights where a monotone graph exists.

    Try the shortest complete, monotone column shared by all three heights.
    An interface crossing a column twice cannot define a graph in that window.
    With fourth_order, use five consistent columns to differentiate cell-average
    heights to fourth order where available. Elsewhere retain the three-column
    estimator, smoothed divergence or, when requested, a local facet fit.
    The variational option differentiates graph length on each valid patch.
    circular_graph fits three column means to a circular arc and uses the
    three-column difference wherever the fitted arc cannot span the stencil.
    """
    if limited_extension and (angular_donors or opposite_donors):
        raise ValueError("limited donor slopes require the ordinary one-sided donor average")
    tangent_force = tangent_force or limited_extension
    if sum((projected_average, arc_average, tangent_force)) > 1:
        raise ValueError("choose one curvature averaging measure")
    if projected_average or arc_average or tangent_force:
        integrate_segments = facet_midpoint = resolved_donors = True
    weighted_frame = weighted_frame or facet_midpoint
    if opposite_donors and (angular_donors or include_receiver_facet):
        raise ValueError("opposite donors require length-only weighting")
    if angular_donors and include_receiver_facet:
        raise ValueError("choose either angular or receiver-facet weighting")
    length_weighted_donors = length_weighted_donors or angular_donors or include_receiver_facet or opposite_donors
    resolved_donors = resolved_donors or length_weighted_donors
    if resolved_donors:
        parabola_fallback = True
    extend_circular_graph = extend_circular_graph or fitted_donors or resolved_donors
    circular_graph = circular_graph or extend_circular_graph
    if sum((fourth_order, variational, circular_graph)) > 1:
        raise ValueError("choose one graph differentiation rule")
    guide = smooth_alpha(alpha, smoothing)
    normal = _normal(guide, dx, dy)
    if parabola_fallback or bracketed or weighted_frame:
        fields = torch.stack(_facet_geometry(alpha,dx,dy,None,False))
        fallback = _fit_facet_normals(alpha,dx,dy,fields,smoothing,False,False,2)
    elif facet_fallback:
        fallback = facet_normal_curvature(alpha,dx,dy,smoothing=smoothing)
    else:
        fallback = interface_curvature(guide,dx,dy)

    def graph(field, along, across):
        rows, cols = field.shape
        valid = torch.zeros_like(field, dtype=torch.bool)
        kappa = torch.zeros_like(field)
        fitted_five = torch.zeros_like(valid) if fourth_order and cols >= 5 else None
        supported = torch.zeros_like(valid) if fitted_donors else None
        if cols < 3:
            return kappa, valid, supported
        for half in range(1, min(HEIGHT_FUNCTION_STENCIL, (rows-1)//2)+1):
            window = field.unfold(0, 2*half+1, 1)
            first, last = window[..., 0], window[..., -1]
            change = window.diff(dim=-1)
            tol = 1.e-10
            rising = (first <= tol) & (last >= 1.-tol) & (change.amin(-1) >= -tol)
            falling = (first >= 1.-tol) & (last <= tol) & (change.amax(-1) <= tol)
            consistent = (rising.unfold(1, 3, 1).all(-1) | falling.unfold(1, 3, 1).all(-1))
            slot = (slice(half, -half), slice(1, -1))
            use = consistent & ~valid[slot]
            heights = window.sum(-1)*along
            left, centre, right = heights[:, :-2], heights[:, 1:-1], heights[:, 2:]
            if variational:
                curvature = _variational_graph_curvature(heights, across)
            else:
                slope = (right-left)/(2.*across)
                curvature = -(right-2.*centre+left)/(across**2 * (1.+slope.square())**1.5)
            if circular_graph and bool(use.any()):
                value, fitted = _circular_graph_curvature(
                    left[use], centre[use], right[use], across, curvature[use], return_support=True
                )
                curvature[use] = value
                if fitted_donors:
                    supported[slot] |= torch.zeros_like(use).masked_scatter(use, fitted)
            kappa[slot] = torch.where(use, curvature, kappa[slot])
            valid[slot] |= consistent
            if fitted_five is not None:
                five = rising.unfold(1, 5, 1).all(-1) | falling.unfold(1, 5, 1).all(-1)
                far_left, left, centre, right, far_right = heights.unfold(1, 5, 1).unbind(-1)
                # Remove the leading truncation errors of the centred
                # differences, including the contribution from cell averaging.
                span = right-left
                slope5 = (.5*span - (5./48.)*(far_right-far_left-2.*span))/across
                inner_diff = (right-centre)+(left-centre)
                outer_diff = (far_left-centre)+(far_right-centre)
                second = (inner_diff - (outer_diff-4.*inner_diff)/8.)/across**2
                value = -second/(1.+slope5.square())**1.5
                inner = (slice(half, -half), slice(2, -2))
                kappa[inner] = torch.where(five & ~fitted_five[inner], value, kappa[inner])
                fitted_five[inner] |= five
        return kappa, valid, supported

    vertical, ok_y, fit_y = graph(alpha, dy, dx)
    horizontal, ok_x, fit_x = graph(alpha.T, dx, dy)
    # Equal-magnitude normals represent the crossing of two valid graph
    # orientations. Blend the two estimates continuously by normal strength.
    wy = normal[..., 1].square()*ok_y
    wx = normal[..., 0].square()*ok_x.T
    weight = wx+wy
    if coverage is not None:
        coverage.update(vertical=ok_y, horizontal=ok_x.T, used_graph=weight>0.)
    if parabola_fallback or bracketed or weighted_frame:
        missing = weight <= 0.
        if bracketed:
            # A single pure-phase rim around the fit stencil encloses a whole
            # component. Fitting its near side as an open arc is ambiguous.
            missing &= ~_enclosed_interface(alpha, 3)
        fallback = _parabolic_facet_fallback(fields,dx,dy,missing,fallback,bracketed,weighted_frame,facet_midpoint,integrate_segments,projected_average,arc_average,tangent_force)
    result = torch.where(weight > 0., (wy*vertical + wx*horizontal.T)/weight.clamp_min(1.e-30),
                         fallback)
    if extend_circular_graph:
        # Extend across a shared face from an already supported mixed cell.
        # The normal check excludes neighbours across a fold. Never iterate
        # the extension, so unsupported regions retain their local facet fit.
        mixed = alpha*(1-alpha)
        source_weight = mixed*(weight > 0.)
        if resolved_donors:
            # A near-pure neighbour may carry only roundoff-sized phase mass.
            # Normalizing its weight would still transfer its full curvature.
            if length_weighted_donors:
                # Integrate donor curvature over its reconstructed arc segment.
                source_weight = fields[0] * (weight > 0.) * (mixed > 0.)
            else:
                source_weight = source_weight * (fields[0] > 0.)
        if fitted_donors:
            # A monotone height stencil may still reject the circular fit.
            # Every orientation contributing to a donor must have converged.
            source_weight = source_weight * ((wy == 0.) | fit_y) * ((wx == 0.) | fit_x.T)
        total = torch.zeros_like(alpha)
        moment = torch.zeros_like(alpha)
        if angular_donors:
            has_aligned = torch.zeros_like(alpha, dtype=torch.bool)
        for axis in (0, 1):
            lo = (slice(None, -1), slice(None)) if axis == 0 else (slice(None), slice(None, -1))
            hi = (slice(1, None), slice(None)) if axis == 0 else (slice(None), slice(1, None))
            cosine = (normal[lo]*normal[hi]).sum(-1)
            threshold = 2**-.5
            aligned = cosine > threshold
            if angular_donors:
                confidence = ((cosine - threshold) / (1. - threshold)).clamp(0., 1.)
            for donor, target, forward in ((lo, hi, True), (hi, lo, False)):
                if angular_donors:
                    # Retain the local estimate for the unaligned fraction of
                    # each facet. A lone donor thus fades continuously too.
                    share = source_weight[donor]
                    value = confidence*(result[donor]-result[target])
                    has_aligned[target] |= (share > 0.) & aligned
                else:
                    share = source_weight[donor]*aligned
                    value = result[donor]
                    if limited_extension:
                        value = value + _limited_graph_increment(result, source_weight, normal, axis, forward)[donor]
                total[target] += share
                moment[target] += share*value
        use = (weight == 0.) & (mixed > 0.) & (total > 0.)
        if resolved_donors:
            use = use & (fields[0] > 0.)
        if angular_donors:
            use &= has_aligned
        if coverage is not None:
            coverage["extended_graph"] = use
        if include_receiver_facet:
            # Include the curvature of the receiving facet in the same
            # length-weighted quadrature as the aligned neighbouring facets.
            moment = moment + fields[0]*result
            total = total + fields[0]
        estimate = moment/torch.where(use, total, 1.)
        if opposite_donors:
            estimate, paired = _bracket_facet_estimate(fields, source_weight, result, estimate, use, dx, dy)
            if coverage is not None:
                coverage["opposite_pair"] = paired
        result = torch.where(use, result + estimate if angular_donors else estimate, result)
    return result


def graph_height_curvature(alpha, dx, dy, *, smoothing=3, variational=False):
    """Curvature from liquid column depths on a single-valued horizontal interface.

    A three-column stencil uses the complete phase inventory in each column.
    Outside a single crossing with consistent orientation, use the local
    adaptive height estimator. Wall stencils can be supplied by reflection.
    """
    if alpha.shape[0] < 2 or alpha.shape[1] < 3:
        return adaptive_height_curvature(alpha, dx, dy, smoothing=smoothing)
    phase = alpha >= .5
    single = (phase[1:] != phase[:-1]).sum(dim=0) == 1
    orientation = phase[0]
    valid = single[:-2] & single[1:-1] & single[2:]
    valid &= (orientation[:-2] == orientation[1:-1]) & (orientation[1:-1] == orientation[2:])
    depth = alpha.sum(dim=0)*dy
    if variational:
        # Derivative of the resolved graph length with respect to column volume.
        kappa = _variational_graph_curvature(depth, dx)
    else:
        slope = (depth[2:]-depth[:-2])/(2.*dx)
        kappa = -(depth[2:]-2.*depth[1:-1]+depth[:-2])/(dx**2*(1.+slope.square())**1.5)
    result = adaptive_height_curvature(alpha, dx, dy, smoothing=smoothing)
    result[:,1:-1] = torch.where(valid, kappa, result[:,1:-1])
    return result


def _enclosed_interface(alpha, radius):
    """Cells surrounded by a square rim of a single pure phase."""
    width = 2 * radius + 1
    padded = torch.nn.functional.pad(alpha[None, None], (radius,) * 4, mode="replicate")[0, 0]
    rows = padded.unfold(1, width, 1)
    cols = padded.unfold(0, width, 1)
    bottom, top = rows[:-2*radius], rows[2*radius:]
    left, right = cols[:, :-2*radius], cols[:, 2*radius:]
    rim = (bottom, top, left, right)
    liquid = torch.ones_like(alpha, dtype=torch.bool)
    gas = torch.ones_like(liquid)
    for side in rim:
        liquid &= side.amin(-1) >= 1. - 1.e-12
        gas &= side.amax(-1) <= 1.e-12
    return liquid | gas


def _facet_geometry(alpha, dx, dy, phase_moments, align_moment_normals):
    """Return length, centred midpoint and unit normal in coordinates scaled by min(dx,dy)."""
    from .vof_plic import moment_aligned_normal, plane_constant, reconstruct

    if align_moment_normals and phase_moments is None:
        raise ValueError("moment-normal alignment requires phase moments")
    normal, cut = reconstruct(alpha, method="elvira")
    if phase_moments is not None:
        fitted = moment_aligned_normal(alpha, phase_moments, normal)
        if align_moment_normals:
            # A single facet cannot represent opposed interface directions.
            # Weight the moment normal by positive alignment with the volume
            # reconstruction, as in the oriented patch fit below.
            alignment = (normal * fitted).sum(dim=-1, keepdim=True).clamp(0., 1.)
            normal = torch.nn.functional.normalize(torch.lerp(normal, fitted, alignment.square()), dim=-1)
        else:
            normal = fitted
        cut = plane_constant(alpha, normal)
    nx, ny = normal.unbind(-1)
    # Clip p + t*(-ny,nx) against both coordinate slabs of the unit cell.
    px, py = cut * nx, cut * ny

    def bounds(p, direction):
        moving = direction != 0.
        safe = torch.where(moving, direction, 1.)
        a, b = -p / safe, (1. - p) / safe
        return (torch.where(moving, a.minimum(b), -torch.inf),
                torch.where(moving, a.maximum(b), torch.inf))

    lx, hx = bounds(px, -ny)
    ly, hy = bounds(py, nx)
    lo, hi = lx.maximum(ly), hx.minimum(hy)
    mid = .5 * (lo + hi)
    # Scale distances by h before the regression, including on rectangular grids.
    h = min(dx, dy)
    sx, sy = dx / h, dy / h
    mx = (px - mid * ny - .5) * sx
    my = (py + mid * nx - .5) * sy
    weight = (hi - lo).clamp_min(0.) * torch.hypot(ny * sx, nx * sy)
    weight = torch.where((alpha > 1.e-12) & (alpha < 1. - 1.e-12), weight, 0.)
    norm = torch.hypot(nx / sx, ny / sy)
    return weight, mx, my, nx / (norm * sx), ny / (norm * sy)


def facet_normal_curvature(alpha, dx, dy, *, smoothing=3, oriented=False, preserve_enclosed=False, phase_moments=None,
                           align_moment_normals=False, facet_radius=2):
    """Fit the variation of PLIC unit normals on a 3×3 or 5×5 patch.

    On a circle the difference of two outward unit normals is exactly the
    signed curvature times the displacement between their points. Subtracting
    local weighted means removes the circle centre from the fit. On a line
    all normals agree. Use smoothed divergence when the patch has insufficient
    interfacial extent for the slope to be determined. With oriented=True,
    weight neighbours by their positive normal alignment with the nearest
    facet midpoint to avoid fitting across opposing sides of a thin layer.
    With preserve_enclosed, use all facet orientations for a small component
    surrounded by a single pure phase on the rim of a 13 × 13 neighbourhood.
    Optional phase_moments are the integrals of (x-.5,y-.5) over the alpha
    phase in unit-cell coordinates. They orient the facets where identifiable.
    align_moment_normals weights their direction by squared positive alignment
    with the ELVIRA normal before fitting the surface curvature.
    """
    if type(facet_radius) is not int or facet_radius not in (1, 2):
        raise ValueError("facet_radius must be one or two cells")
    fields = torch.stack(_facet_geometry(alpha, dx, dy, phase_moments, align_moment_normals))
    return _fit_facet_normals(alpha,dx,dy,fields,smoothing,oriented,preserve_enclosed,facet_radius)


def _fit_facet_normals(alpha,dx,dy,fields,smoothing,oriented,preserve_enclosed,facet_radius):
    h = min(dx, dy)
    sx, sy = dx / h, dy / h
    width = 2 * facet_radius + 1
    padded = torch.nn.functional.pad(fields, (facet_radius,) * 4)
    w, x, y, u, v = padded.unfold(1, width, 1).unfold(2, width, 1).unbind(0)
    shifts = torch.arange(-facet_radius, facet_radius + 1, dtype=x.dtype, device=x.device)
    x = x + sx * shifts
    y = y + sy * shifts[:, None]
    if oriented or preserve_enclosed:
        distance2 = (x.square() + y.square()).masked_fill(w <= 0., torch.inf)
        index = distance2.flatten(-2).argmin(-1, keepdim=True)
        ref_u = u.flatten(-2).gather(-1, index).unsqueeze(-1)
        ref_v = v.flatten(-2).gather(-1, index).unsqueeze(-1)
        alignment = (ref_u * u + ref_v * v).clamp_min(0.)
        factor = alignment.square()
        if preserve_enclosed:
            # A complete isolated drop supplies normals around the same centre.
            # Its opposing sides constrain the curvature of that one component.
            enclosed = _enclosed_interface(alpha, radius=6)
            factor = torch.where(enclosed[..., None, None], 1.0, factor)
        w = w * factor
    dims = (-2, -1)
    total = w.sum(dim=dims, keepdim=True)

    def centred(value):
        return value - (w * value).sum(dim=dims, keepdim=True) / total.clamp_min(1.e-30)

    x, y = centred(x), centred(y)
    spread = (w * (x.square() + y.square())).sum(dim=dims)
    # Centred positions sum to zero, so the normal mean drops out.
    covariance = (w * (x * u + y * v)).sum(dim=dims)
    scale = total[..., 0, 0]
    valid = (scale > 0.) & (spread > 1.e-8 * scale)
    fallback = interface_curvature(smooth_alpha(alpha, smoothing), dx, dy)
    return torch.where(valid, covariance / (spread.clamp_min(1.e-30) * h), fallback)
