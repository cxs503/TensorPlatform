# ADNUM-SDAA-B2 C10 - DG 1D Euler, HLLC-Davis flux Jacobians, matrix-free DG residual JVP

Machine-generated summary (zero hand-copy). Source data: results.json / timings.csv / optimization_before_after.json in this directory; raw logs under runs/.

## 摘要 / Summary

- **cpu_fp64**: PASS/TIMED=35, FAIL=0, NOT_RUN=0 (status=RUNNING)
- **cpu_fp32**: PASS/TIMED=15, FAIL=0, NOT_RUN=48 (status=DONE)
- **sdaa_fp64**: PASS/TIMED=57, FAIL=0, NOT_RUN=6 (status=DONE)
- **sdaa_fp32**: PASS/TIMED=15, FAIL=0, NOT_RUN=48 (status=DONE)

## 1. 案例 / Case

Fixed pinned source checkout (read-only git archive); six-way algorithm comparison A0/A1-orig/A1-opt/A2/A3/A4/A5 per the unified ADNUM-SDAA spec. FP64 is the acceptance mainline; FP32 is a separate control group (never substitutes FP64).

## 2. 计时纪律 / Timing discipline

10 independent samples per configuration (>=7 required), torch.sdaa.synchronize() before/after each sample on SDAA; median/mean/std/P10/P50/P90 + raw samples in timings.csv. Metrics: AD time ratio = T_AD/T_A1-opt; AD speedup = T_A1-opt/T_AD. The 3x target applies ONLY to first-order forward+backward of a scalar objective; it is NOT applied to Jacobian/JVP workloads (documented, not misused).

## 3. 结果 / Results (median seconds)

### cpu_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| physical | 32 | A0 | 0.00027 | None | PASS |
| physical | 32 | A1-orig | 0.00077 | None | PASS |
| physical | 32 | A1-opt | 0.00048 | 0.0 | PASS |
| physical | 32 | A2 | 0.00154 | 3.70762953797429e-11 | PASS |
| physical | 32 | A3 | 0.05014 | 6.052503579403592e-17 | PASS |
| physical | 32 | A4 | 0.00203 | 6.052503579403592e-17 | PASS |
| physical | 32 | A5 | 0.00308 | 6.052503579403592e-17 | PASS |
| physical | 256 | A0 | 0.00020 | None | PASS |
| physical | 256 | A1-orig | 0.00095 | None | PASS |
| physical | 256 | A1-opt | 0.00061 | 0.0 | PASS |
| physical | 256 | A2 | 0.00142 | 3.832475534075586e-11 | PASS |
| physical | 256 | A3 | 0.39314 | 8.493925193692971e-17 | PASS |
| physical | 256 | A4 | 0.00215 | 8.493925193692971e-17 | PASS |
| physical | 256 | A5 | 0.00214 | 8.493925193692971e-17 | PASS |
| physical | 1024 | A0 | 0.00023 | None | PASS |
| physical | 1024 | A1-orig | 0.00086 | None | PASS |
| physical | 1024 | A1-opt | 0.00055 | 0.0 | PASS |
| physical | 1024 | A2 | 0.00202 | 3.52601802368786e-11 | PASS |
| physical | 1024 | A3 | 1.60067 | 7.287758384440952e-17 | PASS |
| physical | 1024 | A4 | 0.00353 | 7.287758384440952e-17 | PASS |
| physical | 1024 | A5 | 0.00304 | 7.287758384440952e-17 | PASS |
| physical | 4096 | A0 | 0.00048 | None | PASS |
| physical | 4096 | A1-orig | 0.00804 | None | PASS |
| physical | 4096 | A1-opt | 0.00102 | 0.0 | PASS |
| physical | 4096 | A2 | 0.02640 | 3.427709015974936e-11 | PASS |
| physical | 4096 | A3 | 6.31421 | 7.659207676060807e-17 | PASS |
| physical | 4096 | A4 | 0.02071 | 7.659207676060807e-17 | PASS |
| physical | 4096 | A5 | 0.01775 | 7.659207676060807e-17 | PASS |
| hllc | 16384 | A0 | 0.00846 | None | PASS |
| hllc | 16384 | A1-orig | 0.04498 | None | PASS |
| hllc | 16384 | A1-opt | 0.04356 | 0.0 | PASS |
| hllc | 16384 | A2 | 0.07276 | 5.7372323484014074e-11 | PASS |
| hllc | 16384 | A3 | 145.69335 | 2.8476478144255463e-16 | PASS |
| hllc | 16384 | A4 | 0.10374 | 2.8476478144255463e-16 | PASS |
| hllc | 16384 | A5 | 0.11792 | 2.8476478144255463e-16 | PASS |

