import pytest
import torch

from examples.adnum_c15 import case, independent, rel
from tensordem.bond_event_sensitivity import BondEventModel

D = torch.float64


@pytest.mark.parametrize('n',[8,32,256])
def test_matched(n):
    m,p = case(n)
    a = m.jacobian(p)
    for backend in ('fd','ad'):
        b = m.jacobian(p,backend=backend)
        assert all(rel(b[...,i],a[...,i])<1e-7 for i in range(3))
    y,broken = m.response(p)
    assert int(broken.sum())==n//2
    energy=.5*m.reduced_mass*y[:,1].square()+y[:,2]+(~broken)*.5*p[:,0]*y[:,0].square()
    torch.testing.assert_close(energy,.5*m.reduced_mass*p[:,2].square(),rtol=1e-12,atol=1e-12)


@pytest.mark.parametrize('row', [[8.,.08,.8],[8.,.24,.8],[10.,.1,.7]])
def test_independent_events(row):
    m=BondEventModel()
    p=torch.tensor([row],dtype=D)
    value,mask=m.response(p)
    ref,broken=independent(p[0],m)
    torch.testing.assert_close(value[0],torch.tensor(ref),rtol=1e-10,atol=1e-10)
    assert bool(mask[0])==broken


def test_frozen_schedule_not_event_sensitivity():
    m=BondEventModel()
    p=torch.tensor([[8.,.08,.8]],dtype=D)
    a=m.jacobian(p)
    f=m.jacobian(p,backend='frozen')
    assert not bool(f[:,:,1].any())
    assert float(a[0,3,1])>1. and float(a[0,1,1])<-1.
    torch.testing.assert_close(a[0,2,1],p[0,0]*p[0,1])


def test_grazing_and_fd_branch_rejection():
    m=BondEventModel()
    with pytest.raises(ValueError,match='grazing'):
        m.jacobian(torch.tensor([[8.,.2,.8]],dtype=D))
    p=torch.tensor([[8.,.2*(1-1e-6),.8]],dtype=D)
    with pytest.raises(ValueError,match='crosses event'):
        m.jacobian(p,backend='fd',fd_step=1e-5)
    assert rel(m.jacobian(p,backend='ad'),m.jacobian(p))<1e-8


def test_sampled_refinement_and_plateau():
    m=BondEventModel()
    p=torch.tensor([[8.,.08,.8]],dtype=D)
    ref,_=m.response(p)
    coarse,_=m.sampled(p,16)
    fine,_=m.sampled(p,1024)
    assert rel(fine,ref)<rel(coarse,ref)
    a,_=m.sampled(p,64)
    q=p.clone()
    q[:,1]+=1e-7
    b,_=m.sampled(q,64)
    assert torch.equal(a,b)


def test_no_ad_and_invalid(monkeypatch):
    import tensordem.bond_event_sensitivity as mod
    def forbidden(*a,**kw):
        raise AssertionError('AD invoked')
    monkeypatch.setattr(mod,'jacrev',forbidden)
    m,p=case(8)
    m.jacobian(p)
    m.jacobian(p,backend='fd')
    with pytest.raises(ValueError,match='positive CPU'):
        m.response(p.float())
    with pytest.raises(ValueError,match='horizon'):
        m.response(p*100)
