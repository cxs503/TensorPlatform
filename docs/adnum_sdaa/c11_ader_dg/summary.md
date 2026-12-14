# ADNUM-SDAA-B2 C11 - ADER-DG Burgers, CK time jets, nested-AD cost & accuracy

Machine-generated summary (zero hand-copy). Source data: results.json / timings.csv / optimization_before_after.json in this directory; raw logs under runs/.

## 摘要 / Summary

- **cpu_fp64**: PASS/TIMED=49, FAIL=0, NOT_RUN=8 (status=DONE)
- **cpu_fp32**: PASS/TIMED=12, FAIL=6, NOT_RUN=24 (status=DONE)
- **sdaa_fp64**: PASS/TIMED=64, FAIL=0, NOT_RUN=11 (status=DONE)
- **sdaa_fp32**: PASS/TIMED=12, FAIL=6, NOT_RUN=24 (status=DONE)

## 1. 案例 / Case

Fixed pinned source checkout (read-only git archive); six-way algorithm comparison A0/A1-orig/A1-opt/A2/A3/A4/A5 per the unified ADNUM-SDAA spec. FP64 is the acceptance mainline; FP32 is a separate control group (never substitutes FP64).

## 2. 计时纪律 / Timing discipline

10 independent samples per configuration (>=7 required), torch.sdaa.synchronize() before/after each sample on SDAA; median/mean/std/P10/P50/P90 + raw samples in timings.csv. Metrics: AD time ratio = T_AD/T_A1-opt; AD speedup = T_A1-opt/T_AD. The 3x target applies ONLY to first-order forward+backward of a scalar objective; it is NOT applied to Jacobian/JVP workloads (documented, not misused).

## 3. 结果 / Results (median seconds)

### cpu_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 16384 | A0 | 0.00007 | None | PASS |
| op | 16384 | A1-orig | 0.00582 | None | PASS |
| op | 16384 | A1-opt | 0.00110 | 0.0 | PASS |
| op | 16384 | A2 | 0.11020 | 4.4967606519631446e-05 | PASS |
| op | 16384 | A3 | 33.21285 | 1.4616020353581382e-16 | PASS |
| op | 16384 | A4 | 0.00784 | 1.4616020353581382e-16 | PASS |
| op | 16384 | A5 | 0.00604 | 1.5425706725467313e-16 | PASS |
| op | 65536 | A0 | 0.00008 | None | PASS |
| op | 65536 | A1-orig | 0.00229 | None | PASS |
| op | 65536 | A1-opt | 0.00167 | 0.0 | PASS |
| op | 65536 | A2 | 0.28491 | 4.949865379568463e-05 | PASS |
| op | 65536 | A3 | 133.61559 | 1.4475059681784797e-16 | PASS |
| op | 65536 | A4 | 0.08074 | 1.4475059681784797e-16 | PASS |
| op | 65536 | A5 | 0.05192 | 1.46609826474573e-16 | PASS |
| solver | 12 | A0 | 0.02938 | None | TIMED |
| solver | 12 | A2 | 0.65439 | None | TIMED |
| solver | 12 | A3 | 7.04940 | None | TIMED |
| solver | 12 | A4 | 0.08145 | None | TIMED |
| solver | 12 | A5 | 0.07139 | None | TIMED |
| solver | 24 | A0 | 0.04471 | None | TIMED |
| solver | 24 | A2 | 1.30807 | None | TIMED |
| solver | 24 | A3 | 26.35026 | None | TIMED |
| solver | 24 | A4 | 0.14030 | None | TIMED |
| solver | 24 | A5 | 0.12065 | None | TIMED |
| solver | 48 | A0 | 0.09293 | None | TIMED |
| solver | 48 | A2 | 2.77321 | None | TIMED |
| solver | 48 | A3 | 106.06295 | None | TIMED |
| solver | 48 | A4 | 0.29221 | None | TIMED |
| solver | 48 | A5 | 0.25026 | None | TIMED |
| solver | 12 | A0 | - | - | PASS () |
| solver | 12 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 12 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 12 | A2 | - | - | PASS () |
| solver | 12 | A3 | - | - | PASS () |
| solver | 12 | A4 | - | - | PASS () |
| solver | 12 | A5 | - | - | PASS () |
| solver | 24 | A0 | - | - | PASS () |
| solver | 24 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 24 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 24 | A2 | - | - | PASS () |
| solver | 24 | A3 | - | - | PASS () |
| solver | 24 | A4 | - | - | PASS () |
| solver | 24 | A5 | - | - | PASS () |
| solver | 48 | A0 | - | - | PASS () |
| solver | 48 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 48 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 48 | A2 | - | - | PASS () |
| solver | 48 | A3 | - | - | PASS () |
| solver | 48 | A4 | - | - | PASS () |
| solver | 48 | A5 | - | - | PASS () |
| solver | 96 | A0 | - | - | PASS () |
| solver | 96 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 96 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 96 | A2 | - | - | PASS () |
| solver | 96 | A3 | - | - | PASS () |
| solver | 96 | A4 | - | - | PASS () |
| solver | 96 | A5 | - | - | PASS () |

