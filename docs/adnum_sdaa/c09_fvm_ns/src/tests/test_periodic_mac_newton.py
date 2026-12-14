import pytest
import torch
from scripts.adnum_c09 import setup, trajectory, relative


@pytest.mark.parametrize('n',[4,8,12])
def test_residual_actions_and_projection(n):
    s=setup(n)
    u=s.velocity
    d=torch.randn(u.shape,dtype=u.dtype,generator=torch.Generator().manual_seed(19))
    torch.testing.assert_close(s.projection_action(d),s.project(d)[0],rtol=1e-12,atol=1e-12)
    # Variable prescribed viscosity is differentiated as a fixed linear operator.
    x,y,z=s.centers()
    s.dynamic_viscosity=.05*(1+.2*torch.sin(x)*torch.cos(y)*torch.cos(z))
    a=s.residual_action(u,u,d)
    for mode in ('ad','fd'):
        assert relative(s.residual_action(u,u,d,backend=mode),a)<1e-8
    h=1e-5
    assert relative((s.residual(u+h*d,u)-s.residual(u-h*d,u))/(2*h),a)<1e-8


@pytest.mark.parametrize('mode',['analytic','fd','ad','ad-preconditioned'])
def test_same_root(mode):
    r,s=trajectory(4,mode)
    a,t=trajectory(4,'fixed')
    assert r['status']==a['status']=='PASS'
    assert relative(s.velocity,t.velocity)<1e-9
    assert relative(s.pressure,t.pressure)<1e-8


def test_stiff_negative_control():
    r,s=trajectory(8,'fixed',dt=.3,viscosity=1.,steps=1)
    assert r['status']=='FAIL' and s.time==0 and len(s.history)==0
    for mode in ('analytic','ad-preconditioned'):
        r,s=trajectory(8,mode,dt=.3,viscosity=1.,steps=1)
        assert r['status']=='PASS'


def test_no_ad_and_failed_step(monkeypatch):
    import tensorfvm.periodic_mac_newton as module
    def forbidden(*args,**kwargs):
        raise AssertionError('AD invoked')
    monkeypatch.setattr(module,'jvp',forbidden)
    s=setup(4)
    s.step_newton(backend='analytic')
    s.step_newton(backend='fd')
    from dataclasses import replace
    s=setup(4)
    s.config=replace(s.config,nonlinear_iterations=4,nonlinear_tolerance=1e-30)
    u=s.velocity.clone(); p=s.pressure.clone()
    with pytest.raises(RuntimeError): s.step_newton(backend='analytic')
    assert torch.equal(s.velocity,u) and torch.equal(s.pressure,p)
    assert s.time==0 and not s.history and not s.last_newton['accepted']
