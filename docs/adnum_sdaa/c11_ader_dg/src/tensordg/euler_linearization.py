"""Local Euler/HLLC-Davis derivatives and DG residual actions (no training).

Only admissible states above the production density/pressure clamps. Analytic
uses explicit chain-rule formulas; AD differentiates the existing flux/RHS.
At wave-speed switches the chosen branch derivative is not a classical Jacobian.
"""
from __future__ import annotations

import math
import torch
from torch.func import jacrev, jvp, vmap
from .euler_1d import GAMMA, physical_flux, hllc_flux, sound_speed


def _check(u):
    if u.ndim < 1 or u.shape[-1] != 3 or not u.numel() or u.dtype != torch.float64:
        raise ValueError("nonempty FP64 conservative states required")
    rho = u[..., 0]
    p = (GAMMA-1)*(u[..., 2]-.5*u[..., 1].square()/rho)
    if not bool((torch.isfinite(u).all() & (rho>1e-12).all() & (p>1e-12).all())):
        raise ValueError("Euler linearization requires admissible unclamped states")


def _primitive(u, basis):
    rho, m, e = u.unbind(-1)
    v = m/rho
    p = (GAMMA-1)*(e-.5*m*v)
    dr, dm, de = basis.unbind(0)
    dv = (dm-v[..., None]*dr)/rho[..., None]
    dp = (GAMMA-1)*(de-v[..., None]*dm+.5*v.square()[..., None]*dr)
    return rho, v, p, dr, dv, dp


def _physical(u, basis):
    rho, v, p, _, dv, dp = _primitive(u, basis)
    dm, de = basis[1], basis[2]
    f1 = dm.expand_as(dv)
    f2 = v[..., None]*dm+u[..., 1,None]*dv+dp
    f3 = (u[..., 2]+p)[..., None]*dv+v[..., None]*(de+dp)
    return torch.stack((f1, f2, f3), -2)


def _fd(fn, q, h):
    if not math.isfinite(h) or h<=0:
        raise ValueError("positive finite FD step required")
    eps = h*q.abs().amax(-1).clamp_min(1.)
    d = eps[:, None, None]*torch.eye(q.shape[-1], dtype=q.dtype, device=q.device)
    plus, minus = q[:, None]+d, q[:, None]-d
    for z in (plus, minus):
        _check(z[..., :3])
        if q.shape[-1]==6:
            _check(z[..., 3:])
    p = fn(plus.reshape(-1,q.shape[-1])).reshape(q.shape[0],q.shape[-1],3)
    m = fn(minus.reshape(-1,q.shape[-1])).reshape_as(p)
    return ((p-m)/(2*eps[:, None, None])).transpose(-1,-2)


def physical_flux_jacobian(u, *, backend="analytic", fd_step=1e-6):
    """Return dF/dU (...,3,3) for the existing physical Euler flux."""
    _check(u)
    flat = u.reshape(-1,3)
    if backend=="analytic":
        result = _physical(flat, torch.eye(3,dtype=u.dtype,device=u.device))
    elif backend=="ad":
        result = vmap(jacrev(physical_flux))(flat)
    elif backend=="fd":
        result = _fd(physical_flux,flat,fd_step)
    else:
        raise ValueError("unknown derivative backend")
    if not bool(torch.isfinite(result).all()):
        raise ValueError("non-finite Euler Jacobian")
    return result.reshape(*u.shape[:-1],3,3)


def _choose_gradient(a,b,da,db,minimum):
    select = a<b if minimum else a>b
    other = a>b if minimum else a<b
    return torch.where(select[:,None],da,torch.where(other[:,None],db,.5*(da+db)))


def _hllc_analytic(l,r):
    # Derivative coordinates are [rhoL,mL,EL,rhoR,mR,ER].
    eye = torch.eye(6,dtype=l.dtype,device=l.device)
    rl,ul,pl,drl,dul,dpl = _primitive(l,eye[:3])
    rr,ur,pr,drr,dur,dpr = _primitive(r,eye[3:])
    cl,cr = sound_speed(l),sound_speed(r)
    dcl = .5*cl[:,None]*(dpl/pl[:,None]-drl/rl[:,None])
    dcr = .5*cr[:,None]*(dpr/pr[:,None]-drr/rr[:,None])
    sl = torch.minimum(ul-cl,ur-cr)
    sr = torch.maximum(ul+cl,ur+cr)
    dsl = _choose_gradient(ul-cl,ur-cr,dul-dcl,dur-dcr,True)
    dsr = _choose_gradient(ul+cl,ur+cr,dul+dcl,dur+dcr,False)
    al,ar = rl*(sl-ul),rr*(sr-ur)
    dal = (sl-ul)[:,None]*drl+rl[:,None]*(dsl-dul)
    dar = (sr-ur)[:,None]*drr+rr[:,None]*(dsr-dur)
    sm = (pr-pl+ul*al-ur*ar)/(al-ar)
    dsm = (dpr-dpl+al[:,None]*dul+ul[:,None]*dal-ar[:,None]*dur-ur[:,None]*dar
           -sm[:,None]*(dal-dar))/(al-ar)[:,None]

    def star_flux(q,basis,rho,v,p,dr,dv,dp,s,ds,a,da):
        rs = a/(s-sm)
        drs = (da-rs[:,None]*(ds-dsm))/(s-sm)[:,None]
        pa = p/a
        dpa = (dp-pa[:,None]*da)/a[:,None]
        ent = q[:,2]/rho+(sm-v)*(sm+pa)
        dent = ((basis[2]-(q[:,2]/rho)[:,None]*dr)/rho[:,None]
                +(sm+pa)[:,None]*(dsm-dv)+(sm-v)[:,None]*(dsm+dpa))
        star = torch.stack((rs,rs*sm,rs*ent),1)
        dstar = torch.stack((drs,sm[:,None]*drs+rs[:,None]*dsm,
                             ent[:,None]*drs+rs[:,None]*dent),1)
        return (_physical(q,basis)+(star-q)[:,:,None]*ds[:,None,:]
                +s[:,None,None]*(dstar-basis))

    jl = _physical(l,eye[:3]); jr = _physical(r,eye[3:])
    jsl = star_flux(l,eye[:3],rl,ul,pl,drl,dul,dpl,sl,dsl,al,dal)
    jsr = star_flux(r,eye[3:],rr,ur,pr,drr,dur,dpr,sr,dsr,ar,dar)
    out = torch.where((sl>=0)[:,None,None],jl,jsl)
    out = torch.where((sm<0)[:,None,None],jsr,out)
    return torch.where((sr<=0)[:,None,None],jr,out)


