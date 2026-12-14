"""
C17 Benchmark: SPH Implicit Newton-GMRES Solver
"""
import torch
import sys
import os
import json
import time
import statistics

sys.path.insert(0, os.path.dirname(__file__))
from solver import newton_gmres_solve, hydrostatic_residual

def generate_lattice(n_per_dim, box, dtype, device):
    dx = box / n_per_dim
    axes = [torch.arange(n, dtype=dtype, device=device) * dx + dx/2 for n in [n_per_dim]*3]
    grid = torch.meshgrid(*axes, indexing="ij")
    pos = torch.stack(grid, dim=-1).reshape(-1, 3)
    return pos, dx

def benchmark_c17(n_particles, dtype, device, n_runs=5):
    box = 1.0
    h = 1.3 * (box / (n_particles**(1/3)))
    rho0 = 1000.0
    sound_speed = 10.0
    gamma = 7.0
    gravity = [0.0, -9.81, 0.0]
    
    pos, dx = generate_lattice(int(n_particles**(1/3)), box, dtype, device)
    pos = pos[:n_particles]
    mass = torch.full((n_particles,), rho0 * dx**3, dtype=dtype, device=device)
    n_fluid = n_particles
    
    # Warmup
    for _ in range(2):
        newton_gmres_solve(mass, pos, rho0, sound_speed, gamma, gravity, h, None, box, n_fluid, max_iter=5)
        torch.sdaa.synchronize() if device.type == 'sdaa' else torch.cuda.synchronize()
    
    times = []
    for _ in range(n_runs):
        start = time.perf_counter()
        sol_mass, info = newton_gmres_solve(mass, pos, rho0, sound_speed, gamma, gravity, h, None, box, n_fluid, max_iter=10)
        if device.type == 'sdaa':
            torch.sdaa.synchronize()
        else:
            torch.cuda.synchronize()
        end = time.perf_counter()
        times.append(end - start)
        
    return {
        "n_particles": n_particles,
        "dtype": str(dtype),
        "device": str(device),
        "times": times,
        "median": statistics.median(times),
        "mean": statistics.mean(times),
        "iterations": info["iterations"],
        "final_residual": info["residual_history"][-1] if info["residual_history"] else None,
    }

def main():
    device = torch.device('sdaa' if torch.cuda.is_available() and 'sdaa' in str(torch.cuda.get_device_name(0)) else 'cpu')
    if device.type == 'cpu':
        print("SDAA not found, running on CPU for reference.")
        
    results = {
        "schema": "adnum-c17-sdaa/1",
        "device": str(device),
        "sizes": [64, 512, 4096],  # At least 3 sizes
        "fp64": [],
        "fp32": [],
    }
    
    for n in results["sizes"]:
        try:
            r64 = benchmark_c17(n, torch.float64, device)
            results["fp64"].append(r64)
            print(f"C17 FP64 n={n}: median={r64['median']*1000:.3f}ms", flush=True)
        except Exception as e:
            print(f"C17 FP64 n={n}: FAILED - {e}", flush=True)
            results["fp64"].append({"n_particles": n, "error": str(e), "status": "FAILED"})
            
        try:
            r32 = benchmark_c17(n, torch.float32, device)
            results["fp32"].append(r32)
            print(f"C17 FP32 n={n}: median={r32['median']*1000:.3f}ms", flush=True)
        except Exception as e:
            print(f"C17 FP32 n={n}: FAILED - {e}", flush=True)
            results["fp32"].append({"n_particles": n, "error": str(e), "status": "FAILED"})

    with open('/out/c17_results.json', 'w') as f:
        json.dump(results, f, indent=2, allow_nan=True)
    
    print("C17_DONE", flush=True)

if __name__ == "__main__":
    main()
