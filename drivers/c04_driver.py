#!/usr/bin/env python3
"""
C04 J2 Plasticity SDAA Driver.
Adapts the CPU driver to run on SDAA.
"""
import sys
import os
import json
import time
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.j2_plane_stress import (J2PlaneStressMaterial, MembraneState,
    plane_stress_return, MembraneProblem, solve_step)

D = torch.float64
MAT = J2PlaneStressMaterial(210000., .3, 250., 2000.)
MODES = ('analytic', 'ad')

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

def patch(n, mode, steps=8):
    """Run patch benchmark."""
    nodes = torch.tensor([(i/n, j/n) for j in range(n+1) for i in range(n+1)], dtype=D)
    elements = torch.tensor([(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(n) for i in range(n)])
    left = torch.nonzero(nodes[:,0]==0).flatten()
    right = torch.nonzero(nodes[:,0]==1).flatten()
    fixed = torch.cat((2*left, torch.tensor([1])))
    prescribed = torch.cat((fixed, 2*right))
    problem = MembraneProblem(nodes, elements, 1., MAT, fixed)
    state = MembraneState.virgin(problem.n_gauss)
    u = torch.zeros(problem.n_dofs, dtype=D)
    peak = .012
    hist = []
    alpha_peak = (MAT.young*peak - MAT.yield_stress)/(MAT.young + MAT.hardening)
    peak_stress = MAT.yield_stress + MAT.hardening*alpha_peak
    path = torch.linspace(peak/steps, peak, steps, dtype=D).tolist() + [peak-peak_stress/(4*MAT.young), peak-peak_stress/(2*MAT.young)]
    
    for x in path:
        vals = torch.cat((torch.zeros(len(fixed), dtype=D), torch.full((len(right),), x, dtype=D)))
        before = state.alpha.clone()
        u, r, ok = solve_step(problem, state, u, prescribed=prescribed, values=vals, derivative_backend=mode)
        if not ok:
            raise RuntimeError(f'nonconverged n={n} mode={mode} strain={x}')
        assert torch.equal(before, state.alpha)
        state = r.state
        if x >= peak or len(hist) < steps:
            alpha = max(0., (MAT.young*x - MAT.yield_stress)/(MAT.young + MAT.hardening))
            stress = MAT.yield_stress + MAT.hardening*alpha if alpha else MAT.young*x
        else:
            alpha = alpha_peak
            stress = peak_stress + MAT.young*(x-peak)
        lat = -MAT.poisson*stress/MAT.young - .5*alpha
        expected = torch.stack((x*nodes[:,0], lat*nodes[:,1]), dim=1).reshape(-1)
        row = dict(strain=x, stress=float(r.stress[...,0].mean()), stress_ref=stress,
                   stress_rel_error=float((r.stress[...,0]-stress).abs().max()/abs(stress)),
                   displacement_rel_error=relative(u, expected), alpha=float(state.alpha.mean()),
                   alpha_ref=alpha, plastic_work_increment=float((r.dWp*problem.kinematics.weight).sum()),
                   residual=r.residual_norm, reaction=float(r.fint[2*right].sum()))
        assert row['stress_rel_error'] < 1e-8 and row['displacement_rel_error'] < 1e-8
        assert abs(row['alpha'] - alpha) < 1e-10 and row['plastic_work_increment'] >= -1e-12
        assert abs(row['reaction'] - stress)/abs(stress) < 1e-8
        hist.append(row)
    return hist

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='c04_evidence.json')
    p.add_argument('--patch-size', type=int, nargs='+', default=[32, 256, 1024])
    p.add_argument('--skip-material', action='store_true')
    args = p.parse_args()
    
    data = dict(schema='adnum-c04/1-sdaa', scope='SDAA isolated replay', 
                python=sys.version, torch=torch.__version__, machine='sdaa', 
                threads=4, dtype='float64', material=[], patch=[])
    
    # Material benchmarks
    for n in (() if args.skip_material else (32, 256, 2048)):
        for scale in (.0001, .008):
            e = scale*torch.randn(n, 3, dtype=D, generator=torch.Generator().manual_seed(42))
            s = MembraneState.virgin(n)
            ref = plane_stress_return(MAT, e, s)
            for mode in MODES:
                got, t = timed(lambda: plane_stress_return(MAT, e, s, derivative_backend=mode))
                err = relative(got[3], ref[3])
                assert err < 1e-10
                assert got[4]['sigma_zz_max_abs'] < 1e-9*MAT.yield_stress
                row = dict(points=n, scale=scale, mode=mode, seconds=t, tangent_rel_error=err,
                           stress_rel_error=relative(got[0], ref[0]), iterations=got[4]['newton_iterations'],
                           sigma_zz_max_abs=got[4]['sigma_zz_max_abs'])
                data['material'].append(row)
                print('material', n, scale, mode, statistics.median(t)*1e3, flush=True)
    
    # Patch benchmarks
    for n in args.patch_size:
        for mode in MODES:
            hist, t = timed(lambda: patch(n, mode))
            data['patch'].append(dict(elements=n*n, mode=mode, seconds=t, history=hist))
            print('patch', n*n, mode, statistics.median(t)*1e3, flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')

if __name__ == '__main__':
    main()
