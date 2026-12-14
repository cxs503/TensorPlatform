"""Matched CPU periodic MAC midpoint campaign; JSON retains failed runs."""
import argparse
import json
import math
import platform
import statistics
import time
from pathlib import Path

import numpy as np
import scipy
import torch
from tensorfvm.periodic_mac import PeriodicMACConfig
from tensorfvm.periodic_mac_newton import NewtonMACSolver

MODES = ('fixed', 'analytic', 'fd', 'ad', 'ad-preconditioned')


def setup(n, dt=.05, viscosity=.05, tg=False):
    s = NewtonMACSolver(PeriodicMACConfig(nx=n, ny=n, nz=4 if tg else n,
                                         time_step_s=dt, viscosity_pa_s=viscosity))
    if tg:
        s.velocity = taylor_green(s, 0.)
    else:
        g = torch.Generator().manual_seed(42)
        u = .2*torch.randn(s.velocity.shape, dtype=torch.float64, generator=g)
        s.velocity = s.project(u)[0]+torch.tensor([.15,-.08,.03],dtype=u.dtype)[:,None,None,None]
    return s


def taylor_green(s,t,discrete=False):
    x,y,_ = s.face_coordinates(0)
    X,Y,_ = s.face_coordinates(1)
    nu = s.config.viscosity_pa_s/s.config.density_kg_m3
    lam = 8*math.sin(s.spacing[0]/2)**2/s.spacing[0]**2 if discrete else 2.
    return math.exp(-nu*lam*t)*torch.stack((torch.sin(x)*torch.cos(y),
                                           -torch.cos(X)*torch.sin(Y),torch.zeros_like(x)))


def advance(s,mode):
    if mode == 'fixed':
        return s.step()
    return s.step_newton(backend=mode.removesuffix('-preconditioned'),
                         precondition=mode.endswith('-preconditioned'))


def trajectory(n,mode,dt=.05,viscosity=.05,steps=3,tg=False):
    s = setup(n,dt,viscosity,tg)
    start = time.perf_counter_ns()
    try:
        for _ in range(steps):
            r = advance(s,mode)
            assert r['nonlinear_residual_m_s'] <= s.config.nonlinear_tolerance
            assert r['max_divergence_s_inv'] < 1e-9
            assert abs(r['energy_balance_defect_J']) < 1e-9*max(1.,r['kinetic_before_J'])
            assert abs(r['convective_power_W']) < 1e-9*max(1.,r['kinetic_before_J'])
            assert abs(r['pressure_power_W']) < 1e-9*max(1.,r['kinetic_before_J'])
            assert max(abs(x) for x in r['momentum_change_Ns']) < 1e-9
        elapsed = time.perf_counter_ns()-start
    except (RuntimeError,ValueError,AssertionError) as e:
        diagnostic = s.last_newton if mode!='fixed' else getattr(s,'last_raw',{}).get('record',{})
        # Preserve finite diagnostics and explicit nulls for nonfinite failure values.
        def safe(x):
            if isinstance(x,float) and not math.isfinite(x): return None
            if isinstance(x,list): return [safe(z) for z in x]
            if isinstance(x,dict): return {k:safe(z) for k,z in x.items()}
            return x
        return dict(status='FAIL',reason=str(e),seconds=(time.perf_counter_ns()-start)/1e9,
                    completed=len(s.history),failure=safe(diagnostic)),s
    return dict(status='PASS',seconds=elapsed/1e9,history=s.history,
                iterations=sum(r['nonlinear_iterations'] for r in s.history),
                krylov=sum(r.get('krylov_iterations',0) for r in s.history)),s


def relative(a,b):
    return float((a-b).norm()/b.norm().clamp_min(1e-30))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sizes',type=int,nargs='+',default=[4,8,12])
    p.add_argument('--output',default='c09_evidence.json')
    p.add_argument('--stiff',action='store_true')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--skip-tg',action='store_true')
    p.add_argument('--methods',nargs='+',default=MODES,choices=(*MODES,'analytic-preconditioned','fd-preconditioned'))
    a=p.parse_args()
    torch.set_num_threads(1)
    data=dict(schema='adnum-c09/1',python=platform.python_version(),torch=torch.__version__,
              numpy=np.__version__,scipy=scipy.__version__,dtype='float64',threads=1,
              actions=[],paths=[],tg=[],temporal=[])
    dt,nu,steps=(.3,1.,2) if a.stiff else (.05,.05,3)
    if a.resume:
        data=json.loads(Path(a.output).read_text())
        if any(row["dt"]!=dt or row["viscosity"]!=nu for row in data["paths"]):
            raise ValueError("resume requires same time step and viscosity")
    for n in a.sizes:
        s=setup(n,dt,nu)
        u=s.velocity
        d=torch.randn(u.shape,dtype=u.dtype,generator=torch.Generator().manual_seed(9))
        ref=s.residual_action(u,u,d)
        for mode in ('analytic','fd','ad'):
            if any(row['n']==n and row['backend']==mode for row in data['actions']):
                continue
            s.residual_action(u,u,d,backend=mode)
            ns=[]
            for _ in range(7):
                t=time.perf_counter_ns()
                out=s.residual_action(u,u,d,backend=mode)
                ns.append(time.perf_counter_ns()-t)
            err=relative(out,ref)
            assert err<1e-7
            data['actions'].append(dict(n=n,backend=mode,ns=ns,error=err))
        refrow,truth=trajectory(n,'analytic',dt,nu,steps)
        assert refrow['status']=='PASS',refrow
        for mode in a.methods:
            if any(row["n"]==n and row["mode"]==mode for row in data["paths"]):
                continue
            trajectory(n,mode,dt,nu,steps)
            rows=[]
            for _ in range(5):
                r,op=trajectory(n,mode,dt,nu,steps)
                if r['status']=='PASS':
                    r['velocity_difference']=relative(op.velocity,truth.velocity)
                    r['pressure_difference']=relative(op.pressure,truth.pressure)
                    assert r['velocity_difference']<1e-9 and r['pressure_difference']<1e-8
                rows.append(r)
            data['paths'].append(dict(n=n,mode=mode,dt=dt,viscosity=nu,samples=rows))
            print(n,mode,[r['status'] for r in rows],round(1e3*statistics.median(r['seconds'] for r in rows),3),rows[-1].get('iterations'),rows[-1].get('krylov'),flush=True)
            Path(a.output).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    if not a.stiff and not a.skip_tg:
        data["tg"],data["temporal"]=[],[]
        for n in (8,16,32):
            r,s=trajectory(n,'analytic',dt=.025,viscosity=.1,steps=20,tg=True)
            assert r['status']=='PASS'
            data['tg'].append(dict(n=n,time=s.time,error=relative(s.velocity,taylor_green(s,s.time)),
                                   discrete_error=relative(s.velocity,taylor_green(s,s.time,True))))
        for steps in (4,8,16):
            r,s=trajectory(8,'analytic',dt=.4/steps,viscosity=.1,steps=steps,tg=True)
            assert r['status']=='PASS'
            data['temporal'].append(dict(steps=steps,error=relative(s.velocity,taylor_green(s,s.time,True))))
    Path(a.output).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    main()
