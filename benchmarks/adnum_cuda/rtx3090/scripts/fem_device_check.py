"""C03-C06 device checks for the pinned ADNUM campaign, one checkout per process.

Run in a fresh process for each case. Build original CPU references first,
transfer only tensors used by device kernels. Never set a global default device.
"""
import argparse
import hashlib
import importlib
import inspect
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import torch

import adbench as ab


def resolve(case, root):
    # Import only the expected source; a stale package in /work must not win.
    spec = json.loads(Path(__file__).with_name("fem_pins.json").read_text())[case]
    directory = root / ("TensorFEM-" + spec["commit"][:12])
    if ab.source_sha(directory) != spec["commit"]:
        raise ValueError("TensorFEM commit mismatch")
    src = (directory / "src").resolve()
    for name, expected in spec["modules"].items():
        path = src / "tensorfem" / (name + ".py")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"TensorFEM content mismatch: {name}")
    sys.path.insert(0, str(src))
    for name in spec["modules"]:
        module = importlib.import_module("tensorfem." + name)
        if Path(module.__file__).resolve() != src / "tensorfem" / (name + ".py"):
            raise ImportError(f"wrong module origin: {name}")
    return spec


def c03(n, dev):
    from run_c03 import make_bar
    from tensorfem.finite_strain_elasticity import FiniteStrainTet4Model, assemble_finite_tet4

    def bar(device):
        model, _, u, _ = make_bar(n, 1.2, torch.float64, device, FiniteStrainTet4Model)

        def assemble(backend):
            return assemble_finite_tet4(model, u, derivative_backend=backend)[:2]
        return assemble

    reference = bar(torch.device("cpu"))("analytic")
    assemble = bar(dev)
    return reference, {
        mode: lambda mode=mode: assemble(mode)
        for mode in ("analytic", "legacy", "ad_batch")
    }, {"scope": "TET4 assembled internal force and stiffness", "elements": 6*n}


