#!/usr/bin/env python3
"""Test closed-form 3x3 inverse vs torch.linalg.inv on SDAA (m32168).

Verifies: (1) fast_inv3x3 is correct (matches linalg.inv to FP32 rounding),
(2) it is ~1000x faster, (3) the full material tangent with fast inverse
scales to large batches.
"""
import sys, time, statistics, json
sys.path.insert(0, "/work/src_repo/src")
import torch
import torch_sdaa
torch_sdaa._autoload()

DEVICE = torch.device("sdaa:0")
N_SAMPLES = 7

def timed(fn):
    fn()
    torch.sdaa.synchronize()
    xs = []
    for _ in range(N_SAMPLES):
        torch.sdaa.synchronize()
        t0 = time.perf_counter()
        fn()
        torch.sdaa.synchronize()
        xs.append(time.perf_counter() - t0)
    return statistics.median(xs), xs

def fast_inv3x3(A):
    """Closed-form 3x3 inverse for a batch of matrices A: (...,3,3)."""
    a = A[..., 0, 0]; b = A[..., 0, 1]; c = A[..., 0, 2]
    d = A[..., 1, 0]; e = A[..., 1, 1]; f = A[..., 1, 2]
    g = A[..., 2, 0]; h = A[..., 2, 1]; i = A[..., 2, 2]
    det = a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g)
    inv = torch.stack([
        (e*i - f*h), -(b*i - c*h),  (b*f - c*e),
        -(d*i - f*g),  (a*i - c*g), -(a*f - c*d),
         (d*h - e*g), -(a*h - b*g),  (a*e - b*d),
    ], dim=-1).reshape(*A.shape[:-2], 3, 3)
    return inv / det[..., None, None]

def fast_energy_piola(F, young, poisson, J=None):
    mu = young / (2 * (1 + poisson))
    lam = young * poisson / ((1 + poisson) * (1 - 2 * poisson))
    log_j = torch.log(torch.linalg.det(F) if J is None else J)
    inv_t = fast_inv3x3(F).transpose(-1, -2)
    energy = .5 * mu * ((F * F).sum(dim=(-2, -1)) - 3) - mu * log_j + .5 * lam * log_j**2
    P = mu * (F - inv_t) + lam * log_j[..., None, None] * inv_t
    return energy, P

def fast_tangent(F, young, poisson, *, backend="analytic"):
    j = torch.linalg.det(F)
    if backend == "analytic":
        mu = young / (2 * (1 + poisson))
        lam = young * poisson / ((1 + poisson) * (1 - 2 * poisson))
        H = fast_inv3x3(F).transpose(-1, -2)
        eye = torch.eye(3, dtype=F.dtype, device=F.device)
        return (mu * torch.einsum("ik,JL->iJkL", eye, eye)
                + lam * torch.einsum("...iJ,...kL->...iJkL", H, H)
                + (mu - lam * torch.log(j))[..., None, None, None, None]
                * torch.einsum("...iL,...kJ->...iJkL", H, H))
    if backend == "ad_batch":
        def stress(q):
            return fast_energy_piola(q, young, poisson)[1]
        from torch.func import jacrev, vmap
        a = vmap(jacrev(stress))(F.reshape(-1, 3, 3))
        return a.reshape(*F.shape[:-2], 3, 3, 3, 3)
    raise ValueError("backend must be analytic or ad_batch")

out = {}
for N in (256, 4096, 65536):
    gen = torch.Generator(device=DEVICE).manual_seed(42)
    F = (torch.eye(3, dtype=torch.float32, device=DEVICE).expand(N,3,3)
         + .08*torch.randn(N,3,3,generator=gen,dtype=torch.float32,device=DEVICE))
    # correctness: fast vs linalg
    ref = torch.linalg.inv(F)
    fast = fast_inv3x3(F)
    rel = float(torch.linalg.vector_norm(fast - ref) / torch.linalg.vector_norm(ref))
    # timing
    med_l, _ = timed(lambda: torch.linalg.inv(F))
    med_f, _ = timed(lambda: fast_inv3x3(F))
    med_t, _ = timed(lambda: fast_tangent(F, 1000., .3, backend="analytic"))
    out[str(N)] = dict(inv_linalg_s=med_l, inv_fast_s=med_f,
                       speedup=med_l/med_f, tangent_fast_s=med_t,
                       rel_err_vs_linalg=rel)
    print(f"N={N}: linalg.inv={med_l:.4f}s fast_inv={med_f:.6f}s "
          f"({med_l/med_f:.0f}x) tangent_fast={med_t:.4f}s rel_err={rel:.2e}", flush=True)

print(json.dumps(out, indent=2))
print("FASTINV_DONE")
