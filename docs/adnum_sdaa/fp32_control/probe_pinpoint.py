#!/usr/bin/env python3
"""Pinpoint the C03 material-tangent bottleneck on SDAA (m32168).

Times each sub-operation of neo_hookean_material_tangent (analytic) at
256 points in float32: det, inv, the bool(all(...)) validity check, and
the full function. Same sync-bracketed timing.
"""
import sys, time, statistics, json
sys.path.insert(0, "/work/src_repo/src")
import torch
import torch_sdaa
torch_sdaa._autoload()

DEVICE = torch.device("sdaa:0")
N = 256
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

gen = torch.Generator(device=DEVICE).manual_seed(42)
F = (torch.eye(3, dtype=torch.float32, device=DEVICE).expand(N,3,3)
     + .08*torch.randn(N,3,3,generator=gen,dtype=torch.float32,device=DEVICE))

out = {}
# 1. det
med, xs = timed(lambda: torch.linalg.det(F))
out["det"] = dict(median=med, raw=xs)
# 2. inv + transpose
med, xs = timed(lambda: torch.linalg.inv(F).transpose(-1,-2))
out["inv"] = dict(median=med, raw=xs)
# 3. validity check (bool(all(...)))
j = torch.linalg.det(F)
med, xs = timed(lambda: bool(torch.all(torch.isfinite(j) & (j > torch.finfo(torch.float32).eps))))
out["bool_all"] = dict(median=med, raw=xs)
# 4. full tangent (analytic)
from tensorfem.neo_hookean_tangent import neo_hookean_material_tangent
med, xs = timed(lambda: neo_hookean_material_tangent(F, 1000., .3, backend="analytic"))
out["full_tangent"] = dict(median=med, raw=xs)
# 5. tangent without the bool check (inline the analytic body)
def tangent_no_check(F, young, poisson):
    mu = young / (2 * (1 + poisson))
    lam = young * poisson / ((1 + poisson) * (1 - 2 * poisson))
    H = torch.linalg.inv(F).transpose(-1, -2)
    eye = torch.eye(3, dtype=F.dtype, device=F.device)
    return (mu * torch.einsum("ik,JL->iJkL", eye, eye)
            + lam * torch.einsum("...iJ,...kL->...iJkL", H, H)
            + (mu - lam * torch.log(j))[..., None, None, None, None]
            * torch.einsum("...iL,...kJ->...iJkL", H, H))
med, xs = timed(lambda: tangent_no_check(F, 1000., .3))
out["tangent_no_check"] = dict(median=med, raw=xs)

print(json.dumps(out, indent=2))
print("PINPOINT_DONE")
