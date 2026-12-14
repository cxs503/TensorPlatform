import math
import pytest
import torch
from tensordg.euler_1d import GAMMA, primitive_to_conservative, physical_flux, hllc_flux
from tensordg.euler_linearization import physical_flux_jacobian, hllc_flux_jacobian, dg_rhs_jvp

D = torch.float64


def states(n):
    g=torch.Generator().manual_seed(42)
    def rand(): return torch.rand(n,dtype=D,generator=g)
    return primitive_to_conservative(.5+rand(),5*rand()-2.5,.5+rand())


def relative(a,b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))


def test_physical_jacobian_and_eigenvalues():
    u=states(64)
    a=physical_flux_jacobian(u)
    b=physical_flux_jacobian(u,backend='ad')
    f=physical_flux_jacobian(u,backend='fd')
    assert relative(b,a)<1e-12 and relative(f,a)<1e-8
    vel=u[:,1]/u[:,0]; p=(GAMMA-1)*(u[:,2]-.5*u[:,1]*vel)
    c=(GAMMA*p/u[:,0]).sqrt()
    target=torch.stack((vel-c,vel,vel+c),1)
    eig=torch.linalg.eigvals(a)
    assert eig.imag.abs().max()<1e-10
    torch.testing.assert_close(eig.real.sort(1).values,target,rtol=1e-11,atol=1e-11)


@pytest.mark.parametrize('velocity',[-3.,-.3,.3,3.])
def test_hllc_branches(velocity):
    l=primitive_to_conservative(torch.tensor([1.],dtype=D),torch.tensor([velocity],dtype=D),torch.tensor([1.],dtype=D))
    r=primitive_to_conservative(torch.tensor([.7],dtype=D),torch.tensor([velocity+.02],dtype=D),torch.tensor([.92],dtype=D))
    a=hllc_flux_jacobian(l,r); b=hllc_flux_jacobian(l,r,backend='ad'); f=hllc_flux_jacobian(l,r,backend='fd')
    assert relative(b,a)<1e-12 and relative(f,a)<1e-7


def test_contact_kink_not_classical_derivative():
    l=torch.tensor([1.,0.,2.5],dtype=D); r=torch.tensor([.5,0.,2.5],dtype=D)
    direction=torch.tensor([0.,1.,0.,0.,.5,0.],dtype=D)
    analytic=hllc_flux_jacobian(l,r)@direction
    ad=hllc_flux_jacobian(l,r,backend='ad')@direction
    fd=hllc_flux_jacobian(l,r,backend='fd')@direction
    torch.testing.assert_close(analytic,ad,atol=1e-12,rtol=1e-12)
    assert abs(float(ad[0]) - 1.)<1e-12
    assert abs(float(fd[0])-.75)<1e-5
    def flux(x):return hllc_flux(x[:3][None],x[3:][None])[0]
    q=torch.cat((l,r)); h=1e-7
    one_plus=(flux(q+h*direction)-flux(q))/h
    one_minus=(flux(q)-flux(q-h*direction))/h
    assert abs(float(one_plus[0])-1.)<1e-5
    assert abs(float(one_minus[0])-.5)<1e-5


@pytest.mark.parametrize('degree',[0,1,2,3])
@pytest.mark.parametrize('periodic',[False,True])
def test_production_rhs_action(degree,periodic):
    u=states(12)[:,None,:].repeat(1,degree+1,1);u[:,1:]*=.001
    v=torch.randn(u.shape,dtype=D,generator=torch.Generator().manual_seed(13))
    a=dg_rhs_jvp(u,v,1/12,periodic=periodic)
    b=dg_rhs_jvp(u,v,1/12,periodic=periodic,backend='ad')
    f=dg_rhs_jvp(u,v,1/12,periodic=periodic,backend='fd')
    assert relative(b,a)<1e-12 and relative(f,a)<1e-7
    if periodic: assert float(a[:,0].sum(0).abs().max())<1e-9
    else:
        sign=u.new_tensor([(-1.)**k for k in range(degree+1)])
        l=(u[0]*sign[:,None]).sum(0); dl=(v[0]*sign[:,None]).sum(0)
        r=u[-1].sum(0); dr=v[-1].sum(0)
        boundary=physical_flux_jacobian(l)@dl-physical_flux_jacobian(r)@dr
        torch.testing.assert_close(a[:,0].sum(0)/12,boundary,atol=1e-10,rtol=1e-10)


def acoustic(n,backend):
    x=(torch.arange(n,dtype=D)+.5)/n
    vel=.3; c=math.sqrt(GAMMA); H=GAMMA/(GAMMA-1)+.5*vel**2
    base=torch.tensor([1.,vel,1/(GAMMA-1)+.5*vel**2],dtype=D)
    eig=torch.tensor([1.,vel+c,H+vel*c],dtype=D)
    amp=math.sin(math.pi/n)/(math.pi/n)
    q=base.expand(n,1,3).clone()
    direction=(amp*torch.sin(2*math.pi*x))[:,None,None]*eig
    exact=(-(vel+c)*2*math.pi*amp*torch.cos(2*math.pi*x))[:,None,None]*eig
    action=dg_rhs_jvp(q,direction,1/n,periodic=True,backend=backend)
    return relative(action,exact)


def test_acoustic_p0_spatial_order():
    errors=[acoustic(n,'ad') for n in (32,64,128)]
    assert min(math.log2(a/b) for a,b in zip(errors,errors[1:]))>.98
    assert abs(acoustic(64,'analytic')-errors[1])<1e-12


def test_reject_inadmissible_and_disable_ad(monkeypatch):
    import tensordg.euler_linearization as mod
    def forbidden(*a,**kw): raise AssertionError('AD called')
    for name in ('jacrev','jvp','vmap'): monkeypatch.setattr(mod,name,forbidden)
    u=states(8)
    for backend in ('analytic','fd'):
        assert hllc_flux_jacobian(u,u.roll(1,0),backend=backend).shape==(8,3,6)
        assert dg_rhs_jvp(u[:,None],u[:,None],.125,backend=backend).shape==(8,1,3)
    with pytest.raises(ValueError,match='admissible'): physical_flux_jacobian(torch.zeros(3,dtype=D))