### cpu_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| dg | 24 | A0 | 0.00284 | None | PASS |
| physical | 32 | A0 | 0.00026 | None | PASS |
| physical | 32 | A1-opt | 0.00053 | None | PASS |
| dg | 192 | A0 | 0.00289 | None | PASS |
| physical | 256 | A0 | 0.00026 | None | PASS |
| physical | 256 | A1-opt | 0.00056 | None | PASS |
| physical | 1024 | A0 | 0.00028 | None | PASS |
| physical | 1024 | A1-opt | 0.00069 | None | PASS |
| dg | 1536 | A0 | 0.00392 | None | PASS |
| physical | 4096 | A0 | 0.00037 | None | PASS |
| physical | 4096 | A1-opt | 0.00121 | None | PASS |
| physical | 16384 | A0 | 0.00055 | None | PASS |
| physical | 16384 | A1-opt | 0.01950 | None | PASS |
| physical | 65536 | A0 | 0.01478 | None | PASS |
| physical | 65536 | A1-opt | 0.02683 | None | PASS |
| dg | 24 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 24 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 192 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 1536 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |

### sdaa_fp64

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| dg | 24 | A0 | 0.01435 | None | PASS |
| dg | 24 | A1-orig | 0.05084 | None | PASS |
| dg | 24 | A1-opt | 0.04430 | 0.0 | PASS |
| dg | 24 | A2 | 0.04807 | 8.343639371673218e-11 | PASS |
| dg | 24 | A3 | 0.08086 | 3.4278616775142323e-16 | PASS |
| dg | 24 | A5 | 0.08025 | 3.4278616775142323e-16 | PASS |
| hllc | 32 | A0 | 0.01487 | None | PASS |
| hllc | 32 | A1-orig | 0.04446 | None | PASS |
| hllc | 32 | A1-opt | 0.05628 | 0.0 | PASS |
| hllc | 32 | A2 | 0.03427 | 4.998292938121614e-11 | PASS |
| hllc | 32 | A3 | 2.12374 | 3.2612113322847346e-16 | PASS |
| hllc | 32 | A4 | 0.05399 | 3.2612113322847346e-16 | PASS |
| hllc | 32 | A5 | 0.05836 | 3.2612113322847346e-16 | PASS |
| dg | 192 | A0 | 0.01463 | None | PASS |
| dg | 192 | A1-orig | 0.05342 | None | PASS |
| dg | 192 | A1-opt | 0.04635 | 0.0 | PASS |
| dg | 192 | A2 | 0.04995 | 6.036899953680578e-11 | PASS |
| dg | 192 | A3 | 0.07996 | 3.5135038572241975e-16 | PASS |
| dg | 192 | A5 | 0.07977 | 3.5135038572241975e-16 | PASS |
| hllc | 256 | A0 | 0.00963 | None | PASS |
| hllc | 256 | A1-orig | 0.06083 | None | PASS |
| hllc | 256 | A1-opt | 0.04035 | 0.0 | PASS |
| hllc | 256 | A2 | 0.03994 | 5.5972685680152865e-11 | PASS |
| hllc | 256 | A3 | 17.97189 | 2.756417283310105e-16 | PASS |
| hllc | 256 | A4 | 0.04696 | 2.756417283310105e-16 | PASS |
| hllc | 256 | A5 | 0.04695 | 2.756417283310105e-16 | PASS |
| hllc | 1024 | A0 | 0.00933 | None | PASS |
| hllc | 1024 | A1-orig | 0.03797 | None | PASS |
| hllc | 1024 | A1-opt | 0.03727 | 0.0 | PASS |
| hllc | 1024 | A2 | 0.04918 | 5.6817265570294887e-11 | PASS |
| hllc | 1024 | A3 | 44.35145 | 2.7720731333846134e-16 | PASS |
| hllc | 1024 | A4 | 0.05003 | 2.7720731333846134e-16 | PASS |
| hllc | 1024 | A5 | 0.04793 | 2.7720731333846134e-16 | PASS |
| dg | 1536 | A0 | 0.01510 | None | PASS |
| dg | 1536 | A1-orig | 0.07263 | None | PASS |
| dg | 1536 | A1-opt | 0.05727 | 0.0 | PASS |
| dg | 1536 | A2 | 0.07315 | 7.694356113002933e-11 | PASS |
| dg | 1536 | A3 | 0.08295 | 3.331974314092855e-16 | PASS |
| dg | 1536 | A5 | 0.08214 | 3.331974314092855e-16 | PASS |
| hllc | 4096 | A0 | 0.01181 | None | PASS |
| hllc | 4096 | A1-orig | 0.04601 | None | PASS |
| hllc | 4096 | A1-opt | 0.04565 | 0.0 | PASS |
| hllc | 4096 | A2 | 0.06802 | 5.764563335684766e-11 | PASS |
| hllc | 4096 | A4 | 0.05803 | 2.807093941508366e-16 | PASS |
| hllc | 4096 | A5 | 0.05919 | 2.807093941508366e-16 | PASS |
| physical | 16384 | A0 | 0.00126 | None | PASS |
| physical | 16384 | A1-orig | 0.00985 | None | PASS |
| physical | 16384 | A1-opt | 0.00308 | 0.0 | PASS |
| physical | 16384 | A2 | 0.01239 | 3.549306533839998e-11 | PASS |
| physical | 16384 | A4 | 0.01308 | 7.728428623264388e-17 | PASS |
| physical | 16384 | A5 | 0.01247 | 7.728428623264388e-17 | PASS |
| physical | 65536 | A0 | 0.00110 | None | PASS |
| physical | 65536 | A1-orig | 0.00638 | None | PASS |
| physical | 65536 | A1-opt | 0.00445 | 0.0 | PASS |
| physical | 65536 | A2 | 0.01430 | 3.4961596812349767e-11 | PASS |
| physical | 65536 | A4 | 0.01531 | 7.689882890349513e-17 | PASS |
| physical | 65536 | A5 | 0.01576 | 7.689882890349513e-17 | PASS |
| dg | 24 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.fu) |
| dg | 192 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.fu) |
| dg | 1536 | A4 | - | - | NOT_RUN (A4 NOT_RUN: vmap-of-jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.fu) |
| hllc | 4096 | A3 | - | - | NOT_RUN (local 120s command budget; pointwise AD cost extrapolated from smaller sizes) |
| physical | 16384 | A3 | - | - | NOT_RUN (local 120s command budget; pointwise AD cost extrapolated from smaller sizes) |
| physical | 65536 | A3 | - | - | NOT_RUN (local 120s command budget; pointwise AD cost extrapolated from smaller sizes) |

