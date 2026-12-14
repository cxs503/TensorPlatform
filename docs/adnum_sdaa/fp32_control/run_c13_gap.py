#!/usr/bin/env python3
"""C13 ADNUM-SDAA gap fill — local operator N=262144, BOTH dtypes (m32154).

The existing C13 artifacts (c13_lbm_bfl/results.json) cover local_operator
nlinks 32..65536 for fp64 AND fp32; the 262144 tier is missing in BOTH
dtypes (verified 2026-12-14). This driver runs exactly that missing tier,
both dtypes, on a real SDAA card, with the identical code path, geometry,
field construction and timing discipline as sdaa_c13_driver.py phase_local
(warmup 3 + 10 synchronized samples, torch.sdaa.synchronize() bracket).

Row format matches the existing local_operator rows exactly so the output
can be appended to results.json without schema change.

Outputs: /out/results_gap.json, /out/timings_gap.csv, /out/device_info_gap.txt
"""
import json
import os
import platform
import sys
import time
import traceback

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import torch_sdaa  # noqa: F401  registers SDAA privateuse1 backend
except Exception:  # noqa: BLE001
    pass
from bfl_sdaa import BFL, BFOptimized  # noqa: E402

OUT = os.environ.get('C13_OUT', '/out')
os.makedirs(OUT, exist_ok=True)
NLINKS = 262144
DTYPES = ((torch.float64, 'fp64'), (torch.float32, 'fp32'))
WARMUP, REPS = 3, 10  # identical to sdaa_c13_driver.timeit defaults


def stat(samples):
    a = np.asarray(samples, dtype=float)
    return dict(n=int(a.size), median=float(np.median(a)), mean=float(a.mean()),
                std=float(a.std(ddof=0)), p10=float(np.percentile(a, 10)),
                p50=float(np.percentile(a, 50)), p90=float(np.percentile(a, 90)),
                raw=[float(x) for x in a])


def pick_device():
    for cand in ('sdaa',):
        mod = getattr(torch, cand, None)
        if mod is None or not bool(mod.is_available()):
            continue
        t = torch.tensor([1.0, 2.0], device=cand)
        r = float((t * t).sum())
        mod.synchronize()
        if r == 5.0:
            return cand
    raise SystemExit('NO_SDAA_DEVICE')


DEV = pick_device()


def sync():
    getattr(torch, DEV).synchronize()


def mem_reset():
    getattr(torch, DEV).reset_peak_memory_stats()


def mem_peak_mb():
    try:
        return float(getattr(torch, DEV).max_memory_allocated()) / 1e6
    except Exception:  # noqa: BLE001
        return None


def timeit(fn, warmup=WARMUP, reps=REPS):
    for _ in range(warmup):
        fn()
    sync()
    samples = []
    out = None
    for _ in range(reps):
        sync()
        t0 = time.perf_counter()
        out = fn()
        sync()
        samples.append((time.perf_counter() - t0) * 1e3)
    return samples, out


def rel(a, b):
    return float((a - b).norm() / b.norm().clamp_min(1e-30))


def wall_geometry(nlinks, dtype, dev):
    ny = nlinks // 2
    nx = 8
    c = 4
    x = torch.arange(nx, dtype=dtype, device=dev)
    s = ((c - 0.3) - x)[None, :].expand(ny, nx).contiguous()
    solid = s < 0
    return s, solid