def hllc_flux_jacobian(left,right,*,backend="analytic",fd_step=1e-6):
    """Return (...,3,6) HLLC-Davis interface Jacobian in left/right coordinates.

    Other HLLC wave-speed estimates and limiter derivatives are out of scope.
    The analytic max/min tie convention follows Torch; FD may cross a branch.
    """
    _check(left); _check(right)
    if left.shape!=right.shape or left.device!=right.device:
        raise ValueError("matching interface states required")
    l,r=left.reshape(-1,3),right.reshape(-1,3)
    q=torch.cat((l,r),-1)
    def flux(x):
        return hllc_flux(x[:,:3],x[:,3:])
    if backend=="analytic":
        out=_hllc_analytic(l,r)
    elif backend=="ad":
        out=vmap(jacrev(lambda x: flux(x[None])[0]))(q)
    elif backend=="fd":
        out=_fd(flux,q,fd_step)
    else:
        raise ValueError("unknown derivative backend")
    if not bool(torch.isfinite(out).all()):
        raise ValueError("non-finite HLLC Jacobian")
    return out.reshape(*left.shape[:-1],3,6)


def dg_rhs_jvp(coeff,direction,dx,*,periodic=False,backend="analytic",fd_step=1e-6):
    """Matrix-free action of the existing unlimited modal Euler DG residual.

    Includes transmissive exterior-state differentiation or periodic traces.
    No limiter/positivity filter, shock sensitivity, or time-step derivative.
    """
    from .euler_dg_1d import _operators, _rhs
    if (coeff.ndim!=3 or coeff.shape[-1]!=3 or coeff.shape[0]<2
            or not 1<=coeff.shape[1]<=4 or direction.shape!=coeff.shape
            or direction.dtype!=coeff.dtype or direction.device!=coeff.device
            or not math.isfinite(dx) or dx<=0 or not bool(torch.isfinite(direction).all())):
        raise ValueError("invalid DG coefficients, direction or cell width")
    _,w,phi,dphi,left,right=_operators(coeff.shape[1]-1,coeff.device,coeff.dtype)
    def trace(u,b): return torch.einsum('cmv,m->cv',u,b)
    def quad(u): return torch.einsum('cmv,qm->cqv',u,phi)
    atq=quad(coeff); l=trace(coeff,left); r=trace(coeff,right)
    for q in (atq,l,r): _check(q)
    def rhs(u): return _rhs(u,dx,w,phi,dphi,left,right,periodic=periodic)
    if backend=="ad":
        result=jvp(rhs,(coeff,),(direction,))[1]
    elif backend=="fd":
        if not math.isfinite(fd_step) or fd_step<=0: raise ValueError("positive finite FD step required")
        norm=float(direction.abs().max())
        if norm==0: return torch.zeros_like(coeff)
        eps=fd_step*max(1.,float(coeff.abs().max()))/norm
        for u in (coeff+eps*direction,coeff-eps*direction):
            for q in (quad(u),trace(u,left),trace(u,right)): _check(q)
        result=(rhs(coeff+eps*direction)-rhs(coeff-eps*direction))/(2*eps)
    elif backend=="analytic":
        qdot=quad(direction)
        fvol=torch.einsum('cqij,cqj->cqi',physical_flux_jacobian(atq),qdot)
        vol=torch.einsum('cqv,q,qk->ckv',fvol,w,dphi)
        dl,dr=trace(direction,left),trace(direction,right)
        j=hllc_flux_jacobian(r,l.roll(-1,0))
        fr=torch.einsum('cij,cj->ci',j,torch.cat((dr,dl.roll(-1,0)),-1))
        fl=fr.roll(1,0)
        if not periodic:
            fr[-1]=physical_flux_jacobian(r[-1])@dr[-1]
            fl[0]=physical_flux_jacobian(l[0])@dl[0]
        scale=(2*torch.arange(coeff.shape[1],dtype=coeff.dtype,device=coeff.device)+1)/dx
        result=scale[None,:,None]*(vol-fr[:,None,:]*right[None,:,None]+fl[:,None,:]*left[None,:,None])
    else:
        raise ValueError("unknown derivative backend")
    if not bool(torch.isfinite(result).all()):
        raise ValueError("non-finite DG residual derivative")
    return result