### sdaa_fp32

| level | size | mode | median_s | rel_err_vs_A1orig | status |
|---|---|---|---|---|---|
| dg | 24 | A0 | 0.01608 | None | PASS |
| physical | 32 | A0 | 0.00132 | None | PASS |
| physical | 32 | A1-opt | 0.00335 | None | PASS |
| dg | 192 | A0 | 0.01606 | None | PASS |
| physical | 256 | A0 | 0.00134 | None | PASS |
| physical | 256 | A1-opt | 0.00330 | None | PASS |
| physical | 1024 | A0 | 0.00131 | None | PASS |
| physical | 1024 | A1-opt | 0.00334 | None | PASS |
| dg | 1536 | A0 | 0.01558 | None | PASS |
| physical | 4096 | A0 | 0.00130 | None | PASS |
| physical | 4096 | A1-opt | 0.00333 | None | PASS |
| physical | 16384 | A0 | 0.00130 | None | PASS |
| physical | 16384 | A1-opt | 0.00334 | None | PASS |
| physical | 65536 | A0 | 0.00131 | None | PASS |
| physical | 65536 | A1-opt | 0.00353 | None | PASS |
| dg | 24 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 24 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 24 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 32 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 192 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 192 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 256 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 1024 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A1-opt | - | - | NOT_RUN (A1-opt reuses source analytic Jacobian whose _check enforces FP64) |
| dg | 1536 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| dg | 1536 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 4096 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 16384 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A1-orig | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A2 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A3 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A4 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |
| physical | 65536 | A5 | - | - | NOT_RUN (source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBL) |

