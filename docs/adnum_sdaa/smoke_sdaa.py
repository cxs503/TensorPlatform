#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quick SDAA smoke test for C01/C02 adapter prerequisites (m32106)."""
import json
import os
import sys
import time
import torch

DEV = "sdaa:0"
out = {}

# 1. basic device
out["sdaa_available"] = bool(torch.sdaa.is_available())
out["device_name"] = torch.sdaa.get_device_name(0)
out["torch"] = torch.__version__
try:
    import torch_sdaa
    out["torch_sdaa"] = getattr(torch_sdaa, "__version__", None)
except Exception as e:
    out["torch_sdaa"] = repr(e)

# 2. FP64 ops
x = torch.randn(64, dtype=torch.float64, device=DEV, requires_grad=True)
for name, fn in [
    ("vmap", lambda: torch.func.vmap(lambda t: t ** 2)(x)),
    ("jacrev", lambda: torch.func.jacrev(lambda t: (t ** 2).sum())(x)),
    ("grad", lambda: torch.func.grad(lambda t: (t ** 2).sum())(x)),
    ("autograd_jvp", lambda: torch.autograd.functional.jvp(
        lambda t: (t ** 2).sum(), (x,), (torch.ones_like(x),))[1]),
    ("autograd_grad", lambda: torch.autograd.grad(
        (x ** 2).sum(), x, create_graph=True)[0]),
]:
    try:
        y = fn()
        torch.sdaa.synchronize()
        out[f"fp64_{name}"] = {"ok": True, "device": str(y.device),
                               "dtype": str(y.dtype)}
    except Exception as e:
        out[f"fp64_{name}"] = {"ok": False, "error": repr(e)[:300]}

# 3. FP32 ops
x32 = torch.randn(64, dtype=torch.float32, device=DEV, requires_grad=True)
for name, fn in [
    ("vmap", lambda: torch.func.vmap(lambda t: t ** 2)(x32)),
    ("jacrev", lambda: torch.func.jacrev(lambda t: (t ** 2).sum())(x32)),
    ("grad", lambda: torch.func.grad(lambda t: (t ** 2).sum())(x32)),
    ("autograd_jvp", lambda: torch.autograd.functional.jvp(
        lambda t: (t ** 2).sum(), (x32,), (torch.ones_like(x32),))[1]),
    ("autograd_grad", lambda: torch.autograd.grad(
        (x32 ** 2).sum(), x32, create_graph=True)[0]),
]:
    try:
        y = fn()
        torch.sdaa.synchronize()
        out[f"fp32_{name}"] = {"ok": True, "device": str(y.device),
                               "dtype": str(y.dtype)}
    except Exception as e:
        out[f"fp32_{name}"] = {"ok": False, "error": repr(e)[:300]}

# 4. vmap(jacrev) on elementwise (C02-style)
def elem(dof, nodes6, l0):
    x0, y0, x1, y1 = nodes6[0], nodes6[1], nodes6[2], nodes6[3]
    dx = (x1 - x0) + dof[3] - dof[0]
    dy = (y1 - y0) + dof[4] - dof[1]
    length = torch.sqrt(dx * dx + dy * dy)
    phi = torch.atan2(dy, dx)
    t1 = dof[2] - phi
    t2 = dof[5] - phi
    return 0.5 * 1e4 / l0 * (length - l0) ** 2 + 2.0 * 1.0 / l0 * (t1 * t1 + t2 * t2 + t1 * t2)

for dt, dname in [(torch.float64, "fp64"), (torch.float32, "fp32")]:
    q = 0.1 * torch.randn(32, 6, dtype=dt, device=DEV)
    nodes = torch.tensor([0., 0., 1., 0.], dtype=dt, device=DEV).repeat(32, 1)
    lens = torch.ones(32, dtype=dt, device=DEV)
    for name, fn in [
        ("vmap_jacrev", lambda: torch.func.vmap(torch.func.jacrev(elem))(q, nodes, lens)),
        ("vmap_jacrev_jacrev", lambda: torch.func.vmap(
            torch.func.jacrev(torch.func.jacrev(elem)))(q, nodes, lens)),
    ]:
        try:
            y = fn()
            torch.sdaa.synchronize()
            out[f"{dname}_{name}"] = {"ok": True, "device": str(y.device),
                                      "dtype": str(y.dtype), "shape": list(y.shape)}
        except Exception as e:
            out[f"{dname}_{name}"] = {"ok": False, "error": repr(e)[:300]}

with open("/out/smoke_out.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps(out, indent=2))
print("SMOKE_DONE")
