"""Fourth-order CK local predictor / conservative one-step DG for smooth Burgers.

Exact spatial jets of modal polynomials, analytic or nested AD time jets.
No limiter, shock qualification, or change to the existing RK solver.
"""
from __future__ import annotations

import math
import numpy as np
import torch
from torch.func import jvp

from .burgers_1d import _operators, initial_profile


def time_jet(z, backend='analytic'):
    """Return u, u_t, u_tt, u_ttt at t=0 from [u,u_x,u_xx,u_xxx]."""
    if z.shape[-1] != 4 or z.dtype != torch.float64 or not bool(torch.isfinite(z).all()):
        raise ValueError('finite FP64 spatial jets required')
    u, a, b, c = z.unbind(-1)
    if backend == 'analytic':
        return torch.stack((u, -u*a, 2*u*a*a+u*u*b,
                            -6*u*a**3-9*u*u*a*b-u**3*c), -1)
    if backend != 'ad':
        raise ValueError('unknown time derivative backend')

    def field(x):
        w, p, q, r = x.unbind(-1)
        # Spatial derivatives of -u*u_x through order two. The fourth
        # component is immaterial to the first component through order 3.
        return torch.stack((-w*p, -p*p-w*q, -3*p*q-w*r, torch.zeros_like(w)), -1)

    def first(x):
        return field(x)[..., 0]

    def second(x):
        return jvp(first, (x,), (field(x),))[1]

    return torch.stack((u, first(z), second(z), jvp(second, (z,), (field(z),))[1]), -1)


class AderBurgers:
    """P0--P3 modal DG, local CK predictor, Rusanov corrector, periodic unit line."""

    def __init__(self, cells, degree=3):
        if type(cells) is not int or cells < 2 or degree not in (0, 1, 2, 3):
            raise ValueError('cells>=2 and degree P0--P3 required')
        self.cells, self.degree, self.h = cells, degree, 1/cells
        self.centers = (torch.arange(cells, dtype=torch.float64)+.5)*self.h
        nodes, self.weights, self.phi, self.dphi, self.left, self.right = _operators(
            degree, torch.device('cpu'), torch.float64)
        self.nodes = nodes
        points = np.r_[nodes.numpy(), -1., 1.]
        basis = np.zeros((len(points), degree+1, 4))
        for k in range(degree+1):
            p = np.polynomial.legendre.Legendre.basis(k)
            for j in range(min(k, 3)+1):
                basis[:, k, j] = p.deriv(j)(points)*(2/self.h)**j
        self.jet_basis = torch.from_numpy(basis)
        t, w = np.polynomial.legendre.leggauss(4)
        self.times = torch.from_numpy((t+1)/2)
        self.tw = torch.from_numpy(w/2)
        self.scale = (2*torch.arange(degree+1, dtype=torch.float64)+1)/self.h

    def initial(self):
        x = self.centers[:, None]+.5*self.h*self.nodes[None]
        return (self.h*self.scale/2)*((initial_profile(x)*self.weights)@self.phi)

    def step(self, u, dt, backend='analytic'):
        if (u.shape != (self.cells, self.degree+1) or u.device.type != 'cpu'
                or not math.isfinite(dt) or dt <= 0):
            raise ValueError('invalid modal state or time step')
        jets = time_jet(torch.einsum('cm,qmj->cqj', u, self.jet_basis), backend)
        t = dt*self.times
        powers = torch.stack((torch.ones_like(t), t, t*t/2, t**3/6), -1)
        pred = torch.einsum('cqj,tj->tcq', jets, powers)
        uq = pred[..., :-2]
        left, right = pred[..., -2], pred[..., -1]
        other = right.roll(1, dims=1)
        # flux at the LEFT face of each cell, using the neighbour predictor.
        flux_l = .25*(other.square()+left.square())-.5*torch.maximum(
            other.abs(), left.abs())*(left-other)
        flux_r = flux_l.roll(-1, dims=1)
        volume = torch.einsum('tcq,q,qm->tcm', .5*uq.square(), self.weights, self.dphi)
        rhs = self.scale*(volume-flux_r[..., None]*self.right+flux_l[..., None]*self.left)
        out = u+dt*torch.einsum('t,tcm->cm', self.tw, rhs)
        if not bool(torch.isfinite(out).all()):
            raise FloatingPointError('nonfinite ADER state')
        return out

    def solve(self, final=.05, cfl=.18, backend='analytic'):
        if not 0 < final < 1/(2*math.pi*.8) or not 0 < cfl <= .25:
            raise ValueError('pre-shock horizon and cfl<=.25 required')
        u = self.initial()
        steps = math.ceil(final/(cfl*self.h/(2*self.degree+1)))
        for _ in range(steps):
            u = self.step(u, final/steps, backend)
        return u, steps
