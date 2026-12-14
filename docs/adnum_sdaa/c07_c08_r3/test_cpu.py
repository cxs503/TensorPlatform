#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CPU verification of the pure-torch C07/C08 math vs the pinned source.

Run locally (CPU FP64). Confirms bit-equivalence (rel err <= 1e-12) of the
analytic/AD arms and solver convergence BEFORE any SDAA run.
"""
import sys, os, math
import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import c07_math as M7
import c08_math as M8

DEV = torch.device("cpu")
DT = torch.float64
ok = True


def rel(a, b):
    return float(torch.linalg.vector_norm(a - b) /
                 torch.linalg.vector_norm(b).clamp_min(1e-30))


def check(name, err, thr=1e-12):
    global ok
    good = (err is not None) and (err <= thr)
    ok = ok and good
    print(f"  {'PASS' if good else 'FAIL'} {name}: rel_err={err:.3e} (thr {thr:.0e})")


print("== C07 ==")
sys.path.insert(0, "/root/tp-agent/work/m32152/.srcpin_tmp/tb/adnum_wave1")
import benchmark as src7
for n in (31, 63, 127):
    for a in (1.0, 10.0):
        P = M7.c07_setup(n, a, DT, DEV)
        u = torch.randn(n, dtype=DT, device=DEV,
                        generator=torch.Generator().manual_seed(23))
        R, J, C, E, truth = src7.problem(n, a, "diffusion")
        A = J(u, False)
        rsub = torch.from_numpy(np.asarray(A.diagonal(-1), dtype=np.float64))
        rdiag = torch.from_numpy(np.asarray(A.diagonal(0), dtype=np.float64))
        rsup = torch.from_numpy(np.asarray(A.diagonal(1), dtype=np.float64))
        a1 = P["analytic_tridiag"](u)
        check(f"c07 n={n} a={a} A1_opt", max(rel(a1[0], rsub), rel(a1[1], rdiag),
                                            rel(a1[2], rsup)))
        a2 = P["fd_tridiag"](u)
        print(f"  info c07 n={n} a={a} A2(FD) rel={max(rel(a2[0],rsub),rel(a2[1],rdiag),rel(a2[2],rsup)):.3e}")
        a4 = P["vjp_tridiag"](u)
        check(f"c07 n={n} a={a} A4(VJP)", max(rel(a4[0], rsub), rel(a4[1], rdiag),
                                              rel(a4[2], rsup)))
        a5 = P["vjp_tridiag_opt"](u)
        check(f"c07 n={n} a={a} A5(opt)", max(rel(a5[0], rsub), rel(a5[1], rdiag),
                                               rel(a5[2], rsup)))
        a3 = P["jacrev_full"](u)
        # compare dense jacrev to the tridiagonal (fill a dense ref)
        Jd = torch.zeros(n, n, dtype=DT)
        Jd[torch.arange(n), torch.arange(n)] = rdiag
        Jd[torch.arange(1, n), torch.arange(n - 1)] = rsub
        Jd[torch.arange(n - 1), torch.arange(1, n)] = rsup
        check(f"c07 n={n} a={a} A3(jacrev)", rel(a3, Jd))
# solver
P = M7.c07_setup(127, 1.0, DT, DEV)
sol = M7.newton_krylov(P, torch.zeros(127, dtype=DT, device=DEV))
rel_l2 = float(torch.linalg.vector_norm(sol["u"] - P["truth"]) /
               torch.linalg.vector_norm(P["truth"]))
print(f"  c07 solver n=127: converged={sol['converged']} iters={sol['iterations']} "
      f"res={sol['residual']:.2e} rel_l2={rel_l2:.2e} (rel_l2 is O(h^2) discretization error)")
# solver correctness = converged (residual < 1e-8); rel_l2 vs continuous exact is O(h^2)
ok = ok and sol["converged"] and sol["residual"] < 1e-8

print("== C08 ==")
sys.path.insert(0, "/root/tp-agent/work/m32152/.srcpin_tmp/td_min")
from tensordg.burgers_implicit import BurgersImplicitOperator as src8
for n in (16, 32, 64):
    op = M8.C08Op(n, degree=2, dtype=DT, device=DEV)
    u = M8.c08_initial(op, DT, DEV)
    s_op = src8(n, degree=2)
    s_u = u.clone()
    mine = op.analytic_blocks(u)
    theirs = s_op._analytic(s_u)
    check(f"c08 n={n} A1_opt", rel(mine, theirs))
    a2 = op.fd_blocks(u)
    print(f"  info c08 n={n} A2(FD) rel={rel(a2, theirs):.3e}")
    a4 = op.vjp_blocks(u)
    check(f"c08 n={n} A4(VJP)", rel(a4, theirs))
    a5 = op.vjp_blocks_opt(u)
    check(f"c08 n={n} A5(opt)", rel(a5, theirs))
    a3 = op.jacrev_full(u).reshape(n * 3, n * 3)
    Jd = op.blocks_to_dense(theirs)
    check(f"c08 n={n} A3(jacrev)", rel(a3, Jd))
# solver
op = M8.C08Op(16, degree=2, dtype=DT, device=DEV)
u0 = M8.c08_initial(op, DT, DEV)
sol = M8_solve = None
sys.path.insert(0, HERE)
import importlib
import run_sdaa
importlib.reload(run_sdaa)
sol = run_sdaa.c08_solve(op, u0, 16)
print(f"  c08 solver n=16 steps=16: converged={sol['converged']} "
      f"max_res={sol['max_final_residual']:.2e} mass_drift={sol['mass_drift']:.2e}")
ok = ok and sol["converged"] and sol["mass_drift"] < 1e-10

print("ALL_OK" if ok else "SOME_FAILED")
