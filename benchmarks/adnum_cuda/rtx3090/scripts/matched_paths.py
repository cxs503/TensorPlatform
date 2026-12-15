"""Opt-in, full-path FP64 paired benchmarks. Leave legacy measurement files intact."""
import hashlib
import json
import math
import os
import platform
import random
import statistics
import sys
import time
from pathlib import Path

import torch

import adbench as ab


def arguments(ap):
    ap.add_argument("--paired-out", help="new JSONL file for the four-way FP64 run")
    args = ap.parse_args()
    if args.paired_out is None:
        return args
    if args.reps < 5 or args.dtypes != ["fp64"]:
        ap.error("paired runs require --dtypes fp64 --reps >=5")
    if args.devices not in (["cuda"], ["cpu"]):
        ap.error("choose exactly one of --devices cpu or --devices cuda")
    if args.devices == ["cuda"] and not torch.cuda.is_available():
        ap.error("CUDA requested but unavailable")
    if torch.compiler.is_compiling() or os.environ.get("TORCH_COMPILE_DISABLE") == "1":
        ap.error("compilation disabled or nested")
    for key in ("solve_steps", "rollout_steps", "cfl", "final_time"):
        v = getattr(args, key, None)
        if v is not None and (not math.isfinite(v) or v <= 0):
            ap.error(f"{key} must be finite and positive")
    args.sizes = args.asm_cells = args.action_grids = []
    target = Path(args.paired_out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.touch(exist_ok=False)
    args.out = str(target.parent)
    return args


def provenance(case, src_dir, sha12):
    root = Path(os.environ.get("ADNUM_SRC", "sources")) / src_dir
    revision = ab.source_sha(root)
    if not revision or not revision.startswith(sha12) or len(revision) != 40:
        raise RuntimeError("full source commit required")
    files = {}
    pkg = {"C08": "tensordg", "C09": "tensorfvm", "C11": "tensordg", "C13": "tensorlbm"}[case]
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] != pkg or not getattr(module, "__file__", None):
            continue
        location = Path(module.__file__).resolve()
        relative = location.relative_to(root.resolve())
        files[str(relative)] = hashlib.sha256(location.read_bytes()).hexdigest()
    if not files:
        raise RuntimeError("no pinned solver modules loaded")
    return {"source": revision, "loaded_sha256": files}


def check(output, reference, tolerance):
    err = ab.rel_err(output, reference)
    if not math.isfinite(err) or err > tolerance:
        raise ArithmeticError(f"reference mismatch {err} > {tolerance}")
    return err


def compare(args, case, src_dir, sha12, label, analytic, ad, run, reference,
            physics, *, picard=None):
    """Compile identical boundaries, never the outer integrator or just the AD arm."""
    device = args.devices[0]
    cuda = device == "cuda"
    meta = dict(case=case, size=label, dtype="fp64", device=device, reps=args.reps,
                python=platform.python_version(), torch=torch.__version__, cuda=torch.version.cuda,
                hardware=torch.cuda.get_device_name() if cuda else platform.machine(),
                threads=torch.get_num_threads(), physics=physics, argv=sys.argv[1:],
                **provenance(case, src_dir, sha12))
    names = ["A1-opt", "A1-opt-c", "A4", "A5"]
    if picard is not None:
        names.append("Picard")
    result = {k: {"samples_ms": [], "errors": [], "graphs": 0} for k in names}
    runners = {}
    rng = random.Random(1405)
    order = []

    def build(key):
        if key == "Picard":
            return picard
        fn = analytic if key.startswith("A1") else ad
        if key in ("A1-opt-c", "A5"):
            def backend(gm, inputs):
                result[key]["graphs"] += 1
                return torch._inductor.compile(gm, inputs)
            # Separate cache for each closure and size. Count actual compiler calls.
            fn = torch.compile(fn, backend=backend, fullgraph=True, dynamic=False)
        return lambda: run(fn)

    def sync():
        if cuda:
            torch.cuda.synchronize()

    def measure(key, first=False):
        info = result[key]
        if cuda:
            torch.cuda.reset_peak_memory_stats()
            allocated = torch.cuda.memory_allocated()
        sync()
        t = time.perf_counter_ns()
        if first:
            runners[key] = build(key)
        out = runners[key]()
        sync()
        elapsed = (time.perf_counter_ns() - t) / 1.e6
        if cuda:
            info["peak_increment_bytes"] = max(
                info.get("peak_increment_bytes", 0), torch.cuda.max_memory_allocated() - allocated)
        if any(t.device.type != device or t.dtype != torch.float64 for t in ab._flat_tensors(out)):
            raise ValueError("incorrect result placement or precision")
        err = check(out, reference, 1.e-10 if key == "Picard" else 1.e-9)
        info["errors"].append(err)
        if key in ("A1-opt-c", "A5") and not info["graphs"]:
            raise RuntimeError("compiler was bypassed")
        return elapsed

    # Reset once per configuration. Rewarm all arms
    # before measuring and reject any additional compilation during the timed blocks.
    torch.compiler.reset()
    for phase in range(-2, args.reps):
        keys = names.copy()
        rng.shuffle(keys)
        order.append(keys)
        for key in keys:
            info = result[key]
            if "error" in info:
                continue
            try:
                before = info["graphs"]
                ms = measure(key, phase == -2)
                if phase == -2:
                    info["first_call_ms"] = ms
                elif phase == -1:
                    info["warmup_ms"] = ms
                else:
                    if info["graphs"] != before:
                        raise RuntimeError("compiled again during timing")
                    info["samples_ms"].append(ms)
            except Exception as exc:
                info["error"] = f"{type(exc).__name__}: {exc}"[:800]
    for info in result.values():
        if len(info["samples_ms"]) == args.reps:
            info["median_ms"] = statistics.median(info["samples_ms"])
    complete = all("median_ms" in row for row in result.values())
    report = dict(meta, methods=result, order=order, status="PASS" if complete else "FAIL")
    if complete:
        report["analytic_over_ad"] = {
            mode: result[a]["median_ms"] / result[b]["median_ms"]
            for mode, a, b in (("compiled", "A1-opt-c", "A5"), ("eager", "A1-opt", "A4"))
        }
    with open(args.paired_out, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(report, allow_nan=False) + "\n")
    print(case, label, report["status"], report.get("analytic_over_ad"), flush=True)


def finish(args):
    rows = [json.loads(line) for line in Path(args.paired_out).read_text().splitlines()]
    if not rows or any(row["status"] != "PASS" for row in rows):
        raise SystemExit("incomplete four-way comparison, see JSONL")
