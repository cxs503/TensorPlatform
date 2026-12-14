"""ADNUM 01–03 reference benchmark; no neural networks or production imports."""
import json, math, platform, time, sys, hashlib
from pathlib import Path
import numpy as np
import scipy, scipy.sparse as sp
from scipy.sparse.linalg import spsolve, splu, LinearOperator, gmres
import torch
from torch.func import grad, vmap, jvp, vjp

torch.set_default_dtype(torch.float64)
torch.set_num_threads(1)

def energy(s, a): return s*s/2+a*s**4/4
stress = grad(energy, argnums=0)
tangent = grad(stress, argnums=0)

def problem(n, a, kind):
    h=1/(n+1); x=np.linspace(0,1,n+2); ustar=np.sin(np.pi*x)
    if kind=='fem':
        # P1 bar: integral of (strain^2/2 + a strain^4/4) - load*u.
        # Exact continuous source integrated against hats by 5-point Gauss.
        z,w=np.polynomial.legendre.leggauss(5); q=x[:-1,None]+h*(z+1)/2
        f=np.pi**2*np.sin(np.pi*q)*(1+3*a*np.pi**2*np.cos(np.pi*q)**2)
        left=(f*w*(1-z)/2).sum(1)*h/2; right=(f*w*(1+z)/2).sum(1)*h/2
        b=(right[:-1]+left[1:])/h
    else:
        # Conservative centered face flux k(mean(u))*du/dx, k=1+a*u^2.
        t=x[1:-1]; s=np.sin(np.pi*t); c=np.cos(np.pi*t)
        b=np.pi**2*s*(1+a*s*s)-2*a*np.pi**2*s*c*c
    b=torch.tensor(b); cols=np.arange(n); rows=cols.copy(); mask=cols%3
    seeds=[torch.tensor((mask==i).astype(float)) for i in range(3)]
    def fields(u):
        v=torch.cat((u.new_zeros(1),u,u.new_zeros(1)))
        return v[1:]-v[:-1], (v[1:]+v[:-1])/2
    def residual(u):
        d,m=fields(u)
        flux=d*(1+a*(d/h)**2) if kind=='fem' else d*(1+a*m*m)
        return (flux[:-1]-flux[1:])/h**2-b
    def sparse(l,c,r): return sp.diags([l,c,r],[-1,0,1],format='csc')
    def analytic(u, frozen=False):
        d,m=fields(u)
        if kind=='fem': k=1+(1 if frozen else 3)*a*(d/h)**2; L=-k; R=k
        else:
            k=1+a*m*m; z=0 if frozen else a*m*d; L=-k+z; R=k+z
        L,R=L.numpy()/h**2,R.numpy()/h**2
        return sparse(L[1:-1],R[:-1]-L[1:],-R[1:-1])
    def colored(u, mode):
        if mode=='fd': vals=[((residual(u+1e-5*s)-residual(u-1e-5*s))/2e-5).numpy() for s in seeds]
        else: vals=[jvp(residual,(u,),(s,))[1].numpy() for s in seeds]
        v=np.stack(vals)
        return sparse(v[mask[:-1],rows[1:]],v[mask,rows],v[mask[1:],rows[:-1]])
    def energy_ad(u):
        d,_=fields(u); s=d/h; aa=torch.full_like(s,a)
        sig=vmap(stress)(s,aa); k=vmap(tangent)(s,aa).numpy()/h**2
        return (sig[:-1]-sig[1:])/h-b,sparse(-k[1:-1],k[:-1]+k[1:],-k[1:-1])
    return residual,analytic,colored,energy_ad,torch.tensor(ustar[1:-1])

