"""Supplement: robust direction-normalized FD-Jv and step-size sensitivity."""
import json, math, time
from pathlib import Path
import numpy as np
import torch
from scipy.sparse.linalg import splu, LinearOperator, gmres
from benchmark import problem

def solve(n,a,h):
    R,J,_,_,truth=problem(n,a,'diffusion');u=torch.zeros(n);hist=[];kt=0;t0=time.perf_counter()
    for it in range(151):
        r=R(u);rn=float(torch.linalg.vector_norm(r)/math.sqrt(n));hist.append(rn)
        if rn<1e-8 or it==150:break
        pre=splu(J(u,True))
        def mv(v):
            vv=torch.tensor(v); scale=float(vv.abs().max())
            if scale==0:return np.zeros_like(v)
            eps=h*(1+float(u.abs().max()))/scale
            return ((R(u+eps*vv)-R(u-eps*vv))/(2*eps)).numpy()
        def cb(_):
            nonlocal kt
            kt+=1
        step,info=gmres(LinearOperator((n,n),matvec=mv,dtype=float),-r.numpy(),M=LinearOperator((n,n),matvec=pre.solve,dtype=float),rtol=1e-7,atol=1e-10,restart=30,maxiter=10,callback=cb,callback_type='pr_norm')
        if info:break
        du=torch.tensor(step)
        for ls in range(25):
            cand=u+2.**(-ls)*du;trial=float(torch.linalg.vector_norm(R(cand))/math.sqrt(n))
            if trial<rn*(1-1e-4*2.**(-ls)):
                u=cand;break
        else:break
    return dict(converged=hist[-1]<1e-8,iterations=len(hist)-1,krylov=kt,residual=hist[-1],relative_l2=float(torch.linalg.vector_norm(u-truth)/torch.linalg.vector_norm(truth)),seconds=time.perf_counter()-t0,history=hist)
if __name__=='__main__':
    rows=[]
    for a in (1.,10.):
        for n in (31,63,127):
            for h in (1e-3,1e-4,1e-5,1e-6):
                solve(n,a,h);s=[solve(n,a,h) for _ in range(5)];rows.append(dict(n=n,alpha=a,h=h,samples=s));print(n,a,h,sum(x['converged'] for x in s),round(1000*np.median([x['seconds'] for x in s]),3),flush=True)
    Path('fd_sensitivity.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