### cpu_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 32 | A0 | 0.00009 | None | PASS |
| op | 32 | A1-opt | 0.00029 | None | PASS |
| op | 32 | A2 | 0.02584 | 1.4525972604751587 | FAIL |
| op | 256 | A0 | 0.00009 | None | PASS |
| op | 256 | A1-opt | 0.00023 | None | PASS |
| op | 256 | A2 | 0.02622 | 1.1937581300735474 | FAIL |
| op | 1024 | A0 | 0.00008 | None | PASS |
| op | 1024 | A1-opt | 0.00026 | None | PASS |
| op | 1024 | A2 | 0.02989 | 1.5569700002670288 | FAIL |
| op | 4096 | A0 | 0.00009 | None | PASS |
| op | 4096 | A1-opt | 0.00035 | None | PASS |
| op | 4096 | A2 | 0.04228 | 1.6865179538726807 | FAIL |
| op | 16384 | A0 | 0.00009 | None | PASS |
| op | 16384 | A1-opt | 0.00072 | None | PASS |
| op | 16384 | A2 | 0.08705 | 1.6537809371948242 | FAIL |
| op | 65536 | A0 | 0.00009 | None | PASS |
| op | 65536 | A1-opt | 0.02403 | None | PASS |
| op | 65536 | A2 | 2.81632 | 1.650888442993164 | FAIL |
| op | 32 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 32 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 32 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 32 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 256 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 1024 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 4096 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 16384 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 65536 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |

### sdaa_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 32 | A0 | 0.00060 | None | PASS |
| op | 32 | A1-orig | 0.00277 | None | PASS |
| op | 32 | A1-opt | 0.00218 | 0.0 | PASS |
| op | 32 | A2 | 0.22171 | 5.806960154361056e-05 | PASS |
| op | 32 | A3 | 0.34412 | 3.094783972668425e-17 | PASS |
| op | 32 | A4 | 0.01292 | 3.094783972668425e-17 | PASS |
| op | 32 | A5 | 0.01092 | 3.796232218283349e-17 | PASS |
| op | 256 | A0 | 0.00061 | None | PASS |
| op | 256 | A1-orig | 0.00282 | None | PASS |
| op | 256 | A1-opt | 0.00217 | 0.0 | PASS |
| op | 256 | A2 | 0.21412 | 5.504978471994207e-05 | PASS |
| op | 256 | A3 | 2.71311 | 4.632778665644151e-17 | PASS |
| op | 256 | A4 | 0.01282 | 4.632778665644151e-17 | PASS |
| op | 256 | A5 | 0.01086 | 4.888862048563774e-17 | PASS |
| op | 1024 | A0 | 0.00060 | None | PASS |
| op | 1024 | A1-orig | 0.00329 | None | PASS |
| op | 1024 | A1-opt | 0.00216 | 0.0 | PASS |
| op | 1024 | A2 | 0.21357 | 4.679757505628797e-05 | PASS |
| op | 1024 | A3 | 10.87880 | 1.2327328237766666e-16 | PASS |
| op | 1024 | A4 | 0.01275 | 1.2327328237766666e-16 | PASS |
| op | 1024 | A5 | 0.01089 | 1.2397532781480054e-16 | PASS |
| op | 4096 | A0 | 0.00059 | None | PASS |
| op | 4096 | A1-orig | 0.00536 | None | PASS |
| op | 4096 | A1-opt | 0.00227 | 0.0 | PASS |
| op | 4096 | A2 | 0.22605 | 4.388250008798041e-05 | PASS |
| op | 4096 | A3 | 42.86216 | 1.3493299501025678e-16 | PASS |
| op | 4096 | A4 | 0.01255 | 1.3493299501025678e-16 | PASS |
| op | 4096 | A5 | 0.01054 | 1.4077843046080502e-16 | PASS |
| op | 16384 | A0 | 0.00043 | None | PASS |
| op | 16384 | A1-orig | 0.00262 | None | PASS |
| op | 16384 | A1-opt | 0.00218 | 0.0 | PASS |
| op | 16384 | A2 | 0.21518 | 4.496760651963824e-05 | PASS |
| op | 16384 | A4 | 0.01295 | 1.4476955535585105e-16 | PASS |
| op | 16384 | A5 | 0.01075 | 1.5019771339209097e-16 | PASS |
| op | 65536 | A0 | 0.00068 | None | PASS |
| op | 65536 | A1-orig | 0.00267 | None | PASS |
| op | 65536 | A1-opt | 0.00212 | 0.0 | PASS |
| op | 65536 | A2 | 0.26824 | 4.949865379568749e-05 | PASS |
| op | 65536 | A4 | 0.01390 | 1.470281402279409e-16 | PASS |
| op | 65536 | A5 | 0.01266 | 1.4899835822950746e-16 | PASS |
| solver | 24 | A0 | 0.30229 | None | TIMED |
| solver | 24 | A2 | 8.38800 | None | TIMED |
| solver | 24 | A4 | 0.80072 | None | TIMED |
| solver | 24 | A5 | 0.66081 | None | TIMED |
| solver | 48 | A0 | 0.62497 | None | TIMED |
| solver | 48 | A2 | 27.54452 | None | TIMED |
| solver | 48 | A4 | 3.40516 | None | TIMED |
| solver | 48 | A5 | 2.36390 | None | TIMED |
| solver | 96 | A0 | 1.40581 | None | TIMED |
| solver | 96 | A2 | 40.55235 | None | TIMED |
| solver | 96 | A4 | 3.35013 | None | TIMED |
| solver | 96 | A5 | 2.93339 | None | TIMED |
| op | 16384 | A3 | - | - | NOT_RUN (resume skip) |
| op | 65536 | A3 | - | - | NOT_RUN (resume skip) |
| solver | 24 | A0 | - | - | PASS () |
| solver | 24 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 24 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 24 | A2 | - | - | PASS () |
| solver | 24 | A3 | - | - | NOT_RUN (resume skip) |
| solver | 24 | A4 | - | - | PASS () |
| solver | 24 | A5 | - | - | PASS () |
| solver | 48 | A0 | - | - | PASS () |
| solver | 48 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 48 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 48 | A2 | - | - | PASS () |
| solver | 48 | A3 | - | - | NOT_RUN (resume skip) |
| solver | 48 | A4 | - | - | PASS () |
| solver | 48 | A5 | - | - | PASS () |
| solver | 96 | A0 | - | - | PASS () |
| solver | 96 | A1-orig | - | - | NOT_RUN (source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decomposi) |
| solver | 96 | A1-opt | - | - | NOT_RUN (A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)) |
| solver | 96 | A2 | - | - | PASS () |
| solver | 96 | A3 | - | - | NOT_RUN (resume skip) |
| solver | 96 | A4 | - | - | PASS () |
| solver | 96 | A5 | - | - | PASS () |