def local_fields(op, dtype, dev, seed=42):
    g = torch.Generator(device='cpu').manual_seed(seed)
    a = torch.randn(9, *op.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    b = torch.randn(9, *op.shape, dtype=dtype, device='cpu', generator=g).to(dev)
    b = b + 1.0
    s = torch.full(op.shape, 1.0, dtype=dtype, device=dev)
    s[op.solid] = -1.0
    w = torch.randn(*op.shape, 2, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
    d = tuple(torch.randn(x.shape, dtype=dtype, device='cpu', generator=g).to(dev) * 0.01
              for x in (a, b, s, w))
    return a, b, s, w, d


def link_val(op, a, b, s, w):
    sf, ss, raw, bad, q, alpha, fi, fd, fs, wall = op._terms(a, b, s, w)
    return (-1 + alpha * (.5 + q)) * fi + (1 - .5 * alpha) * fd + (1 - alpha * q) * fs - alpha * wall


def run_one(nlinks, dtype, dtag):
    dev = DEV
    row = {'nlinks': nlinks, 'dtype': dtag, 'arms': {}}
    s, solid = wall_geometry(nlinks, dtype, dev)
    op = BFL(solid)
    opo = BFOptimized(solid)
    a, b, s2, w, d = local_fields(op, dtype, dev)
    args = (a, b, s, w)
    dref = op.action(*args, *d, backend='analytic').flatten()[op.target]

    def a0():
        return link_val(op, *args)

    def a1o():
        return op.action(*args, *d, backend='analytic').flatten()[op.target]

    def a1p():
        return opo.action(*args, *d, backend='analytic').flatten()[opo.target]

    def a2():
        return op.action(*args, *d, backend='fd', fd_step=1e-6).flatten()[op.target]

    def a3():
        return op.action(*args, *d, backend='ad').flatten()[op.target]

    def a5():
        return opo.action(*args, *d, backend='ad').flatten()[opo.target]

    arms = {'A0': a0, 'A1-orig': a1o, 'A1-opt': a1p, 'A2': a2, 'A3': a3, 'A5': a5}

    def single(sf, ss, fi, fd, fs, wall, behind):
        q = sf / (sf - ss)
        bad = (q < .5) & ~(behind > 0.5)
        q = torch.where(bad, .5, q).clamp(.05, .95)
        alpha = torch.where(q <= .5, torch.full_like(q, 2.0), 1.0 / q.clamp_min(.5))
        return (-1 + alpha * (.5 + q)) * fi + (1 - .5 * alpha) * fd + (1 - alpha * q) * fs - alpha * wall

    try:
        sf, ss, raw, bad, q, alpha, fi, fd, fs, wall = op._terms(*args)
        behind = op.behind.to(dtype)
        Wt = torch.tensor([4/9, 1/9, 1/9, 1/9, 1/9, 1/36, 1/36, 1/36, 1/36],
                          device=dev)
        Ct = torch.tensor([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1],
                           [1, 1], [-1, 1], [-1, -1], [1, -1]], device=dev)
        idx_i = op.i * op.size + op.x
        idx_d = op.d * op.size + op.x
        dwall = (3 * Wt[op.i] * (d[3].reshape(-1, 2)[op.x] * Ct[op.i]).sum(-1))
        batch = (sf, ss, fi, fd, fs, wall, behind)
        dirs = (d[2].flatten()[op.x], d[2].flatten()[op.y],
                d[1].flatten()[idx_i], d[1].flatten()[idx_d],
                d[0].flatten()[idx_i], dwall, torch.zeros_like(behind))
        vm = torch.vmap(single)
        arms['A4'] = lambda: torch.func.jvp(vm, batch, dirs)[1]
    except Exception as e:  # noqa: BLE001
        row['A4_error'] = repr(e)

    for name, fn in arms.items():
        try:
            mem_reset()
            samples, out = timeit(fn)
            peak = mem_peak_mb()
            err = rel(out, dref) if name != 'A0' else None
            row['arms'][name] = dict(stat=stat(samples), peak_mem_mb=peak,
                                     err_vs_analytic=err)
            print(f'local N={nlinks} {dtag} {name}: '
                  f'median={stat(samples)["median"]:.4f}ms err={err}', flush=True)
        except Exception as e:  # noqa: BLE001
            row['arms'][name] = dict(status='BLOCKED', error=repr(e))
            print(f'local N={nlinks} {dtag} {name}: BLOCKED {e!r}', flush=True)
    return row


def main():
    info = dict(torch=torch.__version__,
                torch_sdaa=getattr(torch_sdaa, '__version__', None),
                sdaa_available=bool(torch.sdaa.is_available()),
                device=DEV, python=platform.python_version(),
                machine=platform.machine(),
                note='C13 gap fill: local operator N=262144, both dtypes',
                warmup=WARMUP, reps=REPS)
    try:
        info['device_name'] = torch.sdaa.get_device_name(0)
    except Exception as e:  # noqa: BLE001
        info['device_name'] = f'unavailable: {e!r}'
    open(os.path.join(OUT, 'device_info_gap.txt'), 'w').write(
        json.dumps(info, indent=2))
    print('device_info: ' + json.dumps(info), flush=True)

    rows = []
    TIMINGS = []
    for dtype, dtag in DTYPES:
        try:
            row = run_one(NLINKS, dtype, dtag)
            rows.append(row)
        except Exception as e:  # noqa: BLE001
            rows.append({'nlinks': NLINKS, 'dtype': dtag, 'status': 'BLOCKED',
                         'error': repr(e),
                         'tb': traceback.format_exc()[-1500:]})
            print(f'local N={NLINKS} {dtag} BLOCKED {e!r}', flush=True)
        for r in rows:
            for name, arm in r.get('arms', {}).items():
                if 'stat' in arm:
                    TIMINGS.append(['local', 'a', f'N{NLINKS}', name, dtag,
                                    'ms_median', arm['stat']['median']])
        with open(os.path.join(OUT, 'results_gap.json'), 'w') as f:
            json.dump({'schema': 'adnum-c13-sdaa/gap/1', 'nlinks': NLINKS,
                       'device': DEV, 'rows': rows, 'complete': True},
                      f, indent=1, default=float)
        with open(os.path.join(OUT, 'timings_gap.csv'), 'w') as f:
            f.write('phase,part,config,arm,dtype,metric,unit,value\n')
            for r in TIMINGS:
                f.write(','.join(str(x) for x in r) + '\n')
    print('C13_GAP_DONE', flush=True)


if __name__ == '__main__':
    main()
