# ADNUM-SDAA-B2 C09 - FVM incompressible NS, periodic MAC Newton-GMRES, matrix-free JVP

Machine-generated summary (zero hand-copy). Source data: results.json / timings.csv / optimization_before_after.json in this directory; raw logs under runs/.

## 摘要 / Summary

- **cpu_fp64**: PASS/TIMED=289, FAIL=0, NOT_RUN=7 (status=DONE)
- **cpu_fp32**: PASS/TIMED=68, FAIL=0, NOT_RUN=20 (status=DONE)
- **sdaa_fp64**: PASS/TIMED=102, FAIL=0, NOT_RUN=6 (status=DONE)
- **sdaa_fp32**: PASS/TIMED=24, FAIL=10, NOT_RUN=19 (status=DONE)

## 1. 案例 / Case

Fixed pinned source checkout (read-only git archive); six-way algorithm comparison A0/A1-orig/A1-opt/A2/A3/A4/A5 per the unified ADNUM-SDAA spec. FP64 is the acceptance mainline; FP32 is a separate control group (never substitutes FP64).

## 2. 计时纪律 / Timing discipline

10 independent samples per configuration (>=7 required), torch.sdaa.synchronize() before/after each sample on SDAA; median/mean/std/P10/P50/P90 + raw samples in timings.csv. Metrics: AD time ratio = T_AD/T_A1-opt; AD speedup = T_A1-opt/T_AD. The 3x target applies ONLY to first-order forward+backward of a scalar objective; it is NOT applied to Jacobian/JVP workloads (documented, not misused).

## 3. 结果 / Results (median seconds)

### cpu_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 4 | A0 | 0.00815 | None | PASS |
| op | 4 | A1-orig | 0.00556 | None | PASS |
| op | 4 | A1-opt | 0.00350 | 3.139623749521309e-18 | PASS |
| op | 4 | A2 | 0.00837 | 4.116799251161518e-14 | PASS |
| op | 4 | A3 | 0.01904 | 8.47835544927221e-18 | PASS |
| op | 4 | A5 | 0.01321 | 3.139623749521309e-18 | PASS |
| op | 8 | A0 | 0.00895 | None | PASS |
| op | 8 | A1-orig | 0.01478 | None | PASS |
| op | 8 | A1-opt | 0.01444 | 2.1311310062159293e-17 | PASS |
| op | 8 | A2 | 0.00918 | 1.0266733130112688e-13 | PASS |
| op | 8 | A3 | 0.02057 | 2.1848096414146936e-17 | PASS |
| op | 8 | A5 | 0.01512 | 2.1311310062159293e-17 | PASS |
| op | 12 | A0 | 0.01085 | None | PASS |
| op | 12 | A1-orig | 0.00743 | None | PASS |
| op | 12 | A1-opt | 0.00852 | 3.473301434979317e-17 | PASS |
| op | 12 | A2 | 0.01119 | 1.6852487035498854e-13 | PASS |
| op | 12 | A3 | 0.02645 | 3.32355361388133e-17 | PASS |
| op | 12 | A5 | 0.02425 | 3.473301434979317e-17 | PASS |
| op | 16 | A0 | 0.01833 | None | PASS |
| op | 16 | A1-orig | 0.01218 | None | PASS |
| op | 16 | A1-opt | 0.03795 | 4.988876528622441e-17 | PASS |
| op | 16 | A2 | 0.01958 | 3.495263782338981e-13 | PASS |
| op | 16 | A3 | 0.13673 | 4.5343975416107697e-17 | PASS |
| op | 16 | A5 | 0.17864 | 4.988876528622441e-17 | PASS |
| op | 24 | A0 | 0.05723 | None | PASS |
| op | 24 | A1-orig | 0.04835 | None | PASS |
| op | 24 | A1-opt | 0.07469 | 7.57780440255487e-17 | PASS |
| op | 24 | A2 | 0.07296 | 7.154451765091574e-13 | PASS |
| op | 24 | A3 | 0.39707 | 7.16444017373389e-17 | PASS |
| op | 24 | A5 | 0.48445 | 7.57780440255487e-17 | PASS |
| op | 32 | A0 | 0.08807 | None | PASS |
| op | 32 | A1-orig | 0.07222 | None | PASS |
| op | 32 | A1-opt | 0.10796 | 1.1031679051391055e-16 | PASS |
| op | 32 | A2 | 0.11901 | 1.1626587669765156e-12 | PASS |
| op | 32 | A3 | 0.49330 | 1.0160521086546364e-16 | PASS |
| op | 32 | A5 | 0.54868 | 1.1031679051391055e-16 | PASS |
| solver | 4 | A0 | 0.12941 | None | TIMED |
| solver | 4 | A1-orig | 0.33811 | None | TIMED |
| solver | 4 | A1-opt | 0.25623 | None | TIMED |
| solver | 4 | A2 | 0.44601 | None | TIMED |
| solver | 4 | A3 | 0.95645 | None | TIMED |
| solver | 4 | A5 | 0.71674 | None | TIMED |
| solver | 8 | A0 | 0.16358 | None | TIMED |
| solver | 8 | A1-orig | 0.37869 | None | TIMED |
| solver | 8 | A1-opt | 0.29779 | None | TIMED |
| solver | 8 | A2 | 0.51484 | None | TIMED |
| solver | 8 | A3 | 1.09007 | None | TIMED |
| solver | 12 | A0 | 0.21917 | None | TIMED |
| solver | 12 | A1-orig | 0.48738 | None | TIMED |
| solver | 12 | A1-opt | 0.47328 | None | TIMED |
| solver | 12 | A2 | 0.63522 | None | TIMED |
| solver | 12 | A3 | 1.36340 | None | TIMED |
| solver | 12 | A5 | 1.27553 | None | TIMED |
| solver | 16 | A0 | 0.41855 | None | TIMED |
| solver | 16 | A1-orig | 1.00539 | None | TIMED |
| solver | 16 | A1-opt | 2.40741 | None | TIMED |
| solver | 16 | A2 | 1.40230 | None | TIMED |
| solver | 16 | A3 | 2.46197 | None | TIMED |
| solver | 16 | A5 | 2.09610 | None | TIMED |
| op | 4 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 8 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 12 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 16 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 24 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 32 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A0 | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-orig | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A1-opt | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A2 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A3 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 4 | A5 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A0 | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-orig | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A1-opt | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A2 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A3 | - | - | PASS () |
| solver | 8 | A5 | - | - | NOT_RUN (resume skip) |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A0 | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-orig | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A1-opt | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A2 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A3 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |
| solver | 16 | A5 | - | - | PASS () |

