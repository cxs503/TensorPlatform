"""Weak work of a prescribed pressure jump against the reconstructed liquid indicator."""
import numpy as np


from .two_phase_curvature import adaptive_height_curvature


def _smooth_cut_curvature(curvature, weights):
    """Exchange weighted curvature only across edges shared by mixed cells.

    Each of the four neighbours receives at most one eighth of the donor
    weight. This keeps the updated curvature within its local range and
    preserves the sum weighted by alpha*(1-alpha).
    """
    change = np.zeros_like(curvature)
    for axis in (0, 1):
        k, w, delta = (np.moveaxis(values, axis, 0) for values in (curvature, weights, change))
        exchange = .125 * np.minimum(w[:-1], w[1:]) * (k[1:] - k[:-1])
        delta[:-1] += exchange
        delta[1:] -= exchange
    np.divide(change, weights, out=change, where=weights > 0.)
    return curvature + change


def vertex_jump(alpha, spacing, sigma, *, fourth_order=False, smooth_curvature=False, graph_vertices=False, cubic_graph_vertices=False):
    """Average cell curvature at each vertex, weighting cuts by liquid/gas coexistence."""
    coverage = {} if graph_vertices or cubic_graph_vertices else None
    curvature = adaptive_height_curvature(alpha, spacing, spacing, smoothing=3,
                                           facet_fallback=True, parabola_fallback=True, fourth_order=fourth_order, coverage=coverage).numpy()
    a = alpha.numpy()
    weights = a * (1.-a)
    if smooth_curvature:
        curvature = _smooth_cut_curvature(curvature, weights)
    # At a grid-aligned material face both incident cells can be pure.
    # Use the arithmetic curvature there so aligned interfaces still exert traction.
    weights = np.pad(weights, 1, mode="edge")
    curvature = np.pad(curvature, 1, mode="edge")

    def adjacent_sum(values):
        return values[:-1,:-1] + values[:-1,1:] + values[1:,:-1] + values[1:,1:]

    total = adjacent_sum(weights)
    value = .25 * adjacent_sum(curvature)
    np.divide(adjacent_sum(weights*curvature), total, out=value, where=total>0.)
    if coverage is not None:
        # A complete height column also defines curvature in adjacent pure cells.
        # Sample all four cell centres symmetrically only where every estimate
        # has graph support, preserving the mixed-cell rule elsewhere.
        graph = np.pad(coverage["used_graph"].numpy().astype(int), 1, mode="edge")
        value = np.where(adjacent_sum(graph) == 4, .25*adjacent_sum(curvature), value)
    if cubic_graph_vertices:
        # Interpolate along four columns of the same graph orientation, then
        # average its two incident rows. Leave near-wall and ambiguous cuts
        # on the four-centre reconstruction.
        for transpose, along, other in ((False, "vertical", "horizontal"),
                                        (True, "horizontal", "vertical")):
            field = curvature[1:-1, 1:-1]
            supported = (coverage[along] & ~coverage[other] & coverage["used_graph"]).numpy()
            vertices = value
            if transpose:
                field, supported, vertices = field.T, supported.T, vertices.T
            if field.shape[1] < 4:
                continue
            stencil = np.lib.stride_tricks.sliding_window_view(field, 4, axis=1)
            valid = np.lib.stride_tricks.sliding_window_view(supported, 4, axis=1).all(-1)
            centre = (9*(stencil[..., 1]+stencil[..., 2]) - stencil[..., 0] - stencil[..., 3])/16
            np.copyto(vertices[1:-1, 2:-2], .5*(centre[:-1]+centre[1:]), where=valid[:-1] & valid[1:])
    return sigma * value


def jump_force(nodes, area, first, mixed, spacing):
    """Integrate q grad(alpha) on both interior RT0 test-face families.

    The continuous bilinear extension q is supplied on vertices. Integration
    by parts includes a jump in the reconstructed indicator across cell edges.
    The cell moments use unit coordinates centred at the cell midpoint.
    """
    lower_left, lower_right = nodes[:-1, :-1], nodes[:-1, 1:]
    upper_left, upper_right = nodes[1:, :-1], nodes[1:, 1:]
    centre = .25 * (lower_left + lower_right + upper_left + upper_right)
    dx = .5 * ((lower_right - lower_left) + (upper_right - upper_left))
    dy = .5 * ((upper_left - lower_left) + (upper_right - lower_right))
    cross = (upper_right - upper_left) - (lower_right - lower_left)
    x, y = first[..., 0], first[..., 1]
    pressure_integral = centre * area + dx * x + dy * y + cross * mixed

    def component(slope, along, across, axis):
        mean_gradient = slope * area + cross * across
        signed = pressure_integral + slope * along + cross * mixed
        high = -.5 * mean_gradient - signed
        low = -.5 * mean_gradient + signed
        high, low = np.moveaxis(high, axis, -1), np.moveaxis(low, axis, -1)
        return np.moveaxis((high[..., :-1] + low[..., 1:]) / spacing, -1, axis)

    return component(dx, x, y, 1), component(dy, y, x, 0)


def subdivide_nodes(nodes, refinement):
    """Sample each bilinear cell extension at its uniform subgrid vertices."""
    def interpolate_axis(values):
        steps = np.arange((values.shape[-1] - 1) * refinement + 1)
        i, r = np.divmod(steps, refinement)
        return values[..., i] + (values[..., np.minimum(i + 1, values.shape[-1] - 1)] - values[..., i]) * (r / refinement)
    return interpolate_axis(interpolate_axis(nodes).T).T
