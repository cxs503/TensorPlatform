#!/usr/bin/env python3
"""TensorFEM C03 SDAA benchmark harness."""
import sys
import os
import json
import time
import statistics
import torch

# Change to src directory where tensorfem package lives
os.chdir('/work/src')
sys.path.insert(0, '.')

# Initialize SDAA
import torch_sdaa
torch_sdaa._autoload()

from tensorfem.finite_strain_elasticity import (
    FiniteStrainTet4Model, assemble_finite_tet4, solve_finite_elastic_path,
)
from tensorfem.neo_hookean_tangent import (
    energy_piola_unchecked, neo_hookean_material_tangent,
)

DEVICE = torch.device("sdaa:0")
D = torch.float64

def bar(n, stretch):
    import math
    nodes = torch.tensor([(i/n,y,z) for i in range(n+1)
                          for z in (0.,1.) for y in (0.,1.)], dtype=D, device=DEVICE)
    pattern = ((0,6,4,7),(0,2,6,7),(0,3,2,7),(0,1,3,7),(0,5,1,7),(0,4,5,7))
    conn = torch.tensor([[4*i+j for j in tet] for i in range(n) for tet in pattern], dtype=torch.long, device=DEVICE)
    fixed = [3*i+d for i in range(len(nodes)) for d in range(3) if d != 0 or i < 4]
    model = FiniteStrainTet4Model(nodes,conn,1000.,.3,torch.tensor(fixed, dtype=torch.long, device=DEVICE))
    lam, mu = 1000.*.3/(1.3*.4), 1000./2.6
    p = mu*(stretch-1/stretch)+lam*math.log(stretch)/stretch
    force = torch.zeros(model.n_dofs,dtype=D, device=DEVICE)
    force[-12::3] = p*torch.tensor([1/3,1/6,1/6,1/3],dtype=D, device=DEVICE)
    exact = torch.zeros_like(force)
    exact[::3] = (stretch-1)*nodes[:,0]
    return model,force,exact,p

def relative(a, b):
    return float(torch.linalg.vector_norm(a-b)/torch.linalg.vector_norm(b))

def timed(fn, n_runs=10):
    fn()
    torch.sdaa.synchronize()
    samples = []
    for _ in range(n_runs):
        torch.sdaa.synchronize()
        t0 = time.perf_counter()
        out = fn()
        torch.sdaa.synchronize()
        t1 = time.perf_counter()
        samples.append(t1 - t0)
    return out, samples

def benchmark_material(n_points, mode, n_runs=10):
    gen = torch.Generator().manual_seed(42)
    F = torch.eye(3, dtype=D, device=DEVICE).expand(n_points, 3, 3) + .08 * torch.randn(n_points, 3, 3, generator=gen, dtype=D, device=DEVICE)
    ref = neo_hookean_material_tangent(F, 1000., .3)
    
    if mode == "analytic":
        out, times = timed(lambda: neo_hookean_material_tangent(F, 1000., .3, backend="analytic"), n_runs)
        error = relative(out, ref)
    elif mode == "ad_batch":
        out, times = timed(lambda: neo_hookean_material_tangent(F, 1000., .3, backend="ad_batch"), n_runs)
        error = relative(out, ref)
    else:
        raise ValueError(f"Unknown mode: {mode}")
    
    return {
        "points": n_points,
        "mode": mode,
        "seconds": times,
        "median": statistics.median(times),
        "mean": statistics.mean(times),
        "std": statistics.stdev(times) if len(times) > 1 else 0,
        "error": error,
        "peak_mem_mb": None
    }

def benchmark_assembly(n_elements, stretch, mode, n_runs=10):
    m, f, u, p = bar(n_elements, stretch)
    ref = assemble_finite_tet4(m, u, derivative_backend="analytic")
    
    if mode == "legacy":
        out, times = timed(lambda: assemble_finite_tet4(m, u, derivative_backend="legacy"), n_runs)
    elif mode == "analytic":
        out, times = timed(lambda: assemble_finite_tet4(m, u, derivative_backend="analytic"), n_runs)
    elif mode == "ad_batch":
        out, times = timed(lambda: assemble_finite_tet4(m, u, derivative_backend="ad_batch"), n_runs)
    else:
        raise ValueError(f"Unknown mode: {mode}")
    
    errors = [relative(a, b) for a, b in zip(out, ref)]
    return {
        "elements": n_elements,
        "stretch": stretch,
        "mode": mode,
        "seconds": times,
        "median": statistics.median(times),
        "mean": statistics.mean(times),
        "std": statistics.stdev(times) if len(times) > 1 else 0,
        "errors": errors,
        "max_error": max(errors)
    }

