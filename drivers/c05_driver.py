#!/usr/bin/env python3
"""
C05 Shallow Shell Buckling SDAA Driver.
Adapts the CPU driver to run on SDAA.
"""
import sys
import os
import json
import time
import math
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.shallow_shell_postbuckling import ShallowShellStrip

MODES = ('analytic', 'fd', 'ad')

def relative(a, b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b).clamp_min(1e-30))

def timed(fn, repeats=7):
    """Timed function with SDAA synchronization."""
    fn()
    times = []
    for _ in range(repeats):
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        t = time.perf_counter()
        result = fn()
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        times.append(time.perf_counter() - t)
    return result, times

def path(model, backend):
    """Run path benchmark."""
    crit, mode = model.continuous_critical()
    q = torch.zeros(len(model.free), dtype=torch.float64)
    rows = []
    for factor in (0., .5, .9, 1.2, 1.4, 1.6, 1.8, 2.):
        shortening = factor*crit*model.length/model.A
        amplitude = 2*math.sqrt(max(0.,shortening/model.length-crit/model.A))*model.length/(mode*math.pi)
        exact = model.sine(mode, amplitude)
        if factor == 1.2:
            q = model.sine(mode, 1.25*amplitude)
        q, info = model.solve(shortening, q, backend=backend)
        exact_reaction = min(factor, 1.)*crit
        field_error = relative(model.displacement(q), model.displacement(exact))
        reaction_error = abs(info['reaction']-exact_reaction)/max(crit,1e-30)
        assert field_error < .01 and reaction_error < .001 and info['residual'] <= 1e-10
        assert info['minimum_eigenvalue'] > 0
        rows.append(dict(factor=factor,shortening=shortening,field_error=field_error,
                         reaction_error=reaction_error,reference_reaction=exact_reaction,
                         peak_deflection=float(model.displacement(q).abs().max()),
                         reference_amplitude=amplitude,**info))
    return dict(rows=rows, iterations=sum(r['iterations'] for r in rows), state=q.tolist())

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='c05_evidence.json')
    p.add_argument('--curvature', type=float, nargs='+', default=[0., .1])
    p.add_argument('--elements', type=int, nargs='+', default=[8, 16, 32])
    args = p.parse_args()
    
    data = dict(schema='adnum-c05/1-sdaa', scope='SDAA isolated replay',
                python=sys.version, torch=torch.__version__, machine='sdaa',
                threads=4, dtype='float64', critical=[], local=[], paths=[])
    
    for curvature in args.curvature:
        for n in args.elements:
            model = ShallowShellStrip(n, curvature=curvature)
            truth, mode = model.continuous_critical()
            for backend in MODES:
                got = model.critical(backend=backend)
                assert abs(got/truth-1) < .001
                data['critical'].append(dict(curvature=curvature,elements=n,backend=backend,
                                             critical=got,reference=truth,mode=mode,error=abs(got/truth-1)))
            q = model.sine(mode,.01)+.001*torch.randn(len(model.free),dtype=torch.float64,
                                                       generator=torch.Generator().manual_seed(42))
            shortening = 1.5*truth*model.length/model.A
            base = model.response(q,shortening)
            for backend in MODES:
                model.response(q,shortening,backend=backend)
                times=[]
                for _ in range(7):
                    start=time.perf_counter_ns()
                    e,f,K=model.response(q,shortening,backend=backend)
                    times.append(time.perf_counter_ns()-start)
                err=relative(K,base[2]); ferr=relative(f,base[1])
                assert err<1e-6 and ferr<1e-10
                data['local'].append(dict(curvature=curvature,elements=n,backend=backend,
                                         ns=times,tangent_error=err,force_error=ferr))
            for backend in MODES:
                path(model,backend)
                samples=[]
                for _ in range(5):
                    start=time.perf_counter_ns()
                    try:
                        row=path(model,backend)
                        row['status']='PASS'
                    except (RuntimeError,AssertionError) as exc:
                        row=dict(status='FAIL',reason=str(exc))
                    row['ns']=time.perf_counter_ns()-start
                    samples.append(row)
                data['paths'].append(dict(curvature=curvature,elements=n,backend=backend,samples=samples))
                print(curvature,n,backend,statistics.median([r['ns'] for r in samples])/1e6,
                      [r['status'] for r in samples],flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')

if __name__ == '__main__':
    main()
