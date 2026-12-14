"""Measured CK jets, local characteristic order, and complete one-step DG paths."""
import json
import math
import platform
import time
from pathlib import Path
import torch
from tensordg.ader_burgers import AderBurgers, time_jet
from tensordg.burgers_1d import burgers_error


def local_exact(z,t):
    u,a,b,c=z.unbind(-1)
    y=u.clone()
    for _ in range(30):
        x=-t*y
        y-=(y-(u+a*x+b*x*x/2+c*x**3/6))/(1+t*(a+b*x+c*x*x/2))
    return y


def main():
    torch.set_num_threads(1)
    out=dict(schema='adnum-c11/1',python=platform.python_version(),torch=torch.__version__,
             cpu=platform.machine(),dtype='float64',threads=1,jets=[],paths=[],local_order=[])
    for n in (32,256,4096):
        z=torch.randn(n,4,dtype=torch.float64,generator=torch.Generator().manual_seed(42))
        ref=time_jet(z)
        for mode in ('analytic','ad'):
            time_jet(z,mode)
            samples=[]
            for _ in range(7):
                start=time.perf_counter_ns()
                val=time_jet(z,mode)
                samples.append(time.perf_counter_ns()-start)
            errs=[float((val[:,k]-ref[:,k]).norm()/ref[:,k].norm()) for k in (1,2,3)]
            assert max(errs)<1e-12
            out['jets'].append(dict(points=n,backend=mode,ns=samples,errors=errs))
    z=torch.tensor([[.8,.7,-.5,.4],[.5,-.2,.6,.8]],dtype=torch.float64)
    for t in (.08,.04,.02,.01):
        jet=time_jet(z,'ad')
        pred=jet@torch.tensor([1.,t,t*t/2,t**3/6],dtype=z.dtype)
        err=float((pred-local_exact(z,t)).norm())
        out['local_order'].append(dict(dt=t,error=err))
    for p in (2,3):
        for n in (12,24,48):
            op=AderBurgers(n,p)
            ref,_=op.solve()
            mass=float(op.initial()[:,0].mean())
            for mode in ('analytic','ad'):
                op.solve(backend=mode)
                rows=[]
                for _ in range(5):
                    start=time.perf_counter_ns()
                    u,steps=op.solve(backend=mode)
                    ns=time.perf_counter_ns()-start
                    err=burgers_error(op.centers,u,.05)['relative_l2']
                    diff=float((u-ref).norm()/ref.norm())
                    drift=abs(float(u[:,0].mean())-mass)
                    assert diff<1e-11 and drift<1e-12 and err<.01
                    rows.append(dict(ns=ns,error=err,relative_state_difference=diff,mass_drift=drift,steps=steps))
                out['paths'].append(dict(degree=p,cells=n,backend=mode,samples=rows))
                print(p,n,mode,rows[-1],flush=True)
                Path('c11_evidence.json').write_text(json.dumps(out,indent=2)+'\n')
    for p in (2,3):
        e=[r['samples'][0]['error'] for r in out['paths'] if r['degree']==p and r['backend']=='analytic']
        assert min(math.log2(a/b) for a,b in zip(e,e[1:]))>p+.7


if __name__=='__main__':
    main()
