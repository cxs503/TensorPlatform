"""Matched Euler flux Jacobians and DG residual actions; CPU FP64 first."""
import argparse
import hashlib
import json
import math
import platform
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path
import numpy as np
import torch
from tensordg.euler_1d import GAMMA, primitive_to_conservative, hllc_flux
from tensordg.euler_linearization import physical_flux_jacobian, hllc_flux_jacobian, dg_rhs_jvp

D = torch.float64
MODES = ('analytic', 'fd', 'ad')


def states(n):
    g = torch.Generator().manual_seed(42)
    def rand(): return torch.rand(n, dtype=D, generator=g)
    return primitive_to_conservative(.5+rand(), 5*rand()-2.5, .5+rand())


def relative(a,b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))


def case(n,kind,mode):
    u = states(n)
    if kind == 'physical': return lambda: physical_flux_jacobian(u, backend=mode)
    if kind == 'hllc': return lambda: hllc_flux_jacobian(u, u.roll(1,0), backend=mode)
    q = u[:,None,:].repeat(1,3,1); q[:,1:] *= .001
    v = torch.randn(q.shape, dtype=D, generator=torch.Generator().manual_seed(13))
    return lambda: dg_rhs_jvp(q,v,1/n,periodic=True,backend=mode)


def timed(fn):
    for _ in range(3): fn()
    samples = []
    for _ in range(7):
        t = time.perf_counter(); out = fn(); samples.append(time.perf_counter()-t)
    return out,samples


def acoustic(n,mode):
    x = (torch.arange(n,dtype=D)+.5)/n
    vel = .3; c = math.sqrt(GAMMA); H = GAMMA/(GAMMA-1)+.5*vel**2
    base = torch.tensor([1.,vel,1/(GAMMA-1)+.5*vel**2],dtype=D)
    eig = torch.tensor([1.,vel+c,H+vel*c],dtype=D)
    amp = math.sin(math.pi/n)/(math.pi/n)
    q = base.expand(n,1,3).clone()
    direction = (amp*torch.sin(2*math.pi*x))[:,None,None]*eig
    exact = (-(vel+c)*2*math.pi*amp*torch.cos(2*math.pi*x))[:,None,None]*eig
    out = dg_rhs_jvp(q,direction,1/n,periodic=True,backend=mode)
    return dict(n=n,mode=mode,error=relative(out,exact),mass_action=float(out[:,0].sum(0).abs().max()/n))


def kink():
    l = torch.tensor([1.,0.,2.5],dtype=D); r = torch.tensor([.5,0.,2.5],dtype=D)
    direction = torch.tensor([0.,1.,0.,0.,.5,0.],dtype=D); q = torch.cat((l,r)); result = {}
    for mode in MODES: result[mode]=(hllc_flux_jacobian(l,r,backend=mode)@direction).tolist()
    result['steps'] = []
    def flux(x): return hllc_flux(x[:3][None],x[3:][None])[0]
    for h in (1e-3,1e-4,1e-5,1e-6,1e-7,1e-8):
        plus=(flux(q+h*direction)-flux(q))/h; minus=(flux(q)-flux(q-h*direction))/h
        result['steps'].append(dict(h=h,plus=plus.tolist(),minus=minus.tolist(),central=((plus+minus)/2).tolist()))
    return result


def memory(n,kind,mode):
    warm=case(32,kind,mode)
    for _ in range(3): warm()
    fn=case(n,kind,mode)
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    out=fn()
    after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(n=n,kind=kind,mode=mode,baseline_kib=before,peak_kib=after,delta_kib=after-before,output_bytes=out.numel()*out.element_size())


def main():
    p=argparse.ArgumentParser(); p.add_argument('--output',default='c10_evidence.json'); p.add_argument('--memory',action='store_true'); p.add_argument('--probe',nargs=3); a=p.parse_args()
    torch.set_num_threads(1)
    if a.probe:
        print(json.dumps(memory(int(a.probe[0]),a.probe[1],a.probe[2]))); return
    if a.memory:
        rows=[]
        for n in (4096,32768):
            for mode in MODES:
                r=json.loads(subprocess.check_output([sys.executable,__file__,'--probe',str(n),'hllc',mode],text=True))
                rows.append(r); print(r,flush=True)
        Path(a.output).write_text(json.dumps(rows,indent=2)+'\n'); return
    data=dict(schema='adnum-c10/1',scope='isolated CPU source replay, not full repository CI',python=platform.python_version(),torch=torch.__version__,numpy=np.__version__,machine=platform.machine(),dtype='float64',threads=1,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),timings=[],acoustic=[],kink=kink())
    for kind in ('physical','hllc','dg'):
        for n in ((32,256,4096) if kind!='dg' else (24,192,1536)):
            ref=case(n,kind,'analytic')()
            for mode in MODES:
                out,samples=timed(case(n,kind,mode)); err=relative(out,ref)
                assert err<(1e-7 if mode=='fd' else 1e-12)
                row=dict(kind=kind,n=n,mode=mode,seconds=samples,relative_difference=err,output_bytes=out.numel()*out.element_size())
                data['timings'].append(row); print(kind,n,mode,round(1e3*statistics.median(samples),4),err,flush=True)
    for n in (32,64,128):
        for mode in MODES: data['acoustic'].append(acoustic(n,mode))
    for mode in MODES:
        errors=[r['error'] for r in data['acoustic'] if r['mode']==mode]
        assert min(math.log2(a/b) for a,b in zip(errors,errors[1:]))>.98
    Path(a.output).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=='__main__': main()