def solve(n,a,kind,mode):
    R,J,C,E,truth=problem(n,a,kind); u=torch.zeros(n); hist=[]; kt=0; deriv=0.; linear=0.; backtracks=0; calls=0; t0=time.perf_counter()
    for it in range(151):
        r=R(u); calls+=1; rn=float(torch.linalg.vector_norm(r)/math.sqrt(n)); hist.append(rn)
        if rn<1e-8 or it==150: break
        t=time.perf_counter()
        if mode=='energy_ad': r,A=E(u)
        elif mode in ('analytic','frozen'): A=J(u,mode=='frozen')
        elif mode in ('fd_color','ad_color'): A=C(u,mode.split('_')[0])
        else:
            # Same frozen-coefficient preconditioner for matrix-free modes.
            pre=splu(J(u,True)); A=J(u) if mode=='analytic_jvp' else None
        deriv+=time.perf_counter()-t; t=time.perf_counter()
        if mode.endswith('_jvp'):
            def mv(v):
                vv=torch.tensor(v)
                if mode=='analytic_jvp': return A@v
                if mode=='ad_jvp': return jvp(R,(u,),(vv,))[1].numpy()
                eps=1e-4/max(1.,float(vv.abs().max())); return ((R(u+eps*vv)-R(u-eps*vv))/(2*eps)).numpy()
            def cb(_):
                nonlocal kt
                kt+=1
            step,info=gmres(LinearOperator((n,n),matvec=mv,dtype=float),-r.numpy(),M=LinearOperator((n,n),matvec=pre.solve,dtype=float),rtol=1e-7,atol=1e-10,restart=30,maxiter=10,callback=cb,callback_type='pr_norm')
            if info: return dict(converged=False,reason=f'gmres {info}',residual=rn,history=hist,seconds=time.perf_counter()-t0,iterations=it,krylov=kt)
        else: step=spsolve(A,-r.numpy())
        linear+=time.perf_counter()-t; du=torch.tensor(step); accepted=False
        for ls in range(25):
            cand=u+2.**(-ls)*du; trial=float(torch.linalg.vector_norm(R(cand))/math.sqrt(n));calls+=1
            if trial<rn*(1-1e-4*2.**(-ls)):
                u=cand; backtracks+=ls; accepted=True;break
        if not accepted: break
    return dict(converged=hist[-1]<1e-8,residual=hist[-1],relative_l2=float(torch.linalg.vector_norm(u-truth)/torch.linalg.vector_norm(truth)),history=hist,seconds=time.perf_counter()-t0,iterations=len(hist)-1,krylov=kt,backtracks=backtracks,derivative_seconds=deriv,linear_seconds=linear,outer_residual_calls=calls)

def checks(n,a,kind):
    R,J,C,E,u=problem(n,a,kind); A=J(u); norm=lambda m: np.linalg.norm(m.toarray()); out={m:float(norm(C(u,m)-A)/norm(A)) for m in ('ad','fd')}; v=torch.linspace(-1,1,n); w=torch.cos(torch.arange(n,dtype=torch.float64)); jv=jvp(R,(u,),(v,))[1]; jt=vjp(R,u)[1](w)[0]; out['jvp']=float(np.linalg.norm(jv.numpy()-A@v.numpy())/np.linalg.norm(A@v.numpy()));out['transpose']=float(abs(w@jv-v@jt)/max(1.,abs(w@jv),abs(v@jt)))
    if kind=='fem':
        rr,K=E(u);out['energy_residual_scaled']=float(torch.linalg.vector_norm(rr-R(u))/max(1.,torch.linalg.vector_norm(R(u))));out['energy_tangent']=float(norm(K-A)/norm(A))
    return out

def main():
    result=dict(schema='adnum-reference/1',scope='independent 1D reference; not production solver',environment=dict(python=platform.python_version(),torch=torch.__version__,scipy=scipy.__version__,numpy=np.__version__,cpu=platform.machine(),threads=torch.get_num_threads(),cuda=torch.cuda.is_available(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),rows=[])
    for kind in ('fem','diffusion'):
        modes=['analytic','frozen','fd_color','ad_color']+(['energy_ad'] if kind=='fem' else ['analytic_jvp','fd_jvp','ad_jvp'])
        for a in ([0.1,1.] if kind=='fem' else [1.,10.]):
            for n in (31,63,127):
                check=checks(n,a,kind)
                for mode in modes:
                    solve(n,a,kind,mode) # warmup
                    samples=[solve(n,a,kind,mode) for _ in range(5)]
                    result['rows'].append(dict(kind=kind,n=n,alpha=a,mode=mode,check=check,samples=samples))
                    print(kind,n,a,mode,samples[0]['iterations'],samples[0]['converged'],round(1000*np.median([s['seconds'] for s in samples]),3),flush=True)
    Path(sys.argv[1] if len(sys.argv)>1 else 'evidence.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__': main()
