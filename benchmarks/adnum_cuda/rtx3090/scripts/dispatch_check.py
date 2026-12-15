"""Isolate AD dispatch failures before running the full solver suite."""
import argparse
import importlib
import json
import platform
from pathlib import Path

import torch


def diagnose(device, report):
    if device == "sdaa":
        importlib.import_module("torch_sdaa")
    if device != "cpu" and not getattr(torch, device).is_available():
        raise RuntimeError(f"requested device unavailable: {device}")
    if device == "cuda":
        report["hardware"] = torch.cuda.get_device_name()
    report["grad_enabled"] = torch.is_grad_enabled()
    report["inference_mode"] = torch.is_inference_mode_enabled()
    x = torch.linspace(.1, 1., 96, device=device, dtype=torch.float64).reshape(32, 3)
    x.requires_grad_(True)
    f = lambda z: torch.sin(z) + z.square()
    d = torch.cos(x) + 2*x
    for name, fn, ref in (
        ("scalar", lambda: torch.autograd.grad(f(x).sum(), x)[0], d),
        ("vmap_jacrev", lambda: torch.vmap(torch.func.jacrev(f))(x), torch.diag_embed(d)),
        ("vmap_jacfwd", lambda: torch.vmap(torch.func.jacfwd(f))(x), torch.diag_embed(d)),
    ):
        try:
            y = fn()
            torch.testing.assert_close(y, ref, rtol=1e-12, atol=1e-12)
            report["checks"][name] = dict(max_error=float((y-ref).detach().abs().max()))
        except Exception as exc:
            report["checks"][name] = dict(error=f"{type(exc).__name__}: {exc}"[:500])
    if not report["grad_enabled"] or report["inference_mode"] or any(
            "error" in rec for rec in report["checks"].values()):
        raise RuntimeError("AD dispatch failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", required=True, choices=("cpu", "cuda", "sdaa"))
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    info = dict(device=a.device, python=platform.python_version(), torch=torch.__version__,
                cuda=torch.version.cuda, checks={}, status="FAIL")
    with a.out.open("x") as output:
        try:
            diagnose(a.device, info)
            info["status"] = "PASS"
        except Exception as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"[:500]
            raise
        finally:
            print(json.dumps(info, indent=2, allow_nan=False), file=output)
