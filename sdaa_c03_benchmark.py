#!/usr/bin/env python3
"""TensorFEM C03 SDAA benchmark harness.

Runs Neo-Hookean TET4 material, assembly, and solve benchmarks on real SDAA
via SSH to host 10.71.12.99. Outputs JSON results and CSV timings.

Usage: python sdaa_c03_benchmark.py [--host 10.71.12.99] [--card 0] [--batch 32 256 1024]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"
HOST = "10.71.12.99"
SSH_OPTS = "-o StrictHostKeyChecking=no"

def ssh_run(cmd, timeout=1200):
    """Run command on SDAA host via sshpass."""
    full_cmd = f"timeout {timeout} sshpass -f {CRED} ssh {SSH_OPTS} test002@{HOST} '{cmd}'"
    result = subprocess.run(full_cmd, shell=True, capture_output=True, text=True, timeout=timeout+60)
    return result

def lock_card(card):
    """Atomically lock an SDAA card."""
    r = ssh_run(f"mkdir -p /tmp/sdaa_locks && mkdir /tmp/sdaa_locks/card{card} 2>/dev/null && echo OK || echo FAIL")
    return r.stdout.strip() == "OK"

def unlock_card(card):
    """Unlock SDAA card."""
    ssh_run(f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")

def probe_device(card):
    """Get SDAA device info."""
    r = ssh_run(f"docker run --rm --device /dev/tcaicard{card} {IMG} bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; python3 -c \"import torch; import torch_sdaa; torch_sdaa._autoload(); print(\\\"PyTorch:\\\", torch.__version__); print(\\\"SDAA:\\\", torch_sdaa.__version__); print(\\\"Device:\\\", torch.device(\\\"sdaa:0\\\")); x=torch.randn(3,3,device=\\\"sdaa\\\"); print(\\\"Tensor:\\\", x); print(\\\"Backend:\\\", x.device)\"' 2>&1")
    return r.stdout

def run_benchmark(card, batch_sizes, mesh_sizes, output_dir, fp_mode="fp64"):
    """Run full benchmark suite on SDAA."""
    # Create temp work dirs
    host_work = f"/tmp/adnum_sdaa_work_{card}"
    host_out = f"/tmp/adnum_sdaa_out_{card}"
    
    # Create work directory on host
    ssh_run(f"rm -rf {host_work} {host_out} && mkdir -p {host_work} {host_out}")
    
    # Copy TensorFEM source to host
    tensorfem_src = "/root/tensor-ecosystem/TensorFEM"
    r = ssh_run(f"git -C {tensorfem_src} archive 340929e596c484be8e3fc87ef1c19013d174972c | tar -x -C {host_work}")
    if r.returncode != 0:
        print(f"ERROR: Failed to copy TensorFEM source: {r.stderr}")
        return None
    
    # Create benchmark script on host
    benchmark_script = f"""
import sys
import os
import json
import time
import statistics
import torch

sys.path.insert(0, '{host_work}')
os.chdir('{host_work}')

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
D = torch.float64 if "{fp_mode}" == "fp64" else torch.float32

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
    """Warmup + timed runs with synchronize."""
    fn()  # warmup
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
    """Benchmark material tangent at various batch sizes."""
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
    """Benchmark assembly at various mesh sizes."""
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
    """Benchmark full solve at various mesh sizes."""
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
results = {
    "schema": "adnum-c03-sdaa/1",
    "device": "SDAA",
    "fp_mode": "{fp_mode}",
    "batch_sizes": {bs},
    "mesh_sizes": {ms},
    "material": [],
    "assembly": [],
    "solve": []
}