### cpu_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 4 | A0 | 0.00880 | None | PASS |
| op | 4 | A1-opt | 0.00403 | None | PASS |
| op | 4 | A3 | 0.02188 | 3.2103878705653765e-10 | PASS |
| op | 4 | A5 | 0.01468 | 3.210387870928355e-10 | PASS |
| op | 8 | A0 | 0.01002 | None | PASS |
| op | 8 | A1-opt | 0.00449 | None | PASS |
| op | 8 | A3 | 0.02384 | 9.990381822704617e-10 | PASS |
| op | 8 | A5 | 0.01762 | 9.990381844090735e-10 | PASS |
| op | 12 | A0 | 0.01255 | None | PASS |
| op | 12 | A1-opt | 0.00841 | None | PASS |
| op | 12 | A3 | 0.03781 | 9.373124389606745e-10 | PASS |
| op | 12 | A5 | 0.03160 | 9.373124382993907e-10 | PASS |
| op | 16 | A0 | 0.02570 | None | PASS |
| op | 16 | A1-opt | 0.07911 | None | PASS |
| op | 16 | A3 | 0.25550 | 3.661234503028794e-09 | PASS |
| op | 16 | A5 | 0.32176 | 3.6612345052905566e-09 | PASS |
| op | 24 | A0 | 0.09287 | None | PASS |
| op | 24 | A1-opt | 0.16255 | None | PASS |
| op | 24 | A3 | 0.76142 | 3.141040783971133e-09 | PASS |
| op | 24 | A5 | 0.96825 | 3.141040784163401e-09 | PASS |
| op | 32 | A0 | 0.12528 | None | PASS |
| op | 32 | A1-opt | 0.18773 | None | PASS |
| op | 32 | A3 | 0.86664 | 1.3036853582407194e-08 | PASS |
| op | 32 | A5 | 0.97660 | 1.3036853588732537e-08 | PASS |
| solver | 12 | A0 | 0.20372 | None | TIMED |
| solver | 12 | A1-opt | 0.47091 | None | TIMED |
| solver | 12 | A3 | 1.31864 | None | TIMED |
| solver | 12 | A5 | 1.24870 | None | TIMED |
| op | 4 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 4 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 4 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 8 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 8 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 8 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 12 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 12 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 12 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 16 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 16 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 16 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 24 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 24 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 24 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 32 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 32 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 32 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A1-orig | - | - | NOT_RUN (source _check enforces FP64) |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A2 | - | - | NOT_RUN (source _check enforces FP64) |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |

### sdaa_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 4 | A0 | 0.03445 | None | PASS |
| op | 4 | A1-orig | 0.02515 | None | PASS |
| op | 4 | A1-opt | 0.01412 | 1.6236495556301965e-18 | PASS |
| op | 4 | A2 | 0.03505 | 4.1167992511615177e-14 | PASS |
| op | 4 | A3 | 0.07088 | 8.478355449272209e-18 | PASS |
| op | 4 | A5 | 0.04548 | 1.6236495556301965e-18 | PASS |
| op | 8 | A0 | 0.03410 | None | PASS |
| op | 8 | A1-orig | 0.02359 | None | PASS |
| op | 8 | A1-opt | 0.01298 | 2.376152712158359e-17 | PASS |
| op | 8 | A2 | 0.03547 | 1.0266688743876554e-13 | PASS |
| op | 8 | A3 | 0.07092 | 2.1930304795241295e-17 | PASS |
| op | 8 | A5 | 0.04544 | 2.376152712158359e-17 | PASS |
| op | 12 | A0 | 0.03582 | None | PASS |
| op | 12 | A1-orig | 0.02122 | None | PASS |
| op | 12 | A1-opt | 0.01132 | 3.350500488618279e-17 | PASS |
| op | 12 | A2 | 0.03665 | 1.6852509401288507e-13 | PASS |
| op | 12 | A3 | 0.07293 | 3.360469325820393e-17 | PASS |
| op | 12 | A5 | 0.04689 | 3.350500488618279e-17 | PASS |
| op | 16 | A0 | 0.03889 | None | PASS |
| op | 16 | A1-orig | 0.02542 | None | PASS |
| op | 16 | A1-opt | 0.01372 | 4.849638305126372e-17 | PASS |
| op | 16 | A2 | 0.03880 | 3.49526469548255e-13 | PASS |
| op | 16 | A3 | 0.07276 | 4.5258549635326654e-17 | PASS |
| op | 16 | A5 | 0.05465 | 4.849638305126372e-17 | PASS |
| op | 24 | A0 | 0.04515 | None | PASS |
| op | 24 | A1-orig | 0.03024 | None | PASS |
| op | 24 | A1-opt | 0.01527 | 7.539904244969734e-17 | PASS |
| op | 24 | A2 | 0.04641 | 7.154455051111555e-13 | PASS |
| op | 24 | A3 | 0.08584 | 7.105798541793283e-17 | PASS |
| op | 24 | A5 | 0.05753 | 7.539904244969734e-17 | PASS |
| op | 32 | A0 | 0.06090 | None | PASS |
| op | 32 | A1-orig | 0.04038 | None | PASS |
| op | 32 | A1-opt | 0.01907 | 1.1042174743557328e-16 | PASS |
| op | 32 | A2 | 0.06150 | 1.1626587890753476e-12 | PASS |
| op | 32 | A3 | 0.08958 | 1.0129759555130224e-16 | PASS |
| op | 32 | A5 | 0.06482 | 1.1042174743557328e-16 | PASS |
| solver | 12 | A0 | 0.70028 | None | TIMED |
| solver | 12 | A1-orig | 1.47478 | None | TIMED |
| solver | 12 | A1-opt | 1.01904 | None | TIMED |
| solver | 12 | A2 | 1.92941 | None | TIMED |
| solver | 12 | A3 | 3.30638 | None | TIMED |
| solver | 12 | A5 | 2.90296 | None | TIMED |
| op | 4 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 8 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 12 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 16 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 24 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| op | 32 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform ) |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-orig | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A1-opt | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |

### sdaa_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 4 | A0 | 0.03818 | None | PASS |
| op | 4 | A1-opt | 0.01169 | None | PASS |
| op | 4 | A3 | 0.07714 | 1.2841394614326873e-08 | PASS |
| op | 4 | A5 | 0.05172 | 0.0 | PASS |
| op | 8 | A0 | 0.03946 | None | PASS |
| op | 8 | A1-opt | 0.01368 | None | PASS |
| op | 8 | A3 | 0.08634 | 1.2859227460637612e-08 | PASS |
| op | 8 | A5 | 0.04851 | 0.0 | PASS |
| op | 12 | A0 | 0.03832 | None | PASS |
| op | 12 | A1-opt | 0.01195 | None | PASS |
| op | 12 | A3 | 0.07858 | 1.9910396886757553e-08 | PASS |
| op | 12 | A5 | 0.04837 | 0.0 | PASS |
| op | 16 | A0 | 0.03966 | None | PASS |
| op | 16 | A1-opt | 0.01281 | None | PASS |
| op | 16 | A3 | 0.08565 | 2.5011633653093668e-08 | PASS |
| op | 16 | A5 | 0.05326 | 0.0 | PASS |
| op | 24 | A0 | 0.04315 | None | PASS |
| op | 24 | A1-opt | 0.01477 | None | PASS |
| op | 24 | A3 | 0.08493 | 4.03736741816374e-08 | PASS |
| op | 24 | A5 | 0.05301 | 0.0 | PASS |
| op | 32 | A0 | 0.05615 | None | PASS |
| op | 32 | A1-opt | 0.01827 | None | PASS |
| op | 32 | A3 | 0.09547 | 5.820834303449374e-08 | PASS |
| op | 32 | A5 | 0.05265 | 0.0 | PASS |
| op | 4 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 4 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 4 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 8 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 8 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 8 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 12 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 12 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 12 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 16 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 16 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 16 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 24 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 24 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 24 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| op | 32 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 32 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C09 is FP64-only by design)) |
| op | 32 | A4 | - | - | NOT_RUN (vmap-of-jvp nesting unsupported (see fp64 A4)) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A0 | - | - | FAIL (initial face velocity must be divergence-free) |
| solver | 4 | A1-orig | - | - | NOT_RUN (source _check enforces FP64) |

## 4. 优化前后 / Before-after optimization