### sdaa_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| op | 32 | A0 | 0.00025 | None | PASS |
| op | 32 | A1-opt | 0.00210 | None | PASS |
| op | 32 | A2 | 0.20411 | 1.4525971412658691 | FAIL |
| op | 256 | A0 | 0.00025 | None | PASS |
| op | 256 | A1-opt | 0.00208 | None | PASS |
| op | 256 | A2 | 0.20352 | 1.1937583684921265 | FAIL |
| op | 1024 | A0 | 0.00025 | None | PASS |
| op | 1024 | A1-opt | 0.00209 | None | PASS |
| op | 1024 | A2 | 0.21166 | 1.556970238685608 | FAIL |
| op | 4096 | A0 | 0.00025 | None | PASS |
| op | 4096 | A1-opt | 0.00205 | None | PASS |
| op | 4096 | A2 | 0.20387 | 1.6865178346633911 | FAIL |
| op | 16384 | A0 | 0.00025 | None | PASS |
| op | 16384 | A1-opt | 0.00206 | None | PASS |
| op | 16384 | A2 | 0.20343 | 1.65377938747406 | FAIL |
| op | 65536 | A0 | 0.00025 | None | PASS |
| op | 65536 | A1-opt | 0.00210 | None | PASS |
| op | 65536 | A2 | 0.20990 | 1.6508814096450806 | FAIL |
| op | 32 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 32 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 32 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 32 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 256 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 256 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 1024 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 1024 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 4096 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 4096 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 16384 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 16384 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A1-orig | - | - | NOT_RUN (source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt) |
| op | 65536 | A3 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A4 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |
| op | 65536 | A5 | - | - | NOT_RUN (source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS ) |

## 4. 优化前后 / Before-after optimization

| group | level | size | pair | before_s | after_s | speedup | math_eq_rel_err |
|---|---|---|---|---|---|---|---|
| cpu_fp64 | op | 16384 | A5_vs_A3 | 33.21285 | 0.00604 | 5499.777 | None |
| cpu_fp64 | op | 16384 | A1opt_vs_A1orig | 0.00582 | 0.00110 | 5.304 | None |
| cpu_fp64 | op | 65536 | A5_vs_A3 | 133.61559 | 0.05192 | 2573.553 | None |
| cpu_fp64 | op | 65536 | A1opt_vs_A1orig | 0.00229 | 0.00167 | 1.366 | None |
| cpu_fp64 | solver | 12 | A5_vs_A3 | 7.04940 | 0.07139 | 98.740 | None |
| cpu_fp64 | solver | 24 | A5_vs_A3 | 26.35026 | 0.12065 | 218.403 | None |
| cpu_fp64 | solver | 48 | A5_vs_A3 | 106.06295 | 0.25026 | 423.807 | None |
| sdaa_fp64 | op | 32 | A5_vs_A3 | 0.34412 | 0.01092 | 31.512 | 1.2731697973370305e-17 |
| sdaa_fp64 | op | 32 | A1opt_vs_A1orig | 0.00277 | 0.00218 | 1.275 | 0.0 |
| sdaa_fp64 | op | 256 | A5_vs_A3 | 2.71311 | 0.01086 | 249.881 | 1.3084068774820703e-17 |
| sdaa_fp64 | op | 256 | A1opt_vs_A1orig | 0.00282 | 0.00217 | 1.299 | 0.0 |
| sdaa_fp64 | op | 1024 | A5_vs_A3 | 10.87880 | 0.01089 | 999.213 | 4.424624784615751e-17 |
| sdaa_fp64 | op | 1024 | A1opt_vs_A1orig | 0.00329 | 0.00216 | 1.524 | 0.0 |
| sdaa_fp64 | op | 4096 | A5_vs_A3 | 42.86216 | 0.01054 | 4066.090 | 7.117691174157534e-17 |
| sdaa_fp64 | op | 4096 | A1opt_vs_A1orig | 0.00536 | 0.00227 | 2.364 | 0.0 |
| sdaa_fp64 | op | 16384 | A1opt_vs_A1orig | 0.00262 | 0.00218 | 1.198 | 0.0 |
| sdaa_fp64 | op | 65536 | A1opt_vs_A1orig | 0.00267 | 0.00212 | 1.258 | 0.0 |