print("Starting material benchmarks...", flush=True)
for bs in {bs}:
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
for ne in {ms}:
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
for ne in {ms}:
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
"""
    
    # Write benchmark script to host
    r = ssh_run(f"cat > {host_work}/benchmark.py << 'BENCHEOF'\n{benchmark_script}\nBENCHEOF")
    if r.returncode != 0:
        print(f"ERROR: Failed to write benchmark script: {r.stderr}")
        return None
    
    # Run benchmark
    print(f"Running benchmark on SDAA card {card}...", flush=True)
    r = ssh_run(f"docker run --rm --name sdaa_c03_{card} --device /dev/tcaicard{card} "
                f"-v {host_work}:/work -v {host_out}:/out {IMG} "
                f"bash -c 'source /opt/tecoai/setvars.sh >/dev/null 2>&1; cd /work; python3 benchmark.py'",
                timeout=1200)
    
    # Capture output
    output = r.stdout + r.stderr
    print(output[-2000:] if len(output) > 2000 else output, flush=True)
    
    # Fetch results
    r_fetch = ssh_run(f"cat {host_out}/results.json 2>/dev/null")
    if r_fetch.returncode == 0 and r_fetch.stdout.strip():
        results = json.loads(r_fetch.stdout)
    else:
        print("ERROR: Failed to fetch results from SDAA")
        # Save log anyway
        Path(output_dir, "sdaa_log.txt").write_text(output)
        return None
    
    # Cleanup
    ssh_run(f"docker rm -f sdaa_c03_{card} >/dev/null 2>&1; rm -rf {host_work} {host_out}; rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    
    return results

def main():
    parser = argparse.ArgumentParser(description="TensorFEM C03 SDAA Benchmark")
    parser.add_argument("--host", default=HOST, help="SDAA host IP")
    parser.add_argument("--card", type=int, default=0, help="SDAA card number")
    parser.add_argument("--batch", nargs="+", type=int, default=[32, 256, 1024, 4096, 16384, 65536],
                        help="Batch sizes for material benchmark")
    parser.add_argument("--mesh", nargs="+", type=int, default=[6, 12, 24],
                        help="Mesh sizes (number of elements) for assembly/solve")
    parser.add_argument("--fp-mode", choices=["fp64", "fp32"], default="fp64",
                        help="Floating point mode")
    parser.add_argument("--output-dir", default="/root/tp-agent/work/m31973/docs/adnum_sdaa/c03_tet4",
                        help="Output directory")
    args = parser.parse_args()
    
    # Create output directory
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    
    # Lock card
    if not lock_card(args.card):
        print(f"ERROR: Could not lock card {args.card}")
        sys.exit(1)
    
    try:
        # Probe device
        print("Probing SDAA device...")
        device_info = probe_device(args.card)
        Path(args.output_dir, "device_info.txt").write_text(device_info)
        print(f"Device info:\n{device_info}")
        
        # Run benchmark
        results = run_benchmark(args.card, args.batch, args.mesh, args.output_dir, args.fp_mode)
        
        if results:
            # Save results
            results_path = Path(args.output_dir, f"results_{args.fp_mode}.json")
            results_path.write_text(json.dumps(results, indent=2, allow_nan=True) + "\n")
            
            # Generate CSV
            csv_path = Path(args.output_dir, f"timings_{args.fp_mode}.csv")
            with open(csv_path, "w") as f:
                f.write("type,elements_or_points,stretch,mode,median_ms,mean_ms,std_ms,error\n")
                for r in results.get("material", []):
                    if "median" in r:
                        f.write(f"material,{r['points']},,{r['mode']},{r['median']*1000:.3f},{r['mean']*1000:.3f},{r['std']*1000:.3f},{r.get('error', 'N/A')}\n")
                for r in results.get("assembly", []):
                    if "median" in r:
                        f.write(f"assembly,{r['elements']},{r['stretch']},{r['mode']},{r['median']*1000:.3f},{r['mean']*1000:.3f},{r['std']*1000:.3f},{r.get('max_error', 'N/A')}\n")
                for r in results.get("solve", []):
                    if "median" in r:
                        f.write(f"solve,{r['elements']},{r['stretch']},{r['mode']},{r['median']*1000:.3f},{r['mean']*1000:.3f},{r['std']*1000:.3f},{r.get('displacement_error', 'N/A')}\n")
            
            print(f"Results saved to {results_path}")
            print(f"Timings saved to {csv_path}")
        else:
            print("ERROR: Benchmark failed")
            sys.exit(1)
            
    finally:
        unlock_card(args.card)
        print(f"Card {args.card} unlocked")

if __name__ == "__main__":
    main()
