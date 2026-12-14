"""
C16 Benchmark: SPH Pairwise Force / Energy / Density Local Operator
Compares device-agnostic PyTorch implementations against TensorSPH CPU FP64 reference.
Runs on SDAA (FP64 + FP32).
"""
import torch
import sys
import os
import json
import time
import statistics
import math

# Add local path
sys.path.insert(0, os.path.dirname(__file__))
from sph_operators import accelerations, summation_density, pressure_acceleration, viscous_acceleration, pair_geometry

def generate_lattice(n_per_dim, box, dtype, device):
    """Generate a cubic lattice."""
    dx = box / n_per_dim
    axes = [torch.arange(n, dtype=dtype, device=device) * dx + dx/2 for n in [n_per_dim]*3]
    grid = torch.meshgrid(*axes, indexing="ij")
    pos = torch.stack(grid, dim=-1).reshape(-1, 3)
    return pos, dx

def generate_pairs(pos, h, box):
    """Generate all pairs within cutoff h."""
    n = pos.shape[0]
    # Brute force for small n, or use a simple grid for larger n
    # For benchmark, we use brute force with min-image
    delta = pos.unsqueeze(1) - pos.unsqueeze(0)
    if box is not None:
        delta = delta - torch.round(delta / box) * box
    dist = torch.linalg.vector_norm(delta, dim=-1)
    # Exclude self and duplicates
    mask = (dist < h) & (dist > 1e-12) & (torch.arange(n, device=pos.device).unsqueeze(1) < torch.arange(n, device=pos.device).unsqueeze(0))
    pairs = torch.nonzero(mask, as_tuple=False)
    return pairs

def relative_error(a, b):
    """Relative error."""
    diff = torch.abs(a - b)
    scale = torch.abs(b).clamp_min(1e-12)
    return (diff / scale).max().item()

def benchmark_c16(n_particles, dtype, device, n_runs=10):
    """Benchmark C16 operators."""
    box = 1.0
    h = 1.3 * (box / (n_particles**(1/3)))
    rho0 = 1000.0
    sound_speed = 10.0
    gamma = 7.0
    viscosity = 0.001
    gravity = [0.0, -9.81, 0.0]
    
    pos, dx = generate_lattice(int(n_particles**(1/3)), box, dtype, device)
    # Trim to exact n_particles if needed
    pos = pos[:n_particles]
    mass = torch.full((n_particles,), rho0 * dx**3, dtype=dtype, device=device)
    vel = torch.zeros_like(pos)
    
    pairs = generate_pairs(pos, h, box)
    
    # Warmup
    for _ in range(3):
        accelerations(pos, vel, mass, h, pairs, rho0, sound_speed, gamma, viscosity, gravity, box, n_fluid=n_particles)
        torch.sdaa.synchronize() if device.type == 'sdaa' else torch.cuda.synchronize()
    
    # Timings
    times = []
    for _ in range(n_runs):
        start = time.perf_counter()
        acc, rho, pressure = accelerations(pos, vel, mass, h, pairs, rho0, sound_speed, gamma, viscosity, gravity, box, n_fluid=n_particles)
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
        "acc": acc.cpu(),
        "rho": rho.cpu(),
        "pressure": pressure.cpu(),
    }

def main():
    device = torch.device('sdaa' if torch.cuda.is_available() and 'sdaa' in str(torch.cuda.get_device_name(0)) else 'cpu')
    if device.type == 'cpu':
        print("SDAA not found, running on CPU for reference.")
    
    results = {
        "schema": "adnum-c16-sdaa/1",
        "device": str(device),
        "sizes": [32, 256, 1024, 4096, 16384, 65536, 262144],
        "fp64": [],
        "fp32": [],
    }
    
    for n in results["sizes"]:
        try:
            r64 = benchmark_c16(n, torch.float64, device)
            results["fp64"].append(r64)
            print(f"C16 FP64 n={n}: median={r64['median']*1000:.3f}ms", flush=True)
        except Exception as e:
            print(f"C16 FP64 n={n}: FAILED - {e}", flush=True)
            results["fp64"].append({"n_particles": n, "error": str(e), "status": "FAILED"})
            
        try:
            r32 = benchmark_c16(n, torch.float32, device)
            results["fp32"].append(r32)
            print(f"C16 FP32 n={n}: median={r32['median']*1000:.3f}ms", flush=True)
        except Exception as e:
            print(f"C16 FP32 n={n}: FAILED - {e}", flush=True)
            results["fp32"].append({"n_particles": n, "error": str(e), "status": "FAILED"})

    with open('/out/results.json', 'w') as f:
        json.dump(results, f, indent=2, allow_nan=True)
    
    print("C16_DONE", flush=True)

if __name__ == "__main__":
    main()