| group | level | size | pair | before_s | after_s | speedup | math_eq_rel_err |
|---|---|---|---|---|---|---|---|
| cpu_fp64 | op | 4 | A5_vs_A3 | 0.01904 | 0.01321 | 1.441 | 8.52650095526864e-18 |
| cpu_fp64 | op | 4 | A1opt_vs_A1orig | 0.00556 | 0.00350 | 1.590 | 3.139623749521309e-18 |
| cpu_fp64 | op | 8 | A5_vs_A3 | 0.02057 | 0.01512 | 1.361 | 2.6130554917922666e-17 |
| cpu_fp64 | op | 8 | A1opt_vs_A1orig | 0.01478 | 0.01444 | 1.024 | 2.1311310062159293e-17 |
| cpu_fp64 | op | 12 | A5_vs_A3 | 0.02645 | 0.02425 | 1.091 | 3.3658035493909995e-17 |
| cpu_fp64 | op | 12 | A1opt_vs_A1orig | 0.00743 | 0.00852 | 0.872 | 3.473301434979317e-17 |
| cpu_fp64 | op | 16 | A5_vs_A3 | 0.13673 | 0.17864 | 0.765 | 4.8611338248409494e-17 |
| cpu_fp64 | op | 16 | A1opt_vs_A1orig | 0.01218 | 0.03795 | 0.321 | 4.988876528622441e-17 |
| cpu_fp64 | op | 24 | A5_vs_A3 | 0.39707 | 0.48445 | 0.820 | 7.555877053744232e-17 |
| cpu_fp64 | op | 24 | A1opt_vs_A1orig | 0.04835 | 0.07469 | 0.647 | 7.57780440255487e-17 |
| cpu_fp64 | op | 32 | A5_vs_A3 | 0.49330 | 0.54868 | 0.899 | 1.1037771731716753e-16 |
| cpu_fp64 | op | 32 | A1opt_vs_A1orig | 0.07222 | 0.10796 | 0.669 | 1.1031679051391055e-16 |
| cpu_fp64 | solver | 4 | A5_vs_A3 | 0.95645 | 0.71674 | 1.334 | 8.52650095526864e-18 |
| cpu_fp64 | solver | 4 | A1opt_vs_A1orig | 0.33811 | 0.25623 | 1.320 | 3.139623749521309e-18 |
| cpu_fp64 | solver | 8 | A1opt_vs_A1orig | 0.37869 | 0.29779 | 1.272 | 2.1311310062159293e-17 |
| cpu_fp64 | solver | 12 | A5_vs_A3 | 1.36340 | 1.27553 | 1.069 | 3.3658035493909995e-17 |
| cpu_fp64 | solver | 12 | A1opt_vs_A1orig | 0.48738 | 0.47328 | 1.030 | 3.473301434979317e-17 |
| cpu_fp64 | solver | 16 | A5_vs_A3 | 2.46197 | 2.09610 | 1.175 | 4.8611338248409494e-17 |
| cpu_fp64 | solver | 16 | A1opt_vs_A1orig | 1.00539 | 2.40741 | 0.418 | 4.988876528622441e-17 |
| cpu_fp32 | op | 4 | A5_vs_A3 | 0.02188 | 0.01468 | 1.490 | None |
| cpu_fp32 | op | 8 | A5_vs_A3 | 0.02384 | 0.01762 | 1.353 | None |
| cpu_fp32 | op | 12 | A5_vs_A3 | 0.03781 | 0.03160 | 1.197 | None |
| cpu_fp32 | op | 16 | A5_vs_A3 | 0.25550 | 0.32176 | 0.794 | None |
| cpu_fp32 | op | 24 | A5_vs_A3 | 0.76142 | 0.96825 | 0.786 | None |
| cpu_fp32 | op | 32 | A5_vs_A3 | 0.86664 | 0.97660 | 0.887 | None |
| cpu_fp32 | solver | 12 | A5_vs_A3 | 1.31864 | 1.24870 | 1.056 | None |
| sdaa_fp64 | op | 4 | A5_vs_A3 | 0.07088 | 0.04548 | 1.558 | 8.600117903891e-18 |
| sdaa_fp64 | op | 4 | A1opt_vs_A1orig | 0.02515 | 0.01412 | 1.781 | 1.6236495556301965e-18 |
| sdaa_fp64 | op | 8 | A5_vs_A3 | 0.07092 | 0.04544 | 1.561 | 2.8204358896946956e-17 |
| sdaa_fp64 | op | 8 | A1opt_vs_A1orig | 0.02359 | 0.01298 | 1.817 | 2.376152712158359e-17 |
| sdaa_fp64 | op | 12 | A5_vs_A3 | 0.07293 | 0.04689 | 1.556 | 3.23618069772353e-17 |
| sdaa_fp64 | op | 12 | A1opt_vs_A1orig | 0.02122 | 0.01132 | 1.875 | 3.350500488618279e-17 |
| sdaa_fp64 | op | 16 | A5_vs_A3 | 0.07276 | 0.05465 | 1.331 | 4.943243521472415e-17 |
| sdaa_fp64 | op | 16 | A1opt_vs_A1orig | 0.02542 | 0.01372 | 1.852 | 4.849638305126372e-17 |
| sdaa_fp64 | op | 24 | A5_vs_A3 | 0.08584 | 0.05753 | 1.492 | 7.452849059341147e-17 |
| sdaa_fp64 | op | 24 | A1opt_vs_A1orig | 0.03024 | 0.01527 | 1.980 | 7.539904244969734e-17 |
| sdaa_fp64 | op | 32 | A5_vs_A3 | 0.08958 | 0.06482 | 1.382 | 1.1062056590436404e-16 |
| sdaa_fp64 | op | 32 | A1opt_vs_A1orig | 0.04038 | 0.01907 | 2.117 | 1.1042174743557328e-16 |
| sdaa_fp64 | solver | 12 | A5_vs_A3 | 3.30638 | 2.90296 | 1.139 | 3.23618069772353e-17 |
| sdaa_fp64 | solver | 12 | A1opt_vs_A1orig | 1.47478 | 1.01904 | 1.447 | 3.350500488618279e-17 |
| sdaa_fp32 | op | 4 | A5_vs_A3 | 0.07714 | 0.05172 | 1.492 | None |
| sdaa_fp32 | op | 8 | A5_vs_A3 | 0.08634 | 0.04851 | 1.780 | None |
| sdaa_fp32 | op | 12 | A5_vs_A3 | 0.07858 | 0.04837 | 1.625 | None |
| sdaa_fp32 | op | 16 | A5_vs_A3 | 0.08565 | 0.05326 | 1.608 | None |
| sdaa_fp32 | op | 24 | A5_vs_A3 | 0.08493 | 0.05301 | 1.602 | None |
| sdaa_fp32 | op | 32 | A5_vs_A3 | 0.09547 | 0.05265 | 1.814 | None |