def c04(n, dev):
    from tensorfem.j2_plane_stress import J2PlaneStressMaterial, MembraneState, plane_stress_return

    signature = inspect.signature(plane_stress_return)
    if "derivative_backend" not in signature.parameters:
        raise ValueError(f"stale plane_stress_return signature {signature}")
    mat = J2PlaneStressMaterial(210000., .3, 250., 2000.)
    # Alternate elastic and plastic states with a shear component, away from yield.
    e = torch.tensor([[.0002, -.0001, .0001], [.008, -.001, .002]], dtype=torch.float64)
    e = e.repeat(n//2, 1)

    def pair(device):
        state = MembraneState.virgin(n, dtype=e.dtype, device=device)
        strain = e.to(device)

        def call(mode):
            s, _, _, t, info = plane_stress_return(mat, strain, state, derivative_backend=mode)
            if info["sigma_zz_max_abs"] > 1e-11 * mat.yield_stress:
                raise ArithmeticError("plane stress did not converge")
            return s, t
        return {m: lambda m=m: call(m) for m in ("analytic", "ad")}

    ref = pair(torch.device("cpu"))["analytic"]()
    return ref, pair(dev), dict(scope="material stress and tangent", signature=str(signature))


def c05(n, dev):
    import run_c05 as original
    from tensorfem.shallow_shell_postbuckling import ShallowShellStrip

    model = ShallowShellStrip(n, curvature=.1)
    crit, mode = model.continuous_critical()
    q = torch.zeros(len(model.free), dtype=torch.float64)
    for factor in original.FACTORS:
        short = factor * crit * model.length / model.A
        if factor == 1.2:
            amp = 2 * math.sqrt(short/model.length-crit/model.A) * model.length / (mode*math.pi)
            q = model.sine(mode, 1.25 * amp)
        q, _ = model.solve(short, q)
    ops = original._make_strip_ops(model)
    tangent = torch.func.jacrev(ops["force_single"])

    def run(fn):
        return original._solve_path_device(model, ops, fn, torch.float64, dev)
    return q, {"analytic": lambda: run(ops["tangent_single_opt"]), "ad": lambda: run(tangent)}, {
        "scope": "eight-step shell path, final DOFs", "critical": model.critical(),
        "continuous_critical": crit, "mode": mode,
    }


def c06(n, dev):
    import numpy as np
    import run_c06 as original
    from tensorfem.phase_field_fracture import PhaseFieldProblem, structured_quad_mesh
    from tensorfem.phase_field_tangent import element_jacobian, element_response

    nodes, conn = structured_quad_mesh(0, 1, 0, 1, n, n)
    prob = PhaseFieldProblem(nodes, conn, 1000., .3, .001, .1,
                             void_elements=np.arange(0, len(conn), 7))
    xy = torch.from_numpy(nodes[conn])
    sign = torch.where(torch.arange(len(conn))[:, None] % 2 == 0, 1., -1.)
    u = torch.stack((sign*.01*xy[..., 0]+.01*xy[..., 1], sign*.01*xy[..., 1]), -1)
    q = torch.cat((u.flatten(1), xy.new_full((len(conn), 4), .2)), -1)
    strain = torch.einsum("mgij,mj->mgi", prob._b, q[:, :8])
    hist = prob.split(strain)[0] * q.new_tensor([.25, 2., .25, 2.])
    host = (q, hist, prob._b, prob._n, prob._dndx, prob._wdet, prob._keep)
    args = tuple(x.to(dev) for x in host)
    analytic = original._make_analytic_ops(prob)[0]

    def ad(inputs):
        return element_response(prob, *inputs)[0], element_jacobian(prob, *inputs)

    # Cross-check the independent analytic implementation against TensorFEM AD.
    ref = analytic(*host)
    if not ab.rel_err(ad(host), ref) <= 1e-9:
        raise ArithmeticError("host tangent mismatch")
    return ref, {"analytic": lambda: analytic(*args), "ad": lambda: ad(args)}, {
        "scope": "element residual and tangent only, no host sparse assembly",
        "elements": len(conn), "void_elements": len(conn[::7]),
    }


def benchmark(case, n, device):
    ref, methods, meta = {"C03": c03, "C04": c04, "C05": c05, "C06": c06}[case](n, device)
    record = {"size": n, "methods": {}, **meta}
    sync = (lambda: None) if device.type == "cpu" else getattr(torch, device.type).synchronize
    rng = random.Random(1405)
    order = list(methods)
    for trial in range(-1, 5):
        rng.shuffle(order)
        for key in order:
            sync()
            t = time.perf_counter_ns()
            result = methods[key]()
            sync()
            ms = (time.perf_counter_ns()-t)/1e6
            if any(x.device.type != device.type or x.dtype != torch.float64
                   for x in ab._flat_tensors(result)):
                raise ValueError("incorrect result device or dtype")
            err = ab.rel_err(result, ref)
            if not math.isfinite(err) or err > 1e-9:
                raise ArithmeticError(f"{key} mismatch {err}")
            m = record["methods"].setdefault(key, {"errors": [], "samples_ms": []})
            m["errors"].append(err)
            if trial >= 0:
                m["samples_ms"].append(ms)
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", choices=("C03", "C04", "C05", "C06"))
    ap.add_argument("--device", required=True, choices=("cpu", "cuda", "sdaa"))
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    report = dict(case=args.case, device=args.device, torch=torch.__version__,
                  status="FAIL", results=[], dtype="fp64")
    sizes = {"C03": [4, 16], "C04": [32, 256, 2048], "C05": [8, 16, 32], "C06": [4, 8, 16]}
    with args.out.open("x") as stream:
        try:
            if args.device == "sdaa":
                importlib.import_module("torch_sdaa")
            if args.device != "cpu" and not getattr(torch, args.device).is_available():
                raise RuntimeError(f"requested device unavailable: {args.device}")
            report["pin"] = resolve(args.case, Path(os.getenv("ADNUM_SRC", "sources")))
            report["inference_mode"] = torch.is_inference_mode_enabled()
            report["grad_enabled"] = torch.is_grad_enabled()
            if report["inference_mode"] or not report["grad_enabled"]:
                raise RuntimeError("AD diagnostic requires normal autograd dispatch")
            if args.device == "cuda":
                report["hardware"] = torch.cuda.get_device_name()
                report["cuda"] = torch.version.cuda
            for n in sizes[args.case]:
                row = benchmark(args.case, n, torch.device(args.device))
                report["results"].append(row)
            report["status"] = "PASS"
        except Exception as exc:
            report["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