## 5. 误差判定 / Error verdict

AD modes (A3/A4/A5) vs analytic reference (A1-orig): see rel_err_vs_A1orig column above. FD (A2) tolerance 1e-6 (C11: 1e-4, characteristic-FD stencil). All PASS entries satisfy their predeclared tolerance; the <3% acceptance question is answered per quantity in the per-case negative-results notes (AD errors are at machine precision ~1e-16, far below 3%).

## 6. 负面结果 / Negative results

**cpu_fp64**:
- solver A1-opt NOT_RUN x4: A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)
- solver A1-orig NOT_RUN x4: source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decompositions_for_jvp.py:93)

**cpu_fp32**:
- op A1-orig NOT_RUN x6: source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt
- op A2 FAIL x6: -
- op A3 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent
- op A4 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent
- op A5 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent

**sdaa_fp64**:
- op A3 NOT_RUN x2: resume skip
- solver A1-opt NOT_RUN x3: A1-opt == A0 at solver level: the analytic jet IS the no-AD path (documented)
- solver A1-orig NOT_RUN x3: source 'ad' backend uses torch.func.jvp: AttributeError in torch 2.7.1 (jit.script defect, decompositions_for_jvp.py:93)
- solver A3 NOT_RUN x3: resume skip

**sdaa_fp32**:
- op A1-orig NOT_RUN x6: source time_jet enforces FP64 by design; FP32 control uses identical closed forms under A1-opt
- op A2 FAIL x6: -
- op A3 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent
- op A4 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent
- op A5 NOT_RUN x6: source 'ad' backend FP64-gated by design; nested AD broken in torch 2.7.1; C10 jacrev FP32 TecoBLAS precedent

Toolchain findings (torch 2.7.1, CPU + SDAA): torch.func.jvp broken (AttributeError, decompositions_for_jvp.py:93); nested autograd.functional.jvp silently wrong (C11 u_ttt err ~0.2-4); vmap-of-jvp nesting unsupported (C09 A4, C10 dg A4).

## 7. 证据边界 / Evidence boundaries

- CPU timings: local loongarch64 container (same arch as cluster nodes n315/n330).
- SDAA timings: host-99 isolated containers, per-card lock, image lbm_test:snap_1114; single remote command <= 20 min (driver-enforced).
- Peak memory: not exposed by torch_sdaa API -> null in timings (documented).

## TEST_RESULT

```
cpu_fp64: PASS=49 FAIL=0 NOT_RUN=8 status=DONE
cpu_fp32: PASS=12 FAIL=6 NOT_RUN=24 status=DONE
sdaa_fp64: PASS=64 FAIL=0 NOT_RUN=11 status=DONE
sdaa_fp32: PASS=12 FAIL=6 NOT_RUN=24 status=DONE
```

## 复现 / Reproduce

```bash
# CPU
python3 run_campaign.py --device cpu --dtype fp64 --out runs/cpu_fp64
# SDAA (via approved 99-host channel, card-locked container)
python3 ../b2_driver.py stage <card> <payload_dir>
python3 ../b2_driver.py launch <card> run_campaign.py -- --device sdaa --dtype fp64 --out /out
```