## 5. 误差判定 / Error verdict

AD modes (A3/A4/A5) vs analytic reference (A1-orig): see rel_err_vs_A1orig column above. FD (A2) tolerance 1e-6 (C11: 1e-4, characteristic-FD stencil). All PASS entries satisfy their predeclared tolerance; the <3% acceptance question is answered per quantity in the per-case negative-results notes (AD errors are at machine precision ~1e-16, far below 3%).

## 6. 负面结果 / Negative results

**cpu_fp64**:
- op A4 NOT_RUN x6: A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.fu
- solver A5 NOT_RUN x1: resume skip

**cpu_fp32**:
- op A1-orig NOT_RUN x6: source _check enforces FP64 (C09 is FP64-only by design)
- op A2 NOT_RUN x6: source _check enforces FP64 (C09 is FP64-only by design)
- op A4 NOT_RUN x6: vmap-of-jvp nesting unsupported (see fp64 A4)
- solver A1-orig NOT_RUN x1: source _check enforces FP64
- solver A2 NOT_RUN x1: source _check enforces FP64

**sdaa_fp64**:
- op A4 NOT_RUN x6: A4 NOT_RUN: vmap-of-autograd.functional.jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.fu

**sdaa_fp32**:
- op A1-orig NOT_RUN x6: source _check enforces FP64 (C09 is FP64-only by design)
- op A2 NOT_RUN x6: source _check enforces FP64 (C09 is FP64-only by design)
- op A4 NOT_RUN x6: vmap-of-jvp nesting unsupported (see fp64 A4)
- solver A0 FAIL x10: initial face velocity must be divergence-free
- solver A1-orig NOT_RUN x1: source _check enforces FP64

Toolchain findings (torch 2.7.1, CPU + SDAA): torch.func.jvp broken (AttributeError, decompositions_for_jvp.py:93); nested autograd.functional.jvp silently wrong (C11 u_ttt err ~0.2-4); vmap-of-jvp nesting unsupported (C09 A4, C10 dg A4).

## 7. 证据边界 / Evidence boundaries

- CPU timings: local loongarch64 container (same arch as cluster nodes n315/n330).
- SDAA timings: host-99 isolated containers, per-card lock, image lbm_test:snap_1114; single remote command <= 20 min (driver-enforced).
- Peak memory: not exposed by torch_sdaa API -> null in timings (documented).

## TEST_RESULT

```
cpu_fp64: PASS=289 FAIL=0 NOT_RUN=7 status=DONE
cpu_fp32: PASS=68 FAIL=0 NOT_RUN=20 status=DONE
sdaa_fp64: PASS=102 FAIL=0 NOT_RUN=6 status=DONE
sdaa_fp32: PASS=24 FAIL=10 NOT_RUN=19 status=DONE
```

## 复现 / Reproduce

```bash
# CPU
python3 run_campaign.py --device cpu --dtype fp64 --out runs/cpu_fp64
# SDAA (via approved 99-host channel, card-locked container)
python3 ../b2_driver.py stage <card> <payload_dir>
python3 ../b2_driver.py launch <card> run_campaign.py -- --device sdaa --dtype fp64 --out /out
```
