# ADNUM NVIDIA A100-PCIE-40GB CUDA Lane — Cross-Case Aggregation Summary

- Generated UTC: `2026-12-14T16:41:53+00:00`
- Results directory: `results`
- Hardware snapshot: `HW: NVIDIA A100-PCIE-40GB (CUDA-only lane, no CPU baseline) | 2.12.1+cu130`
- Reversal definition: `CUDA T_AD_best > CPU T_A1_opt`; `N*` = linear-interpolated size where `CPU T_A1_opt / CUDA T_AD_best` first crosses `1.0` from below (`NA` if never reversed or never exits reversal). 本 lane 仅跑 CUDA，无 CPU 基线，故 `GPU/CPU`、`Reversal?`、`N*` 列全为 NA，反转计数 0 不代表「无反转」。
- Forward+backward overhead ratio: `(T_f + T_b) / T_0 = T(A4g-rev or A5g-rev) / T(A0g)` (aligned with `adbench.py::summarize`).

## 1. Completed Cases

| Case | Repo@SHA | Headline | Rows | OK | Neg | Compile Fails | Wall (s) |
|---|---|---|---:|---:|---:|---:|---:|
| C01 | `TensorBench@ed1c2e52cfa7` | **DONE-WITH-NEGATIVE** | 384 | 174 | 210 | 167 | 156.9 |
| C02 | `TensorFEM@57ced3682405` | **DONE** | 392 | 146 | 246 | 168 | 220.3 |
| C03 | `TensorFEM@340929e596c4` | **DONE-WITH-NEGATIVE** | 292 | 147 | 145 | 384 | 262.8 |
| C04 | `TensorFEM@7d401fb3b42e` | **DONE-WITH-NEGATIVE** | 392 | 167 | 225 | 196 | 908.6 |
| C05 | `TensorFEM@6af55760b531` | **DONE** | 412 | 155 | 257 | 167 | 312.2 |
| C06 | `TensorFEM@2346ecd07554` | **DONE-WITH-NEGATIVE** | 384 | 300 | 74 | 14 | 1093.7 |
| C07 | `TensorBench@ed1c2e52cfa7` | **DONE** | 336 | 278 | 48 | 0 | 374.4 |
| C08 | `TensorDG@222292e5ff34` | **DONE-WITH-NEGATIVE** | 336 | 282 | 44 | 0 | 1120.6 |
| C09 | `TensorFVM@f8952c348c82` | **DONE** | 308 | 262 | 36 | 1 | 574.3 |
| C10 | `TensorDG@54ca5a394bda` | **DONE** | 148 | 69 | 79 | 19 | 150.5 |
| C11 | `TensorDG@09d1cd250498` | **DONE** | 252 | 200 | 42 | 0 | 321.8 |
| C12 | `TensorLBM@ec13847a5d5e` | **DONE** | 476 | 278 | 198 | 334 | 437.1 |
| C13 | `TensorLBM@1649ae2ec096` | **DONE** | 294 | 252 | 32 | 0 | 510.5 |
| C14 | `TensorDEM@44e2de5f5131` | **DONE** | 324 | 150 | 174 | 168 | 198.1 |
| C15 | `TensorDEM@aaab03322b07` | **DONE** | 324 | 155 | 169 | 233 | 235.7 |
| C16 | `TensorSPH@4b926dbb985f` | **DONE** | 215 | 181 | 28 | 4 | 1513.3 |
| C17 | `TensorSPH@55adf778e3ca` | **DONE** | 216 | 182 | 28 | 2 | 1026.4 |
| C18 | `TensorBEM@1f3e7cd75ddf` | **DONE** | 194 | 179 | 11 | 50 | 1090.7 |
| C19 | `TensorFEM@67245e91722d` | **DONE** | 364 | 170 | 194 | 169 | 229.9 |
| C20 | `TensorPhysics@33c1fafba429` | **DONE** | 248 | 105 | 143 | 165 | 162.5 |

## 2. 未完成案例（Missing / Incomplete）

| Case | Reason |
|---|---|
| — | 全部 20 案例已完成 |

## 3. Reversal Observations & Critical Scale N*

- Reversal rows (all dtypes): **0** (FP64: **0**)

| Case | Kind | Dtype | N* (linear interp) | Reversed Sizes |
|---|---|---|---:|---|
| — | — | — | NA | — |

## 4. Generated Artifacts

- `cross_case_table.csv`, `cross_case_table.md`
- `fig01.{png,svg}` .. `fig12.{png,svg}` (12 figures × PNG 150dpi + SVG)
- `negative_results.md`, `aggregate_summary.md`, `aggregate_meta.json`, `SHA256SUMS.txt`

```text
TEST_RESULT:
  cases_done: 20
  cases_missing: 0
  cases_headline: {"DONE": 15, "DONE-WITH-NEGATIVE": 5}
  table_rows: 872
  reversal_observations: 0
  reversal_observations_fp64: 0
  negative_rows: 2383
  compile_failures_distinct: 2241
```