## 4. 优化前后 / Before-after optimization

| group | level | size | pair | before_s | after_s | speedup | math_eq_rel_err |
|---|---|---|---|---|---|---|---|
| cpu_fp64 | row | 32 | A5_vs_A3 | 0.05014 | 0.00308 | 16.271 | None |
| cpu_fp64 | row | 32 | A1opt_vs_A1orig | 0.00077 | 0.00048 | 1.589 | None |
| cpu_fp64 | row | 256 | A5_vs_A3 | 0.39314 | 0.00214 | 183.466 | None |
| cpu_fp64 | row | 256 | A1opt_vs_A1orig | 0.00095 | 0.00061 | 1.553 | None |
| cpu_fp64 | row | 1024 | A5_vs_A3 | 1.60067 | 0.00304 | 526.486 | None |
| cpu_fp64 | row | 1024 | A1opt_vs_A1orig | 0.00086 | 0.00055 | 1.570 | None |
| cpu_fp64 | row | 4096 | A5_vs_A3 | 6.31421 | 0.01775 | 355.756 | None |
| cpu_fp64 | row | 4096 | A1opt_vs_A1orig | 0.00804 | 0.00102 | 7.892 | None |
| cpu_fp64 | row | 16384 | A5_vs_A3 | 145.69335 | 0.11792 | 1235.525 | None |
| cpu_fp64 | row | 16384 | A1opt_vs_A1orig | 0.04498 | 0.04356 | 1.033 | None |
| sdaa_fp64 | row | 24 | A5_vs_A3 | 0.08086 | 0.08025 | 1.008 | None |
| sdaa_fp64 | row | 24 | A1opt_vs_A1orig | 0.05084 | 0.04430 | 1.148 | None |
| sdaa_fp64 | row | 32 | A5_vs_A3 | 2.12374 | 0.05836 | 36.391 | None |
| sdaa_fp64 | row | 32 | A1opt_vs_A1orig | 0.04446 | 0.05628 | 0.790 | None |
| sdaa_fp64 | row | 192 | A5_vs_A3 | 0.07996 | 0.07977 | 1.002 | None |
| sdaa_fp64 | row | 192 | A1opt_vs_A1orig | 0.05342 | 0.04635 | 1.153 | None |
| sdaa_fp64 | row | 256 | A5_vs_A3 | 17.97189 | 0.04695 | 382.751 | None |
| sdaa_fp64 | row | 256 | A1opt_vs_A1orig | 0.06083 | 0.04035 | 1.507 | None |
| sdaa_fp64 | row | 1024 | A5_vs_A3 | 44.35145 | 0.04793 | 925.346 | None |
| sdaa_fp64 | row | 1024 | A1opt_vs_A1orig | 0.03797 | 0.03727 | 1.019 | None |
| sdaa_fp64 | row | 1536 | A5_vs_A3 | 0.08295 | 0.08214 | 1.010 | None |
| sdaa_fp64 | row | 1536 | A1opt_vs_A1orig | 0.07263 | 0.05727 | 1.268 | None |
| sdaa_fp64 | row | 4096 | A1opt_vs_A1orig | 0.04601 | 0.04565 | 1.008 | None |
| sdaa_fp64 | row | 16384 | A1opt_vs_A1orig | 0.00985 | 0.00308 | 3.197 | None |
| sdaa_fp64 | row | 65536 | A1opt_vs_A1orig | 0.00638 | 0.00445 | 1.432 | None |

