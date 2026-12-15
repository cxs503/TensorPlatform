#!/usr/bin/env python3
"""
C06 Phase-field Fracture SDAA Driver.
Adapts the CPU driver to run on SDAA.
"""
import sys
import os
import json
import time
import numpy as np
import torch
import statistics
from pathlib import Path

# Set device to SDAA
torch.set_default_device("sdaa")
torch.set_num_threads(4)

# Add repo to path
sys.path.insert(0, "/work")

# Import TensorFEM modules
from tensorfem.phase_field_fracture import PhaseFieldProblem, PhaseFieldSolver, assemble, structured_quad_mesh

def relative(a, b):
    return float(np.linalg.norm(a-b)/max(np.linalg.norm(b), 1e-30))

def timed(fn, repeats):
    """Timed function with SDAA synchronization."""
    fn()
    rows=[]
    for _ in range(repeats):
        t=time.perf_counter()
        result=fn()
        if hasattr(torch, 'sdaa'):
            torch.sdaa.synchronize()
        rows.append(time.perf_counter()-t)
    return result,rows

def mixed_state(n, void=False):
    """Generate mixed state for assembly benchmark."""
    nodes, conn = structured_quad_mesh(0, 1, 0, 1, n, n)
    p = PhaseFieldProblem(nodes, conn, 1000., .3, .001, .1,
                          void_elements=np.arange(0, len(conn), 7) if void else None)
    rng = np.random.default_rng(42)
    u = .002*rng.standard_normal(2*p.n_nodes)/n
    d = .2+.05*rng.standard_normal(p.n_nodes)
    h = p.split(p.strain(u))[0].numpy()*np.array([.5, 1.5, .5, 1.5])
    return p, u, d, h

def trajectory(n, mode, *, predictor=True, check=True):
    """Run trajectory benchmark."""
    nodes, conn = structured_quad_mesh(0, 1, 0, 1, n, n)
    p = PhaseFieldProblem(nodes, conn, 1000., .3, .001, .1)
    edge = np.flatnonzero(((nodes == 0) | (nodes == 1)).any(1))
    fixed = {2*i+j: 0. for i in edge for j in (0,1)}
    solver = PhaseFieldSolver(p, fixed=fixed, derivative_backend=mode)
    peak = 0.
    previous_amplitude = 0.
    history = []
    for amplitude in (.0004, .0008, .0012, .0016, .001, .0005, .0018):
        for i in edge:
            for j in (0,1):
                solver.fixed_values[2*i+j] = amplitude*nodes[i,j]
        if predictor:
            solver.u += ((amplitude-previous_amplitude)*nodes).ravel()
        solver._apply_fixed()
        previous = solver.d.copy()
        rec = solver.newton_step(max_iter=30,tol=1e-9)
        if not rec.converged:
            raise RuntimeError(f'nonconverged at {amplitude}: {rec.residual_norms}')
        residual, _, _ = assemble(p,solver.u,solver.d,solver.history,derivative_backend=mode)
        peak = max(peak,amplitude)
        bulk = p.E/(3*(1-2*p.nu)); shear = p.E/(2*(1+p.nu))
        H = (2*bulk+2*shear/3)*peak**2
        damage = 2*H/(p.Gc/p.l+2*H)
        stress = ((1-damage)**2+p.k_res)*(2*bulk+2*shear/3)*amplitude
        right = np.flatnonzero(nodes[:,0]==1)
        reaction = float(residual[2*right].sum())
        row = dict(amplitude=amplitude,damage=float(solver.d.mean()),damage_ref=damage,
                   damage_error=float(np.max(np.abs(solver.d-damage))),
                   displacement_error=relative(solver.u,(amplitude*nodes).ravel()),
                   reaction=reaction,reaction_ref=stress,
                   reaction_relative_error=abs(reaction-stress)/abs(stress),
                   damage_drop=float(max(0.,np.max(previous-solver.d))),
                   residual=float(np.linalg.norm(residual[~solver.fixed])),
                   iterations=rec.iterations,newton_history=rec.residual_norms)
        if check:
            assert row['damage_error']<1e-8 and row['displacement_error']<1e-8, row
            assert row['reaction_relative_error']<1e-8 and row['damage_drop']<1e-10, row
            assert row['residual']<1e-8, row
        history.append(row)
        solver.update_history()
    return history

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='c06_evidence.json')
    p.add_argument('--mesh', type=int, nargs='+', default=[4, 8, 16])
    p.add_argument('--skip-local', action='store_true')
    p.add_argument('--cold', action='store_true')
    args = p.parse_args()
    
    data = dict(schema='adnum-c06/1-sdaa', scope='SDAA isolated replay',
                python=sys.version, torch=torch.__version__, machine='sdaa',
                threads=4, dtype='float64', predictor=not args.cold, assembly=[], paths=[])
    
    if not args.skip_local:
        for n in (8, 16, 32):
            prob, u, d, h = mixed_state(n, void=True)
            r0, k0, _ = assemble(prob, u, d, h)
            nu = 2*prob.n_nodes
            for mode in ('analytic', 'fd', 'ad'):
                (r, k, _), samples = timed(lambda: assemble(prob, u, d, h, derivative_backend=mode), 7)
                block = []
                for rr in (slice(None, nu), slice(nu, None)):
                    for cc in (slice(None, nu), slice(nu, None)):
                        a0 = k0[rr, cc]; a1 = k[rr, cc]
                        block.append(float(np.linalg.norm((a0-a1).data)/max(np.linalg.norm(a0.data), 1e-30)))
                status = 'PASS' if max(block) < 1e-5 else 'FAIL'
                data['assembly'].append(dict(elements=prob.n_elem, mode=mode, status=status,
                                            seconds=samples, block_errors=block,
                                            residual_difference=relative(r, r0),
                                            csr_bytes=k.data.nbytes+k.indices.nbytes+k.indptr.nbytes))
                print('assembly', prob.n_elem, mode, 1000*statistics.median(samples), max(block), flush=True)
    
    for n in args.mesh:
        for mode in ('analytic', 'fd', 'ad'):
            rows = []
            for i in range(6):
                t = time.perf_counter()
                try:
                    hist = trajectory(n, mode, predictor=not args.cold)
                    r = dict(status='PASS', seconds=time.perf_counter()-t, history=hist)
                except (RuntimeError, AssertionError) as exc:
                    r = dict(status='FAIL', seconds=time.perf_counter()-t, reason=str(exc))
                if i: rows.append(r)
            data['paths'].append(dict(elements=n*n, mode=mode, samples=rows))
            print('path', n*n, mode, 1000*statistics.median(x['seconds'] for x in rows),
                  [x['status'] for x in rows], flush=True)
    
    Path(args.output).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')

if __name__ == '__main__':
    main()
