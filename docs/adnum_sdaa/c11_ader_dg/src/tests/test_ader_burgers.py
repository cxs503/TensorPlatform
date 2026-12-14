import math
import pytest
import torch
from tensordg.ader_burgers import AderBurgers, time_jet
from tensordg.burgers_1d import burgers_error


@pytest.mark.parametrize('n', [32, 256, 4096])
def test_time_jets(n):
    z = torch.randn(n, 4, dtype=torch.float64, generator=torch.Generator().manual_seed(42))
    a, b = time_jet(z), time_jet(z, 'ad')
    torch.testing.assert_close(a, b, rtol=1e-12, atol=1e-12)


def local_exact(z, t):
    # Independent local characteristic solve for the cubic Taylor polynomial.
    u,a,b,c = z.unbind(-1)
    y = u.clone()
    for _ in range(30):
        x = -t*y
        f = u+a*x+b*x*x/2+c*x**3/6
        y -= (y-f)/(1+t*(a+b*x+c*x*x/2))
    return y


def test_local_predictor_order():
    z = torch.tensor([[.8,.7,-.5,.4],[.5,-.2,.6,.8]], dtype=torch.float64)
    jet = time_jet(z,'ad')
    errors=[]
    for t in (.08,.04,.02):
        pred=jet@torch.tensor([1.,t,t*t/2,t**3/6],dtype=z.dtype)
        errors.append(float((pred-local_exact(z,t)).norm()))
    assert min(math.log2(a/b) for a,b in zip(errors,errors[1:]))>3.7


@pytest.mark.parametrize('p', [2,3])
def test_full_path_and_convergence(p):
    errors=[]
    for n in (12,24,48):
        op=AderBurgers(n,p)
        a,_=op.solve()
        b,_=op.solve(backend='ad')
        torch.testing.assert_close(a,b,rtol=1e-11,atol=1e-12)
        assert abs(float(a[:,0].mean()-op.initial()[:,0].mean()))<1e-12
        errors.append(burgers_error(op.centers,a,.05)['relative_l2'])
    assert min(math.log2(a/b) for a,b in zip(errors,errors[1:]))>p+.7


def test_no_ad_and_invalid(monkeypatch):
    import tensordg.ader_burgers as mod
    def forbidden(*a, **kw):
        raise AssertionError('AD invoked')
    monkeypatch.setattr(mod,'jvp',forbidden)
    AderBurgers(8).solve()
    with pytest.raises(ValueError): AderBurgers(1)
    with pytest.raises(ValueError): AderBurgers(8).solve(final=.2)
