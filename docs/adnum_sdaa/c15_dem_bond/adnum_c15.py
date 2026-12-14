"""C15 paired event sensitivities, independent ODE anchors and failure controls."""
import json
import math
import platform
import statistics
import time
from pathlib import Path

import numpy as np
import scipy
import torch
from scipy.integrate import solve_ivp
from tensordem.bond_event_sensitivity import BondEventModel


MODES = ('analytic', 'fd', 'ad', 'frozen')
D = torch.float64


def case(n):
    g = torch.Generator().manual_seed(42)
    model = BondEventModel()
    k = 6+4*torch.rand(n, dtype=D, generator=g)
    v = .6+.4*torch.rand(n, dtype=D, generator=g)
    w = torch.sqrt(k/model.reduced_mass)
    peak = v/w*torch.sin(torch.minimum(w*model.final_time, w.new_tensor(math.pi/2)))
    ratio = .25+.45*torch.rand(n, dtype=D, generator=g)
    ratio[1::2] += 1.
    return model, torch.stack((k, ratio*peak/model.rest_length, v), 1)


def independent(p, model):
    k, eps, v = map(float, p)
    s = model.rest_length*eps
    def rhs(t, y):
        return [y[1], -k/model.reduced_mass*y[0]]
    def event(t, y):
        return y[0]-s
    event.terminal = True
    event.direction = 1
    sol = solve_ivp(rhs, (0, model.final_time), [0., v], events=event,
                    method='DOP853', rtol=1e-12, atol=1e-14, max_step=.01)
    if not sol.success:
        raise RuntimeError(sol.message)
    x, v = sol.y[:, -1]
    if len(sol.t_events[0]):
        tau = float(sol.t_events[0][0])
        return np.array([x+v*(model.final_time-tau), v, .5*k*x*x, tau]), True
    return np.array([x, v, 0., model.final_time]), False


def rel(a, b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))


def main():
    torch.set_num_threads(1)
    data = dict(schema='adnum-c15/1', scope='independent tensile pairs, exact event flow',
                python=platform.python_version(), torch=torch.__version__,
                numpy=np.__version__, scipy=scipy.__version__, machine=platform.machine(),
                cpu=platform.processor(), threads=1, dtype='float64', timings=[],
                anchors=[], sampled=[], grazing=[], fd_sweep=[])
    for n in (32, 256, 4096):
        model, p = case(n)
        truth = model.jacobian(p)
        y, broken = model.response(p)
        total = .5*model.reduced_mass*y[:, 1].square()+y[:, 2]
        total += (~broken)*.5*p[:, 0]*y[:, 0].square()
        initial = .5*model.reduced_mass*p[:, 2].square()
        energy_error = float(((total-initial).abs()/initial).max())
        assert energy_error < 1e-12
        for backend in MODES:
            model.jacobian(p, backend=backend)
            times = []
            for _ in range(7):
                t = time.perf_counter_ns()
                got = model.jacobian(p, backend=backend)
                times.append(time.perf_counter_ns()-t)
            err = rel(got, truth)
            column_errors = [rel(got[..., i],truth[..., i]) for i in range(3)]
            valid = max(column_errors) < 1e-7
            assert valid == (backend != 'frozen')
            data['timings'].append(dict(pairs=n, backend=backend, ns=times,
                                        relative_error=err, column_errors=column_errors,
                                        broken=int(broken.sum()), energy_error=energy_error,
                                        qualified=valid))
            print(n, backend, round(statistics.median(times)/1e6,4), err, column_errors, flush=True)
    model, p = case(12)
    y, broken = model.response(p)
    for i in range(len(p)):
        ref, event = independent(p[i], model)
        err = float(np.max(np.abs(y[i].numpy()-ref)))
        assert event == bool(broken[i]) and err < 1e-10
        data['anchors'].append(dict(p=p[i].tolist(), event=event, value=y[i].tolist(),
                                    reference=ref.tolist(), max_absolute_error=err))
    p = torch.tensor([[8., .08, .8]],dtype=D)
    y, _ = model.response(p)
    a = model.jacobian(p)
    data['example'] = dict(p=p.tolist(), value=y.tolist(), analytic=a.tolist(),
                           ad=model.jacobian(p,backend='ad').tolist(),
                           frozen=model.jacobian(p,backend='frozen').tolist())
    for steps in (16,32,64,128,256,512,1024):
        got, b = model.sampled(p,steps)
        assert bool(b[0])
        data['sampled'].append(dict(steps=steps, dt=model.final_time/steps, value=got.tolist(),
                                    error=(got-y).abs().tolist()))
    for margin in (1e-2,1e-4,1e-6,1e-8):
        # Turning point lies inside horizon, so the exact grazing threshold is .2.
        q = torch.tensor([[8., .2*(1-margin), .8]],dtype=D)
        a = model.jacobian(q)
        b = model.jacobian(q,backend='ad')
        data['grazing'].append(dict(relative_gap=margin, time_derivative=float(a[0,3,1]),
                                    velocity_derivative=float(a[0,1,1]), relative_ad_error=rel(b,a)))
    for h in (1e-3,1e-4,1e-5,1e-6,1e-7,1e-8):
        a = model.jacobian(p)
        b = model.jacobian(p,backend='fd',fd_step=h)
        data['fd_sweep'].append(dict(step=h, relative_error=rel(b,a)))
    q = torch.tensor([[8., .2*(1-1e-6), .8]],dtype=D)
    try:
        model.jacobian(q,backend='fd',fd_step=1e-5)
    except ValueError as exc:
        data['branch_crossing'] = dict(status='REJECTED', reason=str(exc))
    else:
        raise AssertionError('cross-branch FD accepted')
    Path('c15_evidence.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
