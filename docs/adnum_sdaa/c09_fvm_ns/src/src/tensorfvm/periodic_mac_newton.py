"""Matrix-free Newton for the existing periodic MAC midpoint residual.

CPU FP64, single rank. Pressure is eliminated by the original discrete FFT
projection. The velocity unknowns and physical residual are unchanged. Optional
constant-coefficient Helmholtz preconditioning does not modify the residual.
"""
from __future__ import annotations

import math
import torch
from torch.func import jvp

from .periodic_mac import PeriodicMACSolver


class NewtonMACSolver(PeriodicMACSolver):
    """Opt-in extension; the existing fixed-point step remains available."""

    def _check(self, u):
        if (u.shape != self.velocity.shape or u.dtype != torch.float64
                or u.device.type != 'cpu' or self.device.type != 'cpu'
                or not bool(torch.isfinite(u).all())):
            raise ValueError('finite CPU FP64 face velocity required')

    def acceleration(self, u):
        return (-self.convective_divergence(self.convective_fluxes(u))
                + self.stress_divergence(self.full_stress(u)))/self.config.density_kg_m3

    def projection_action(self, u):
        # The original project() includes Python scalar diagnostics. This is
        # its linear velocity map without those diagnostics, including gauge.
        rhs = -self.divergence(u)
        rhs = rhs-rhs.mean()
        divisor = self.symbol.clone()
        divisor[0, 0, 0] = 1.
        phat = torch.fft.fftn(rhs)/divisor
        phat[0, 0, 0] = 0.
        return u-self.gradient(torch.fft.ifftn(phat).real)

    def residual(self, new, old):
        dt = self.config.time_step_s
        return new-self.projection_action(old+dt*self.acceleration(.5*(old+new)))

    def acceleration_action(self, u, v, backend='analytic', fd_step=1e-5):
        """Differentiate velocity only; viscosity is prescribed, not a closure."""
        if backend == 'ad':
            return jvp(self.acceleration, (u,), (v,))[1]
        if backend == 'fd':
            if not math.isfinite(fd_step) or fd_step <= 0:
                raise ValueError('positive finite FD step required')
            scale = float(v.abs().max())
            if scale == 0:
                return torch.zeros_like(v)
            h = fd_step*max(1., float(u.abs().max()))/scale
            return (self.acceleration(u+h*v)-self.acceleration(u-h*v))/(2*h)
        if backend != 'analytic':
            raise ValueError('unknown derivative backend')
        rows = []
        for a in range(3):
            flux = []
            for b in range(3):
                n = .5*(u[b]+self.next(u[b], a))
                w = .5*(u[a]+self.next(u[a], b))
                dn = .5*(v[b]+self.next(v[b], a))
                dw = .5*(v[a]+self.next(v[a], b))
                flux.append(self.config.density_kg_m3*(dn*w+n*dw))
            rows.append(torch.stack(flux))
        dc = self.convective_divergence(torch.stack(rows))
        ds = self.stress_divergence(self.full_stress(v))
        return (-dc+ds)/self.config.density_kg_m3

    def residual_action(self, new, old, direction, *, backend='analytic'):
        """JVP of the pressure-eliminated residual, including projection."""
        self._check(new)
        self._check(old)
        self._check(direction)
        return self._action(.5*(new+old), direction, backend)

    def _action(self, mid, direction, backend):
        return direction-.5*self.config.time_step_s*self.projection_action(
            self.acceleration_action(mid, direction, backend))

    def step_newton(self, *, backend='analytic', precondition=True):
        """Fail without committing velocity, pressure, clock or history.

        GMRES is audited against its supplied action. A separate final residual
        uses the original project() and pressure diagnostics, not that action.
        """
        import numpy as np
        from scipy.sparse.linalg import LinearOperator, gmres

        if backend not in ('analytic', 'fd', 'ad'):
            raise ValueError('unknown derivative backend')
        c = self.config
        old = self.velocity.detach().clone()
        self._check(old)
        if float(self.divergence(old).abs().max()) > 1e-9:
            raise ValueError('initial face velocity must be divergence-free')
        y = old.clone()
        history = []
        krylov = 0
        actions = 0
        divisor = 1+.5*c.time_step_s*float(self.dynamic_viscosity.mean())/c.density_kg_m3*self.symbol
        shape = old.shape
        size = old.numel()
        def helmholtz(z):
            v = torch.from_numpy(np.asarray(z)).reshape(shape)
            return torch.fft.ifftn(torch.fft.fftn(v, dim=(-3,-2,-1))/divisor,
                                   dim=(-3,-2,-1)).real.numpy().ravel()
        P = LinearOperator((size,size), matvec=helmholtz, dtype=np.float64) if precondition else None
        self.last_newton = dict(accepted=False, backend=backend, precondition=precondition,
                                residual_history=history, krylov_iterations=0, action_calls=0)
        for it in range(c.nonlinear_iterations+1):
            r = self.residual(y,old)
            rn = float(r.abs().max())
            history.append(rn)
            if rn <= c.nonlinear_tolerance:
                break
            if not math.isfinite(rn) or it == c.nonlinear_iterations:
                raise RuntimeError('MAC Newton residual gate failed')
            mid = .5*(old+y)
            def action(z):
                nonlocal actions
                actions += 1
                self.last_newton['action_calls'] = actions
                v = torch.from_numpy(np.asarray(z)).reshape(shape)
                return self._action(mid,v,backend).detach().numpy().ravel()
            def count(_):
                nonlocal krylov
                krylov += 1
                self.last_newton['krylov_iterations'] = krylov
            A = LinearOperator((size,size),matvec=action,dtype=np.float64)
            b = -r.numpy().ravel()
            dx, info = gmres(A,b,M=P,rtol=1e-9,atol=1e-14,restart=30,
                             maxiter=10,callback=count,callback_type='pr_norm')
            err = np.linalg.norm(action(dx)-b)
            if info or not np.isfinite(err) or err > max(1e-9*np.linalg.norm(b),1e-14):
                raise RuntimeError(f'MAC GMRES failed: info={info}, residual={err}')
            d = torch.from_numpy(dx).reshape(shape)
            for ls in range(12):
                trial = y+.5**ls*d
                if float(self.residual(trial,old).abs().max()) < rn:
                    y = trial
                    break
            else:
                raise RuntimeError('MAC Newton line search failed')
        mid = .5*(old+y)
        conv = self.convective_fluxes(mid)
        stress = self.full_stress(mid)
        tentative = old+c.time_step_s*self.acceleration(mid)
        check,p,projection = self.project(tentative)
        rn = float((check-y).abs().max())
        div = float(self.divergence(y).abs().max())
        mom = (self.momentum(y)-self.momentum(old)).tolist()
        k0,k1 = float(self.kinetic_energy(old)),float(self.kinetic_energy(y))
        cp = float(-self.volume*(mid*self.convective_divergence(conv)).sum())
        vp = float(self.volume*(mid*self.stress_divergence(stress)).sum())
        pp = float(-self.volume*(mid*self.gradient(p)).sum())
        defect = k1-k0-c.time_step_s*(cp+vp+pp)
        self.last_newton.update(physical_residual=rn, max_divergence=div)
        if (not math.isfinite(rn) or rn > c.nonlinear_tolerance
                or not projection['pressure_converged'] or div > 1e-9):
            raise RuntimeError('MAC final original residual/pressure/divergence gate failed')
        record = dict(step=len(self.history)+1,time_s=self.time+c.time_step_s,
                      nonlinear_converged=True,nonlinear_iterations=it,nonlinear_residual_m_s=rn,
                      kinetic_before_J=k0,kinetic_after_J=k1,convective_power_W=cp,
                      viscous_power_W=vp,pressure_power_W=pp,energy_balance_defect_J=defect,
                      max_divergence_s_inv=div,momentum_change_Ns=mom,projection=projection,
                      backend=backend,precondition=precondition,krylov_iterations=krylov,
                      action_calls=actions,residual_history=history)
        self.last_raw = dict(accepted=True,old_velocity=old,candidate_velocity=y,
                             midpoint_velocity=mid,tentative_velocity=tentative,
                             check_velocity=check,pressure=p,record=record)
        self.last_newton['accepted'] = True
        self.velocity,self.pressure = y,p
        self.time += c.time_step_s
        self.history.append(record)
        return record