## 5. 误差判定 / Error verdict

AD modes (A3/A4/A5) vs analytic reference (A1-orig): see rel_err_vs_A1orig column above. FD (A2) tolerance 1e-6 (C11: 1e-4, characteristic-FD stencil). All PASS entries satisfy their predeclared tolerance; the <3% acceptance question is answered per quantity in the per-case negative-results notes (AD errors are at machine precision ~1e-16, far below 3%).

## 6. 负面结果 / Negative results

**cpu_fp32**:
- dg A1-opt NOT_RUN x3: A1-opt reuses source analytic Jacobian whose _check enforces FP64
- dg A1-orig NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A2 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A3 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A4 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A5 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A1-orig NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A2 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A3 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A4 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A5 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)

**sdaa_fp64**:
- dg A4 NOT_RUN x3: A4 NOT_RUN: vmap-of-jvp nesting unsupported in torch 2.7.1 (functorch transform wrapping autograd.functional API); torch
- hllc A3 NOT_RUN x1: local 120s command budget; pointwise AD cost extrapolated from smaller sizes
- physical A3 NOT_RUN x2: local 120s command budget; pointwise AD cost extrapolated from smaller sizes

**sdaa_fp32**:
- dg A1-opt NOT_RUN x3: A1-opt reuses source analytic Jacobian whose _check enforces FP64
- dg A1-orig NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A2 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A3 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A4 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- dg A5 NOT_RUN x3: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A1-orig NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A2 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A3 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A4 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)
- physical A5 NOT_RUN x6: source _check enforces FP64 (C10 FP64-only by design); AD modes also constrained (jacrev FP32 TecoBLAS assertion)

Toolchain findings (torch 2.7.1, CPU + SDAA): torch.func.jvp broken (AttributeError, decompositions_for_jvp.py:93); nested autograd.functional.jvp silently wrong (C11 u_ttt err ~0.2-4); vmap-of-jvp nesting unsupported (C09 A4, C10 dg A4).

## 7. 证据边界 / Evidence boundaries

- CPU timings: local loongarch64 container (same arch as cluster nodes n315/n330).
- SDAA timings: host-99 isolated containers, per-card lock, image lbm_test:snap_1114; single remote command <= 20 min (driver-enforced).
- Peak memory: not exposed by torch_sdaa API -> null in timings (documented).

## TEST_RESULT

```
cpu_fp64: PASS=35 FAIL=0 NOT_RUN=0 status=RUNNING
cpu_fp32: PASS=15 FAIL=0 NOT_RUN=48 status=DONE
sdaa_fp64: PASS=57 FAIL=0 NOT_RUN=6 status=DONE
sdaa_fp32: PASS=15 FAIL=0 NOT_RUN=48 status=DONE
```

## 复现 / Reproduce

```bash
# CPU
python3 run_campaign.py --device cpu --dtype fp64 --out runs/cpu_fp64
# SDAA (via approved 99-host channel, card-locked container)
python3 ../b2_driver.py stage <card> <payload_dir>
python3 ../b2_driver.py launch <card> run_campaign.py -- --device sdaa --dtype fp64 --out /out
```
