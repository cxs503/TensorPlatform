#!/usr/bin/env python3
"""Controlled FP64 vs FP32 probe on the same SDAA card (m32168).

Runs the C03 material tangent (neo_hookean_material_tangent, analytic) at
256 points in both float64 and float32, plus a plain matmul, with the same
sync-bracketed timing. Answers: is the FP32 slowdown real (vs FP64 on the
same card, same source, same method)?
"""
import sys, time, statistics, json
sys.path.insert(0, "/work/src_repo/src")
import torch
import torch_sdaa
torch_sdaa._autoload()
from tensorfem.neo_hookean_tangent import neo_hookean_material_tangent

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

def make_F(dtype):
    gen = torch.Generator(device=DEVICE).manual_seed(42)
    return (torch.eye(3, dtype=dtype, device=DEVICE).expand(N,3,3)
            + .08*torch.randn(N,3,3,generator=gen,dtype=dtype,device=DEVICE))

out = {}
for dt in (torch.float64, torch.float32):
    F = make_F(dt)
    # material tangent analytic
    med, xs = timed(lambda: neo_hookean_material_tangent(F, 1000., .3, backend="analytic"))
    out[f"tangent_{dt}"] = dict(median=med, raw=xs)
    # plain matmul (3x3x3x3 -> 3x3 via einsum, same shape as tangent)
    H = torch.linalg.inv(F).transpose(-1,-2)
    med2, xs2 = timed(lambda: torch.einsum("...iJ,...kL->...iJkL", H, H))
    out[f"einsum_{dt}"] = dict(median=med2, raw=xs2)
    # plain bmm
    med3, xs3 = timed(lambda: torch.bmm(F, F.transpose(-1,-2)))
    out[f"bmm_{dt}"] = dict(median=med3, raw=xs3)

print(json.dumps(out, indent=2))
print("PROBE_DONE")
