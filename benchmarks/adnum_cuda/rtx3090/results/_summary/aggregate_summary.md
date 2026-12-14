# ADNUM NVIDIA GeForce RTX 3090 CUDA Lane — Cross-Case Aggregation Summary

- Generated UTC: `2026-12-14T16:41:36+00:00`
- Results directory: `results`
- Hardware snapshot: `HW: NVIDIA GeForce RTX 3090 vs 24-core CPU | 2.11.0+cu130`
- Reversal definition: `CUDA T_AD_best > CPU T_A1_opt`; `N*` = linear-interpolated size where `CPU T_A1_opt / CUDA T_AD_best` first crosses `1.0` from below (`NA` if never reversed or never exits reversal).
- Forward+backward overhead ratio: `(T_f + T_b) / T_0 = T(A4g-rev or A5g-rev) / T(A0g)` (aligned with `adbench.py::summarize`).

## 1. Completed Cases

| Case | Repo@SHA | Headline | Rows | OK | Neg | Compile Fails | Wall (s) |
|---|---|---|---:|---:|---:|---:|---:|
| C01 | `TensorBench@ed1c2e52cfa7` | **DONE-WITH-NEGATIVE** | 688 | 563 | 105 | 14 | 466.8 |
| C02 | `TensorFEM@57ced3682405` | **DONE** | 714 | 563 | 131 | 15 | 1747.8 |
| C03 | `TensorFEM@340929e596c4` | **DONE-WITH-NEGATIVE** | 542 | 500 | 22 | 114 | 1725.6 |
| C04 | `TensorFEM@7d401fb3b42e` | **DONE-WITH-NEGATIVE** | 728 | 626 | 62 | 29 | 3571.3 |
| C05 | `TensorFEM@6af55760b531` | **DONE** | 754 | 572 | 162 | 15 | 1763.7 |
| C06 | `TensorFEM@2346ecd07554` | **DONE-WITH-NEGATIVE** | 658 | 516 | 122 | 14 | 2073.0 |
| C07 | `TensorBench@ed1c2e52cfa7` | **DONE** | 568 | 465 | 83 | 0 | 557.5 |
| C08 | `TensorDG@222292e5ff34` | **DONE-WITH-NEGATIVE** | 574 | 484 | 70 | 0 | 1985.8 |
| C09 | `TensorFVM@f8952c348c82` | **DONE** | 528 | 454 | 54 | 1 | 1034.9 |
| C10 | `TensorDG@54ca5a394bda` | **DONE-WITH-NEGATIVE** | 792 | 706 | 46 | 28 | 2466.5 |
| C11 | `TensorDG@09d1cd250498` | **DONE** | 448 | 358 | 70 | 0 | 582.5 |
| C12 | `TensorLBM@ec13847a5d5e` | **DONE** | 802 | 750 | 12 | 29 | 1800.5 |
| C13 | `TensorLBM@1649ae2ec096` | **DONE** | 502 | 434 | 48 | 1 | 1824.1 |
| C14 | `TensorDEM@44e2de5f5131` | **DONE** | 590 | 488 | 82 | 15 | 632.1 |
| C15 | `TensorDEM@aaab03322b07` | **DONE** | 558 | 454 | 72 | 24 | 1501.8 |
| C16 | `TensorSPH@4b926dbb985f` | **DONE** | 354 | 288 | 54 | 6 | 2907.5 |
| C17 | `TensorSPH@55adf778e3ca` | **DONE** | 356 | 296 | 48 | 3 | 1708.0 |
| C18 | `TensorBEM@1f3e7cd75ddf` | **DONE** | 326 | 294 | 24 | 50 | 1629.2 |
| C19 | `TensorFEM@67245e91722d` | **DONE** | 658 | 578 | 60 | 43 | 1004.9 |
| C20 | `TensorPhysics@33c1fafba429` | **DONE** | 451 | 371 | 64 | 24 | 790.3 |

