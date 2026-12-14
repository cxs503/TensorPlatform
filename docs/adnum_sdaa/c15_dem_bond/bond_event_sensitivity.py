"""Tensile bond-pair hybrid reference with event-aware derivatives.

Same linear tensile spring and irreversible threshold concept as IceDEM,
but exact piecewise time flow, not its sampled semi-implicit integrator.
No shear, compression/contact, damping, tool, or interacting bond network.
CPU FP64, independent pairs with zero initial extension and positive speed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import torch
from torch.func import jacrev, vmap


@dataclass(frozen=True)
class BondEventModel:
    reduced_mass: float = .5
    rest_length: float = 1.
    final_time: float = .45
    branch_margin: float = 1e-10

    def __post_init__(self):
        if not all(math.isfinite(x) and x > 0 for x in (
                self.reduced_mass, self.rest_length, self.final_time, self.branch_margin)):
            raise ValueError('positive finite model constants required')

    def _check(self, p):
        if (p.ndim != 2 or p.shape[1] != 3 or len(p) == 0
                or p.dtype != torch.float64 or p.device.type != 'cpu'
                or not bool(torch.isfinite(p).all() and (p > 0).all())):
            raise ValueError('positive CPU FP64 batch [stiffness, failure strain, speed] required')
        if bool((torch.sqrt(p[:, 0]/self.reduced_mass)*self.final_time >= math.pi).any()):
            raise ValueError('horizon must precede first unbroken return to zero extension')

    def _geometry(self, p):
        k, eps, v = p.unbind(-1)
        w = torch.sqrt(k/self.reduced_mass)
        s = self.rest_length*eps
        peak = v/w*torch.sin(torch.minimum(w*self.final_time, w.new_tensor(math.pi/2)))
        active = s < peak
        # Safe placeholder in inactive branches: never differentiate asin at a clipped endpoint.
        ratio = torch.where(active, w*s/v, .5)
        tau = torch.where(active, torch.asin(ratio)/w, self.final_time)
        return k, v, w, s, peak, active, tau

    def _value(self, p, frozen_time=None):
        k, v, w, s, peak, active, tau = self._geometry(p)
        if frozen_time is not None:
            tau = frozen_time
        xb = v/w*torch.sin(w*tau)
        vb = v*torch.cos(w*tau)
        x = xb+vb*(self.final_time-tau)
        release = torch.where(active, .5*k*xb.square(), 0.)
        return torch.stack((x, vb, release, tau), -1)

    def response(self, p):
        """Values [extension, relative velocity, fracture release, event time].

        No-event time is encoded as final_time; the separate mask is mandatory.
        Strict threshold crossing; equality at peak/horizon is not a break.
        """
        self._check(p)
        return self._value(p), self._geometry(p)[5]

    def jacobian(self, p, *, backend='analytic', fd_step=1e-5):
        """Full per-pair 4x3 Jacobian, valid on a fixed transversal branch.

        'frozen' is a deliberate negative control, with exact event time held
        constant in AD. 'fd' refuses perturbed samples changing event branch.
        """
        self._check(p)
        k, v, w, s, peak, active, tau = self._geometry(p)
        if bool(((s-peak).abs() <= self.branch_margin*peak).any()):
            raise ValueError('event onset/grazing: derivative not qualified')
        if backend == 'ad':
            out = vmap(jacrev(self._value))(p)
        elif backend == 'frozen':
            out = vmap(jacrev(lambda z, t: self._value(z, t), argnums=0))(p, tau)
        elif backend == 'fd':
            if not math.isfinite(fd_step) or fd_step <= 0:
                raise ValueError('positive finite FD step required')
            delta = torch.diag_embed(fd_step*p)
            plus, minus = p[:, None]+delta, p[:, None]-delta
            for q in (plus, minus):
                self._check(q.reshape(-1, 3))
                if not bool((self._geometry(q)[5] == active[:, None]).all()):
                    raise ValueError('FD crosses event branch; no classical comparison')
            out = ((self._value(plus)-self._value(minus))/(2*fd_step*p[..., None])).transpose(-1, -2)
        elif backend == 'analytic':
            t = self.final_time
            z = torch.zeros_like(k)
            # Unbroken harmonic evolution derivatives.
            sine, cosine = torch.sin(w*t), torch.cos(w*t)
            dx = torch.stack((v/(2*k)*(t*cosine-sine/w), z, sine/w), -1)
            dv = torch.stack((-v*sine*w*t/(2*k), z, cosine), -1)
            zero = torch.zeros_like(dx)
            intact = torch.stack((dx, dv, zero, zero), -2)
            # Transversal break: differentiate the event equation x(t_b)=s.
            ratio = torch.where(active, w*s/v, .5)
            speed = v*torch.sqrt(1-ratio.square())
            ds = torch.stack((z, z+self.rest_length, z), -1)
            dtau = torch.stack((s/(2*k*speed)-tau/(2*k),
                                self.rest_length/speed, -s/(v*speed)), -1)
            dvb = torch.stack((-s.square()/(2*self.reduced_mass*speed),
                               -w.square()*s*self.rest_length/speed, v/speed), -1)
            dxb = ds+(t-tau)[:, None]*dvb-speed[:, None]*dtau
            de = torch.stack((.5*s.square(), k*s*self.rest_length, z), -1)
            broken = torch.stack((dxb, dvb, de, dtau), -2)
            out = torch.where(active[:, None, None], broken, intact)
        else:
            raise ValueError('unknown derivative backend')
        if not bool(torch.isfinite(out).all()):
            raise FloatingPointError('nonfinite event sensitivity')
        return out

    def sampled(self, p, steps):
        """Separate sampled semi-implicit Euler negative control; no AD claim.

        Failure is evaluated at the start of each step using strict >, matching
        the timing convention of IceDEM. No contact after tensile separation.
        """
        self._check(p)
        if type(steps) is not int or steps < 1:
            raise ValueError('positive integer steps required')
        k, eps, v = p.unbind(-1)
        dt = self.final_time/steps
        x = torch.zeros_like(v)
        alive = torch.ones_like(v, dtype=torch.bool)
        release = torch.zeros_like(v)
        tau = torch.full_like(v, self.final_time)
        for i in range(steps):
            broken = alive & (x > self.rest_length*eps)
            release = torch.where(broken, .5*k*x.square(), release)
            tau = torch.where(broken, i*dt, tau)
            alive = alive & ~broken
            v = v-dt*k/self.reduced_mass*x*alive
            x = x+dt*v
        return torch.stack((x, v, release, tau), -1), ~alive
