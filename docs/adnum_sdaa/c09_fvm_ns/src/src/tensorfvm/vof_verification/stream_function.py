"""Smooth velocity reconstruction from solenoidal face means on a rectangular MAC mesh."""
import math
import operator

import numpy as np
from scipy.interpolate import RectBivariateSpline


class MACStreamFunction:
    """Bicubic interpolating stream function for a steady field in a simply connected box.

    Inputs are face-averaged normal velocities on a uniform mesh with origin
    (0, 0). Reconstruct the vertex potential from integrated face fluxes, fixing
    the lower left vertex to zero. Differences between the interpolated vertex
    values reproduce the original face integrals. The velocity is (-ψ_y, ψ_x).
    """

    def __init__(self, u, v, dx, dy):
        u, v = np.asarray(u, dtype=float), np.asarray(v, dtype=float)
        if u.ndim != 2 or v.shape != (u.shape[0]+1, u.shape[1]-1):
            raise ValueError("expected staggered u(ny,nx+1) and v(ny+1,nx)")
        ny, nx = u.shape[0], v.shape[1]
        if min(nx, ny) < 3 or not all(math.isfinite(d) and d > 0 for d in (dx, dy)):
            raise ValueError("bicubic interpolation needs three cells per axis and positive spacing")
        if not np.isfinite(u).all() or not np.isfinite(v).all():
            raise ValueError("face velocities must be finite")
        flux_x, flux_y = u * dy, v * dx
        psi = np.zeros((ny+1, nx+1))
        psi[1:, 0] = -np.cumsum(flux_x[:, 0])
        psi[:, 1:] = psi[:, :1] + np.cumsum(flux_y, axis=1)
        scale = max(np.max(np.abs(flux_x)), np.max(np.abs(flux_y)))
        if np.max(np.abs(np.diff(psi, axis=0) + flux_x)) > 64*np.finfo(float).eps*(nx+ny)*scale:
            raise ValueError("face fluxes are incompatible with a single-valued stream function")
        self._x = np.arange(nx+1)*dx
        self._y = np.arange(ny+1)*dy
        self.extent = (self._x[-1], self._y[-1])
        self._spline = RectBivariateSpline(self._x, self._y, psi.T)

    def velocity(self, x, y):
        """Return horizontal and vertical components at broadcastable interior or boundary positions."""
        x, y = np.broadcast_arrays(x, y)
        if not np.all((0 <= x) & (x <= self.extent[0]) & (0 <= y) & (y <= self.extent[1])):
            raise ValueError("query outside the MAC mesh")
        return -self._spline.ev(x, y, dy=1), self._spline.ev(x, y, dx=1)

    def half_face_means(self):
        """Return the exact normal speed means on each lower/upper or left/right half-face."""
        return self.subface_means(2)

    def subface_means(self, count):
        """Integrate the normal speed on each of count equal-width strips per face."""
        count = operator.index(count)
        if count < 1:
            raise ValueError("count must be positive")
        nx, ny = len(self._x)-1, len(self._y)-1
        xs = np.linspace(0., self.extent[0], nx*count+1)
        ys = np.linspace(0., self.extent[1], ny*count+1)
        vertical = self._spline(self._x, ys).T
        horizontal = self._spline(xs, self._y).T
        u = -np.diff(vertical, axis=0).reshape(ny, count, nx+1).transpose(0, 2, 1)
        v = np.diff(horizontal, axis=1).reshape(ny+1, nx, count)
        return u*(count/self._y[1]), v*(count/self._x[1])

    def quadratic_face_samples(self):
        """Normal speed at the two ends and midpoint of each face, in tangential order."""
        xmid = .5*(self._x[:-1]+self._x[1:])
        ymid = .5*(self._y[:-1]+self._y[1:])
        at_u = -self._spline(self._x, self._y, dy=1).T
        at_v = self._spline(self._x, self._y, dx=1).T
        u = np.stack((at_u[:-1], -self._spline(self._x, ymid, dy=1).T, at_u[1:]), axis=-1)
        v = np.stack((at_v[:, :-1], self._spline(xmid, self._y, dx=1).T, at_v[:, 1:]), axis=-1)
        return u, v