## 2. 未完成案例（Missing / Incomplete）

| Case | Reason |
|---|---|
| — | 全部 20 案例已完成 |

## 3. Reversal Observations & Critical Scale N*

- Reversal rows (all dtypes): **134** (FP64: **76**)

| Case | Kind | Dtype | N* (linear interp) | Reversed Sizes |
|---|---|---|---:|---|
| C01 | assembly | fp32 | NA | n=31, n=63, n=127, n=511 |
| C01 | assembly | fp64 | NA | n=31, n=63, n=127, n=511, n=2047 |
| C01 | local_op | fp32 | 16435.0 | B=32, B=256, B=1024, B=4096, B=16384 |
| C01 | local_op | fp64 | 32279.9 | B=32, B=256, B=1024, B=4096, B=16384 |
| C01 | local_op_scalar | fp32 | 16420.1 | B=32, B=256, B=1024, B=4096, B=16384 |
| C01 | local_op_scalar | fp64 | 16439.6 | B=32, B=256, B=1024, B=4096, B=16384 |
| C01 | solver | fp32 | NA | n=31 |
| C01 | solver | fp64 | NA | n=31, n=63, n=127, n=511, n=2047 |
| C02 | assembly | fp32 | 17.0 | ne=16(dof=48) |
| C02 | assembly | fp64 | NA | none |
| C02 | local_op | fp32 | NA | none |
| C02 | local_op | fp64 | NA | none |
| C02 | local_op_scalar | fp32 | NA | none |
| C02 | local_op_scalar | fp64 | NA | none |
| C02 | solver | fp32 | NA | none |
| C02 | solver | fp64 | 9.0 | ne=4(dof=12), ne=8(dof=24) |
| C03 | assembly | fp32 | NA | none |
| C03 | assembly | fp64 | NA | none |
| C03 | local_op | fp32 | NA | none |
| C03 | local_op | fp64 | NA | none |
| C03 | local_op_scalar | fp32 | NA | none |
| C03 | local_op_scalar | fp64 | 1054.8 | B=1024 |
| C03 | solver | fp32 | 64.9 | E=24(dof=60) |
| C03 | solver | fp64 | 66.6 | E=24(dof=60) |
| C04 | assembly | fp32 | 51.7 | n=1(E=1,dof=8), n=2(E=4,dof=18), n=4(E=16,dof=50) |
| C04 | assembly | fp64 | 17.6 | n=1(E=1,dof=8), n=2(E=4,dof=18), n=4(E=16,dof=50) |
| C04 | local_op | fp32 | NA | none |
| C04 | local_op | fp64 | NA | none |
| C04 | local_op_elastic | fp32 | NA | none |
| C04 | local_op_elastic | fp64 | NA | none |
| C04 | solver | fp32 | 19.6 | n=1(E=1,dof=8), n=2(E=4,dof=18), n=4(E=16,dof=50) |
| C04 | solver | fp64 | 18.2 | n=1(E=1,dof=8), n=2(E=4,dof=18), n=4(E=16,dof=50) |
| C05 | assembly | fp32 | 129.0 | ne=8(nf=16), ne=16(nf=32), ne=32(nf=64), ne=64(nf=128) |
| C05 | assembly | fp64 | NA | ne=8(nf=16), ne=16(nf=32), ne=32(nf=64), ne=64(nf=128), ne=128(nf=256) |
| C05 | local_op | fp32 | NA | none |
| C05 | local_op | fp64 | NA | none |
| C05 | local_op_scalar | fp32 | NA | none |
| C05 | local_op_scalar | fp64 | 257.4 | B=32, B=256 |
| C05 | solver | fp32 | NA | ne=8(nf=16), ne=16(nf=32) |
| C05 | solver | fp64 | 183.9 | ne=8(nf=16), ne=16(nf=32), ne=32(nf=64), ne=64(nf=128) |
| C06 | assembly | fp32 | 26.1 | n=4(E=16,dof=75) |
| C06 | assembly | fp64 | 20.4 | n=4(E=16,dof=75) |
| C06 | local_op | fp32 | NA | none |
| C06 | local_op | fp64 | NA | none |
| C06 | local_op_scalar | fp32 | NA | none |
| C06 | local_op_scalar | fp64 | NA | none |
| C06 | solver | fp32 | NA | none |
| C06 | solver | fp64 | NA | none |
| C07 | assembly | fp32 | 16439.4 | n=31, n=127, n=1023, n=4095 |
| C07 | assembly | fp64 | 10586.2 | n=31, n=127, n=1023, n=4095 |
| C07 | local_jvp | fp32 | NA | none |
| C07 | local_jvp | fp64 | 39.4 | B=32 |
| C07 | solver | fp32 | NA | n=31 |
| C07 | solver | fp64 | NA | n=31, n=63, n=127, n=511, n=2047 |
| C08 | assembly | fp32 | NA | none |
| C08 | assembly | fp64 | NA | none |
| C08 | local_jvp | fp32 | NA | none |
| C08 | local_jvp | fp64 | NA | none |
| C08 | matfree_action | fp32 | 227.9 | N=48(dof=144) |
| C08 | matfree_action | fp64 | NA | none |
| C08 | solver_direct | fp32 | 109.3 | N=16(dof=48,steps=26), N=32(dof=96,steps=72) |
| C08 | solver_direct | fp64 | 98.5 | N=16(dof=48,steps=26), N=32(dof=96,steps=72) |
| C08 | solver_matfree | fp32 | 73.7 | N=16(dof=48,steps=26) |
| C08 | solver_matfree | fp64 | 78.1 | N=16(dof=48,steps=26) |
| C09 | field_jvp | fp32 | NA | none |
| C09 | field_jvp | fp64 | NA | none |
| C09 | local_jvp | fp32 | NA | none |
| C09 | local_jvp | fp64 | NA | none |
| C09 | solver | fp32 | NA | none |
| C09 | solver | fp64 | NA | none |
| C10 | dg_jvp | fp32 | NA | none |
| C10 | dg_jvp | fp64 | NA | none |
| C10 | local_op_hllc | fp32 | NA | none |
| C10 | local_op_hllc | fp64 | NA | none |
| C10 | local_op_phys | fp32 | NA | none |
| C10 | local_op_phys | fp64 | NA | none |
| C10 | rollout | fp32 | NA | none |
| C10 | rollout | fp64 | NA | none |
| C11 | local_jet | fp32 | 4219.8 | B=32, B=256, B=1024, B=4096 |
| C11 | local_jet | fp64 | 3290.2 | B=32, B=256, B=1024 |
| C11 | solver | fp32 | NA | none |
| C11 | solver | fp64 | NA | none |
| C12 | local_op_bgk | fp32 | NA | none |
| C12 | local_op_bgk | fp64 | NA | none |
| C12 | local_op_bgk_scalar | fp32 | NA | none |
| C12 | local_op_bgk_scalar | fp64 | NA | none |
| C12 | local_op_mrt | fp32 | NA | none |
| C12 | local_op_mrt | fp64 | NA | none |
| C12 | local_op_mrt_scalar | fp32 | NA | none |
| C12 | local_op_mrt_scalar | fp64 | NA | none |
| C12 | rollout | fp32 | NA | none |
| C12 | rollout | fp64 | NA | none |
| C12 | spectral_scan | fp32 | NA | K=17x17(pts=3468), K=33x33(pts=13068) |
| C12 | spectral_scan | fp64 | NA | K=17x17(pts=3468), K=33x33(pts=13068) |
| C13 | field_jvp | fp32 | NA | none |
| C13 | field_jvp | fp64 | NA | none |
| C13 | local_jvp | fp32 | NA | none |
| C13 | local_jvp | fp64 | NA | none |
| C13 | rollout | fp32 | NA | none |
| C13 | rollout | fp64 | NA | none |
| C14 | local_op | fp32 | NA | none |
| C14 | local_op | fp64 | NA | none |
| C14 | local_op_scalar | fp32 | NA | none |
| C14 | local_op_scalar | fp64 | 150.1 | B=32 |
| C14 | solver | fp32 | NA | div=20(steps=24), div=40(steps=48) |
| C14 | solver | fp64 | NA | div=20(steps=24), div=40(steps=48), div=80(steps=96) |
| C14 | step | fp32 | NA | none |
| C14 | step | fp64 | NA | none |
| C15 | local_op | fp32 | NA | none |
| C15 | local_op | fp64 | NA | none |
| C15 | local_op_scalar | fp32 | NA | none |
| C15 | local_op_scalar | fp64 | NA | none |
| C15 | solver | fp32 | NA | none |
| C15 | solver | fp64 | NA | none |
| C16 | local_jvp | fp32 | NA | none |
| C16 | local_jvp | fp64 | NA | none |
| C16 | local_jvp_scalar | fp32 | NA | none |
| C16 | local_jvp_scalar | fp64 | NA | none |
| C16 | solver | fp32 | NA | none |
| C16 | solver | fp64 | NA | none |
| C17 | local_jvp | fp32 | NA | none |
| C17 | local_jvp | fp64 | NA | none |
| C17 | local_jvp_scalar | fp32 | NA | none |
| C17 | local_jvp_scalar | fp64 | NA | none |
| C17 | solver | fp32 | NA | none |
| C17 | solver | fp64 | NA | none |
| C18 | local_jvp | fp32 | NA | none |
| C18 | local_jvp | fp64 | NA | none |
| C18 | solver | fp32 | NA | none |
| C18 | solver | fp64 | NA | none |
| C19 | assembly | fp32 | 68.8 | nc=16(dof=34), nc=32(dof=66), nc=64(dof=130) |
| C19 | assembly | fp64 | 69.4 | nc=16(dof=34), nc=32(dof=66), nc=64(dof=130) |
| C19 | local_op | fp32 | 1443.0 | B=32, B=256, B=1024 |
| C19 | local_op | fp64 | 1790.7 | B=32, B=256, B=1024 |
| C19 | local_op_scalar | fp32 | 174.2 | B=32 |
| C19 | local_op_scalar | fp64 | 465.2 | B=32, B=256 |
| C19 | solver | fp32 | 18.3 | nc=16(dof=34) |
| C19 | solver | fp64 | 18.0 | nc=16(dof=34) |
| C20 | local_op | fp32 | NA | none |
| C20 | local_op | fp64 | NA | none |
| C20 | local_op_scalar | fp32 | NA | none |
| C20 | local_op_scalar | fp64 | NA | none |
| C20 | solver | fp32 | 130.4 | n=4(2n=8,b=2.0), n=16(2n=32,b=2.0), n=64(2n=128,b=2.0) |
| C20 | solver | fp64 | 163.4 | n=4(2n=8,b=2.0), n=16(2n=32,b=2.0), n=64(2n=128,b=2.0) |

## 4. Generated Artifacts

- `cross_case_table.csv`, `cross_case_table.md`
- `fig01.{png,svg}` .. `fig12.{png,svg}` (12 figures × PNG 150dpi + SVG)
- `negative_results.md`, `aggregate_summary.md`, `aggregate_meta.json`, `SHA256SUMS.txt`

```text
TEST_RESULT:
  cases_done: 20
  cases_missing: 0
  cases_headline: {"DONE": 14, "DONE-WITH-NEGATIVE": 6}
  table_rows: 1799
  reversal_observations: 134
  reversal_observations_fp64: 76
  negative_rows: 1391
  compile_failures_distinct: 425
```