def benchmark_solve(n_elements, stretch, mode, n_runs=10):
    m, f, u, p = bar(n_elements, stretch)
    
    if mode == "legacy":
        out, times = timed(lambda: solve_finite_elastic_path(m, f, [1.], derivative_backend="legacy")[-1], n_runs)
    elif mode == "analytic":
        out, times = timed(lambda: solve_finite_elastic_path(m, f, [1.], derivative_backend="analytic")[-1], n_runs)
    elif mode == "ad_batch":
        out, times = timed(lambda: solve_finite_elastic_path(m, f, [1.], derivative_backend="ad_batch")[-1], n_runs)
    else:
        raise ValueError(f"Unknown mode: {mode}")
    
    free = torch.ones(m.n_dofs, dtype=torch.bool, device=DEVICE)
    free[m.fixed_dofs] = False
    err = relative(out.displacement, u)
    se = float((out.first_piola[:,0,0] - p).abs().max() / abs(p))
    
    return {
        "elements": n_elements,
        "stretch": stretch,
        "mode": mode,
        "seconds": times,
        "median": statistics.median(times),
        "mean": statistics.mean(times),
        "std": statistics.stdev(times) if len(times) > 1 else 0,
        "displacement_error": err,
        "stress_error": se,
        "residual": float(torch.linalg.vector_norm(out.reaction[free])),
        "min_j": float(out.jacobian.min()),
        "increments": len(out.increments),
        "corrections": sum(len(i.iterations) for i in out.increments),
        "retries": sum(i.retries for i in out.increments)
    }

# Main benchmark
batch_sizes = [32, 256]
mesh_sizes = [6, 12]

results = {
    "schema": "adnum-c03-sdaa/1",
    "device": "SDAA",
    "fp_mode": "fp64",
    "batch_sizes": batch_sizes,
    "mesh_sizes": mesh_sizes,
    "material": [],
    "assembly": [],
    "solve": []
}

print("Starting material benchmarks...", flush=True)
for bs in batch_sizes:
    for mode in ["analytic", "ad_batch"]:
        try:
            r = benchmark_material(bs, mode, n_runs=10)
            results["material"].append(r)
            print(f"  material {bs} {mode}: median={r['median']*1000:.3f}ms error={r['error']:.2e}", flush=True)
        except Exception as e:
            import traceback
            print(f"  material {bs} {mode}: FAILED - {e}", flush=True)
            print(traceback.format_exc()[-500:], flush=True)
            results["material"].append({"points": bs, "mode": mode, "error": str(e), "status": "FAILED"})

print("Starting assembly benchmarks...", flush=True)
for ne in mesh_sizes:
    for stretch in [1.2, 1.5]:
        for mode in ["analytic", "ad_batch"]:
            try:
                r = benchmark_assembly(ne, stretch, mode, n_runs=10)
                results["assembly"].append(r)
                print(f"  assembly {ne} {stretch} {mode}: median={r['median']*1000:.3f}ms max_err={r['max_error']:.2e}", flush=True)
            except Exception as e:
                import traceback
                print(f"  assembly {ne} {stretch} {mode}: FAILED - {e}", flush=True)
                print(traceback.format_exc()[-500:], flush=True)
                results["assembly"].append({"elements": ne, "stretch": stretch, "mode": mode, "error": str(e), "status": "FAILED"})

print("Starting solve benchmarks...", flush=True)
for ne in mesh_sizes:
    for stretch in [1.2, 1.5]:
        for mode in ["analytic", "ad_batch"]:
            try:
                r = benchmark_solve(ne, stretch, mode, n_runs=10)
                results["solve"].append(r)
                print(f"  solve {ne} {stretch} {mode}: median={r['median']*1000:.3f}ms disp_err={r['displacement_error']:.2e}", flush=True)
            except Exception as e:
                import traceback
                print(f"  solve {ne} {stretch} {mode}: FAILED - {e}", flush=True)
                print(traceback.format_exc()[-500:], flush=True)
                results["solve"].append({"elements": ne, "stretch": stretch, "mode": mode, "error": str(e), "status": "FAILED"})

# Write results
with open('/out/results.json', 'w') as f:
    json.dump(results, f, indent=2, allow_nan=True)

print("SDAA_C03_DONE", flush=True)
