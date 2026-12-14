# ADNUM CUDA 基准：20 个传统数值方法自动微分案例（RTX 3090 / A100 实测）

**English.** This directory archives the CUDA lane of ADNUM (tracking issue `cxs503/TensorPlatform#1405`):
20 traditional numerical-method automatic-differentiation cases (`C01`–`C20`, pulled from 9 solver repositories at pinned commits),
benched in FP64 and FP32 with a fixed method ladder (A0 primal / A1 hand-written analytic derivative, original & optimized / A2 finite differences /
A3 native autograd / A4 `vmap(jacrev|jacfwd)` / A5 compiled AD via `torch.compile` + CUDA Graph) on two NVIDIA GPUs:
an RTX 3090 (with the host CPU as baseline) and an A100-PCIE-40GB (CUDA-only lane). All numbers in the tables below are generated from
`cross_case_table.csv`; per-case raw timings (`results.json`, `timings.csv`) are archived byte-for-byte as produced on the hosts.

总任务：`cxs503/TensorPlatform#1405`。SDAA（太初）异构 lane 的结果见 `docs/adnum_sdaa/`。

## 1. 范围

- 案例：`C01`–`C20`，覆盖 9 个求解器仓（`TensorBEM`, `TensorBench`, `TensorDEM`, `TensorDG`, `TensorFEM`, `TensorFVM`, `TensorLBM`, `TensorPhysics`, `TensorSPH`，共 19 个仓@commit 组合）；每个案例给出若干 `kind`
  （`local_*` 单点/单元/格点级导数内核、`solver`/`rollout`/`assembly` 等小尺度整体路径），每个 `kind` 在 4–7 个规模档上测 A0–A5。
- 口径与 SDAA 线完全对齐：**AD 耗时比 = T_AD / T_A1-opt**，**AD 加速比 = T_A1-opt / T_AD**，正反向开销比 = (T_f+T_b)/T_0（仅标量目标一阶路径）。
  `T_AD_best` = A3/A4/A5 中通过精度判据且最快的那个；解析导数 A1 原始/优化两版都保留，公平对照取 `A1-opt`。
- 精度判据只用于标注 `PASS`/`FAIL_ACC`，实测相对误差一律记录在 `results.json`（`rel_err`）。FP32 组仅为信息性，验收以 FP64 为准。

## 2. 硬件与软件栈

| 项 | RTX 3090 lane | A100 lane |
|---|---|---|
| GPU | NVIDIA GeForce RTX 3090（sm_86，82 SM，25.298 GB） | NVIDIA A100-PCIE-40GB（sm_80，108 SM，42.406 GB） |
| GPU 峰值（数据手册，稠密非张量） | FP64 ≈ 0.56 TFLOP/s，FP32 ≈ 35.6 TFLOP/s | FP64 ≈ 9.7 TFLOP/s，FP32 ≈ 19.5 TFLOP/s |
| CPU（同机） | Intel(R) Xeon(R) Silver 4214R CPU @ 2.40GHz，24 线程，33.25 GB | Intel(R) Xeon(R) Gold 6248R CPU @ 3.00GHz，96 线程，270.1 GB |
| 驱动 | 用户态 595.112（NVML 初始化报内核/用户态版本不一致，CUDA 本身正常） | 580.65.06 |
| torch / triton / cuDNN | 2.11.0+cu130 / 3.6.0 / 91900 | 2.12.1+cu130 / 3.7.1 / 92000 |
| Python | 3.12.3 | 3.12.3 |
| TF32 | 关闭（`tf32_matmul=false`，`fp32_matmul_precision=highest`） | 关闭（同左） |
| 设备 | `cpu` + `cuda` | 仅 `cuda`（无 CPU 基线，故 `GPU/CPU`、`Reversal?`、`N*` 列为 NA） |
| 重复次数 | n=7（CPU 慢例按预算自动降档，`note` 标明） | n=5（同上） |
| 运行窗口 | 2026-12-14 03:09 UTC → 2026-12-14 16:27 UTC（累计 8.8 h） | 2026-12-14 10:38 UTC → 2026-12-14 15:38 UTC（累计 3.0 h） |

计时协议（`scripts/adbench.py::measure`）：`torch.cuda.synchronize()` 包围的 `perf_counter` 墙钟；先 1 次探测、1–2 次预热，再独立计时 n 次取中位数；
单次超 60 s（CPU 15 s）只记探测值，总预算超限则降低 n 并在 `note` 注明。

## 3. 目录结构

```
benchmarks/adnum_cuda/
├── README.md                 # 本文件（总表由 _summary/cross_case_table.csv 机器生成）
├── manifests/                # 57 个文件：9 个源仓（19 个仓@commit）的 git ls-tree / sha 清单（两 lane 一致）
├── rtx3090/
│   ├── scripts/              # adbench.py 评测框架、aggregate.py 跨案聚合、run_c01..c20.py 案例适配器、run_full_20cases.sh
│   └── results/
│       ├── C01/ … C20/       # results.json（原始测量）、timings.csv、device_info.json、summary.md、
│       │                     # optimization_before_after.json、SHA256SUMS.txt
│       └── _summary/         # cross_case_table.csv/md、aggregate_summary.md、negative_results.md、fig01–12（png+svg）
└── a100/
    ├── scripts/              # 同上 + run_a100_20cases.sh（CUDA-only lane 编排，含单案重试）
    └── results/              # 同上
```

两 lane 的 `scripts/` 各自自洽：每案 `summary.md` 顶部的复现命令均相对于该 lane 目录（例如 `cd rtx3090 && python scripts/run_c01.py --out results/C01 …`）。

## 4. 总表

### 4.1 案例完成度（headline）

headline 规则：`DONE` = 全部 kind 至少一种 AD 方法通过精度判据且无非通过项；`DONE-WITH-NEGATIVE` = 完成但存在 `FAIL_ACC`/`NO_CONVERGE`/超时等负面结果（逐条见各 lane `_summary/negative_results.md`）。

| Case | Repo@SHA | RTX 3090 lane | A100 lane |
|---|---|---|---|
| C01 | `TensorBench@ed1c2e52cfa7` | DONE-WITH-NEGATIVE | DONE-WITH-NEGATIVE |
| C02 | `TensorFEM@57ced3682405` | DONE | DONE |
| C03 | `TensorFEM@340929e596c4` | DONE-WITH-NEGATIVE | DONE-WITH-NEGATIVE |
| C04 | `TensorFEM@7d401fb3b42e` | DONE-WITH-NEGATIVE | DONE-WITH-NEGATIVE |
| C05 | `TensorFEM@6af55760b531` | DONE | DONE |
| C06 | `TensorFEM@2346ecd07554` | DONE-WITH-NEGATIVE | DONE-WITH-NEGATIVE |
| C07 | `TensorBench@ed1c2e52cfa7` | DONE | DONE |
| C08 | `TensorDG@222292e5ff34` | DONE-WITH-NEGATIVE | DONE-WITH-NEGATIVE |
| C09 | `TensorFVM@f8952c348c82` | DONE | DONE |
| C10 | `TensorDG@54ca5a394bda` | DONE-WITH-NEGATIVE | DONE |
| C11 | `TensorDG@09d1cd250498` | DONE | DONE |
| C12 | `TensorLBM@ec13847a5d5e` | DONE | DONE |
| C13 | `TensorLBM@1649ae2ec096` | DONE | DONE |
| C14 | `TensorDEM@44e2de5f5131` | DONE | DONE |
| C15 | `TensorDEM@aaab03322b07` | DONE | DONE |
| C16 | `TensorSPH@4b926dbb985f` | DONE | DONE |
| C17 | `TensorSPH@55adf778e3ca` | DONE | DONE |
| C18 | `TensorBEM@1f3e7cd75ddf` | DONE | DONE |
| C19 | `TensorFEM@67245e91722d` | DONE | DONE |
| C20 | `TensorPhysics@33c1fafba429` | DONE | DONE |

- RTX 3090 lane：14 DONE / 6 DONE-WITH-NEGATIVE；行状态 OK 9760 / UNSUPPORTED 979 / EXTRAPOLATED 440 / FAIL_ACC 182 / NO_CONVERGE 167 / TIMEOUT 41 / ERROR 18 / OOM 4（共 11591 行，OK 84%）。
- A100 lane：15 DONE / 5 DONE-WITH-NEGATIVE；行状态 OK 3832 / UNSUPPORTED 1354 / ERROR 895 / EXTRAPOLATED 76 / FAIL_ACC 72 / NO_CONVERGE 58 / OOM 4（共 6291 行，OK 61%）。

### 4.2 RTX 3090 lane：CPU vs CUDA（FP64，每案主 `local_*` kind，最大规模档）

`CUDA-AD / CPU-A1` = CPU 手写解析导数耗时 / CUDA 最快 AD 耗时；>1 表示 **GPU 上的 AD 比多核 CPU 上的手写解析导数还快**。
`N*` = CPU A1-opt 耗时 / CUDA AD-best 耗时 首次自下而上穿过 1.0 的规模（线性插值）；`NA` = 全部规模都不反转或一直反转。

| Case | Kind | size | CPU T_A1-opt (ms) | CUDA T_A1-opt (ms) | CUDA T_AD-best (ms, method) | CUDA-AD / CPU-A1 | N* | Reversal? |
|---|---|---:|---:|---:|---|---:|---:|---|
| C01 | `local_op` | 262144 | 19.5 | 0.0504 | 0.0963 (A5) | 202.81× | 32279.9 | False |
| C02 | `local_op` | 262144 | 833 | 2.21 | 2.05 (A5) | 407.07× | NA | False |
| C03 | `local_op` | 262144 | 506 | 2.00 | 8.74 (A5-rev) | 57.87× | NA | False |
| C04 | `local_op` | 262144 | 588 | 1.18 | 1.27 (A5) | 462.30× | NA | False |
| C05 | `local_op` | 262144 | 449 | 1.72 | 41.9 (A5) | 10.71× | NA | False |
| C06 | `local_op` | 262144 | 806 | 118 | 83.7 (A5) | 9.64× | NA | False |
| C07 | `local_jvp` | 262144 | 93.9 | 0.0983 | 0.136 (A5) | 689.47× | 39.4457 | False |
| C08 | `local_jvp` | 262144 | 26.4 | 2.12 | 0.479 (A5) | 55.04× | NA | False |
| C09 | `local_jvp` | 262144 | 83.9 | 0.177 | 0.206 (A5) | 408.11× | NA | False |
| C10 | `local_op_hllc` | 262144 | 2317 | 8.26 | 3.92 (A5) | 591.30× | NA | False |
| C11 | `local_jet` | 262144 | 4.21 | 0.146 | 0.272 (A5) | 15.48× | 3290.16 | False |
| C12 | `local_op_bgk` | 262144 | 333 | 39.4 | 37.0 (A5) | 8.99× | NA | False |
| C13 | `local_jvp` | 262144 | 347 | 0.147 | 0.2 (A5) | 1733.66× | NA | False |
| C14 | `local_op` | 262144 | 103 | 0.419 | 0.951 (A5) | 108.60× | NA | False |
| C15 | `local_op` | 262144 | 634 | 1.28 | 1.88 (A5) | 337.52× | NA | False |
| C16 | `local_jvp` | 2048 | 1337 | 4.71 | 5.62 (A5) | 237.93× | NA | False |
| C17 | `local_jvp` | 2048 | 1305 | 4.87 | 6.37 (A5) | 205.05× | NA | False |
| C18 | `local_jvp` | 1024 | 2208 | 7.05 | 10.4 (A5) | 213.26× | NA | False |
| C19 | `local_op` | 262144 | 27.9 | 0.504 | 10.2 (A5) | 2.74× | 1790.68 | False |
| C20 | `local_op` | 32768 | 132 | 0.779 | 3.61 (A5) | 36.59× | NA | False |

FP32 同口径表：

| Case | Kind | size | CPU T_A1-opt (ms) | CUDA T_A1-opt (ms) | CUDA T_AD-best (ms, method) | CUDA-AD / CPU-A1 | N* | Reversal? |
|---|---|---:|---:|---:|---|---:|---:|---|
| C01 | `local_op` | 262144 | 19.6 | 0.0466 | 0.0531 (A5) | 369.20× | 16435 | False |
| C02 | `local_op` | 262144 | 755 | 0.666 | 0.447 (A5) | 1689.19× | NA | False |
| C03 | `local_op` | 262144 | 441 | 0.37 | 0.598 (A5-rev) | 737.55× | NA | False |
| C04 | `local_op` | 262144 | 501 | 0.591 | 0.456 (A5) | 1098.94× | NA | False |
| C05 | `local_op` | 262144 | 245 | 0.537 | 26.3 (A5) | 9.30× | NA | False |
| C06 | `local_op` | 262144 | 1254 | 61.4 | 55.5 (A5) | 22.62× | NA | False |
| C07 | `local_jvp` | 262144 | 0.598 | 0.076 | 0.118 (A5) | 5.06× | NA | False |
| C08 | `local_jvp` | 262144 | 443 | 0.27 | 0.226 (A5) | 1956.53× | NA | False |
| C09 | `local_jvp` | 262144 | 79.0 | 0.107 | 0.148 (A5) | 535.35× | NA | False |
| C10 | `local_op_hllc` | 262144 | 2188 | 0.65 | 0.748 (A5) | 2925.03× | NA | False |
| C11 | `local_jet` | 262144 | 148 | 0.0908 | 0.165 (A5) | 900.28× | 4219.78 | False |
| C12 | `local_op_bgk` | 262144 | 257 | 5.48 | 13.1 (A5) | 19.66× | NA | False |
| C13 | `local_jvp` | 262144 | 410 | 0.0975 | 0.146 (A5) | 2816.88× | NA | False |
| C14 | `local_op` | 262144 | 110 | 0.0921 | 0.183 (A5) | 603.52× | NA | False |
| C15 | `local_op` | 262144 | 627 | 0.21 | 0.239 (A5) | 2621.47× | NA | False |
| C16 | `local_jvp` | 2048 | 1027 | 1.12 | 1.14 (A5) | 900.68× | NA | False |
| C17 | `local_jvp` | 2048 | 856 | 0.364 | 0.478 (A5) | 1792.49× | NA | False |
| C18 | `local_jvp` | 1024 | 1449 | 2.04 | 2.04 (A5) | 708.64× | NA | False |
| C19 | `local_op` | 262144 | 8.83 | 0.134 | 1.06 (A5) | 8.33× | 1443.04 | False |
| C20 | `local_op` | 32768 | 92.1 | 0.535 | 1.93 (A5) | 47.61× | NA | False |

### 4.3 跨架构：A100 / RTX 3090（CUDA，每案主 `local_*` kind，两 lane 共有的最大规模档）

`A100/3090` = T_3090 / T_A100（>1 表示 A100 更快）。注意两 lane 的 torch 版本不同（2.11.0+cu130 vs 2.12.1+cu130），该差异与硬件差异混在一起，见 §5 第 5 条。

FP64：

| Case | Kind | size | 3090 T_A1-opt (ms) | 3090 T_AD-best (ms, method) | 3090 AD/A1 | A100 T_A1-opt (ms) | A100 T_AD-best (ms, method) | A100 AD/A1 | A100/3090 A1-opt | A100/3090 AD-best |
|---|---|---:|---:|---|---:|---:|---|---:|---:|---:|
| C01 | `local_op` | 262144 | 0.0504 | 0.0963 (A5) | 0.52× | 0.0415 | — | NA | 1.21× | NA |
| C02 | `local_op` | 262144 | 2.21 | 2.05 (A5) | 1.08× | 2.81 | — | NA | 0.79× | NA |
| C03 | `local_op` | 262144 | 2.00 | 8.74 (A5-rev) | 0.23× | 2.18 | — | NA | 0.92× | NA |
| C04 | `local_op` | 262144 | 1.18 | 1.27 (A5) | 0.93× | 1.04 | — | NA | 1.13× | NA |
| C05 | `local_op` | 262144 | 1.72 | 41.9 (A5) | 0.04× | 3.78 | — | NA | 0.46× | NA |
| C06 | `local_op` | 262144 | 118 | 83.7 (A5) | 1.41× | 49.6 | 52.8 (A5) | 0.94× | 2.38× | 1.59× |
| C07 | `local_jvp` | 262144 | 0.0983 | 0.136 (A5) | 0.72× | 0.0992 | 0.0892 (A5) | 1.11× | 0.99× | 1.53× |
| C08 | `local_jvp` | 262144 | 2.12 | 0.479 (A5) | 4.43× | 0.619 | 0.521 (A5) | 1.19× | 3.43× | 0.92× |
| C09 | `local_jvp` | 262144 | 0.177 | 0.206 (A5) | 0.86× | 0.13 | 0.385 (A5) | 0.34× | 1.36× | 0.53× |
| C10 | `local_op_hllc` | 262144 | 8.26 | 3.92 (A5) | 2.11× | — | — | NA | NA | NA |
| C11 | `local_jet` | 262144 | 0.146 | 0.272 (A5) | 0.54× | 0.0948 | 0.178 (A5) | 0.53× | 1.54× | 1.53× |
| C12 | `local_op_bgk` | 262144 | 39.4 | 37.0 (A5) | 1.06× | 7.92 | — | NA | 4.97× | NA |
| C13 | `local_jvp` | 262144 | 0.147 | 0.2 (A5) | 0.73× | 0.1 | 0.138 (A5) | 0.72× | 1.46× | 1.45× |
| C14 | `local_op` | 262144 | 0.419 | 0.951 (A5) | 0.44× | 0.294 | — | NA | 1.42× | NA |
| C15 | `local_op` | 262144 | 1.28 | 1.88 (A5) | 0.68× | 0.964 | — | NA | 1.33× | NA |
| C16 | `local_jvp` | 2048 | 4.71 | 5.62 (A5) | 0.84× | 1.43 | 1.34 (A5) | 1.07× | 3.29× | 4.18× |
| C17 | `local_jvp` | 2048 | 4.87 | 6.37 (A5) | 0.77× | 0.554 | 0.679 (A5) | 0.82× | 8.79× | 9.38× |
| C18 | `local_jvp` | 1024 | 7.05 | 10.4 (A5) | 0.68× | 2.15 | 2.43 (A5) | 0.89× | 3.28× | 4.26× |
| C19 | `local_op` | 262144 | 0.504 | 10.2 (A5) | 0.05× | 0.634 | — | NA | 0.79× | NA |
| C20 | `local_op` | 32768 | 0.779 | 3.61 (A5) | 0.22× | 0.73 | — | NA | 1.07× | NA |

FP32：

| Case | Kind | size | 3090 T_A1-opt (ms) | 3090 T_AD-best (ms, method) | 3090 AD/A1 | A100 T_A1-opt (ms) | A100 T_AD-best (ms, method) | A100 AD/A1 | A100/3090 A1-opt | A100/3090 AD-best |
|---|---|---:|---:|---|---:|---:|---|---:|---:|---:|
| C01 | `local_op` | 262144 | 0.0466 | 0.0531 (A5) | 0.88× | 0.0436 | — | NA | 1.07× | NA |
| C02 | `local_op` | 262144 | 0.666 | 0.447 (A5) | 1.49× | 1.88 | — | NA | 0.35× | NA |
| C03 | `local_op` | 262144 | 0.37 | 0.598 (A5-rev) | 0.62× | 1.28 | — | NA | 0.29× | NA |
| C04 | `local_op` | 262144 | 0.591 | 0.456 (A5) | 1.30× | 0.972 | — | NA | 0.61× | NA |
| C05 | `local_op` | 262144 | 0.537 | 26.3 (A5) | 0.02× | 2.38 | — | NA | 0.23× | NA |
| C06 | `local_op` | 262144 | 61.4 | 55.5 (A5) | 1.11× | 14.7 | 46.4 (A5) | 0.32× | 4.19× | 1.19× |
| C07 | `local_jvp` | 262144 | 0.076 | 0.118 (A5) | 0.64× | 0.0957 | 0.137 (A5) | 0.70× | 0.79× | 0.86× |
| C08 | `local_jvp` | 262144 | 0.27 | 0.226 (A5) | 1.19× | 0.322 | 0.213 (A5) | 1.51× | 0.84× | 1.06× |
| C09 | `local_jvp` | 262144 | 0.107 | 0.148 (A5) | 0.72× | 0.164 | 0.138 (A5) | 1.19× | 0.65× | 1.07× |
| C10 | `local_op_hllc` | 262144 | 0.65 | 0.748 (A5) | 0.87× | — | — | NA | NA | NA |
| C11 | `local_jet` | 262144 | 0.0908 | 0.165 (A5) | 0.55× | 0.0954 | 0.151 (A5) | 0.63× | 0.95× | 1.09× |
| C12 | `local_op_bgk` | 262144 | 5.48 | 13.1 (A5) | 0.42× | 6.79 | — | NA | 0.81× | NA |
| C13 | `local_jvp` | 262144 | 0.0975 | 0.146 (A5) | 0.67× | 0.0983 | 0.141 (A5) | 0.69× | 0.99× | 1.03× |
| C14 | `local_op` | 262144 | 0.0921 | 0.183 (A5) | 0.50× | 0.195 | — | NA | 0.47× | NA |
| C15 | `local_op` | 262144 | 0.21 | 0.239 (A5) | 0.88× | 0.799 | — | NA | 0.26× | NA |
| C16 | `local_jvp` | 2048 | 1.12 | 1.14 (A5) | 0.98× | 0.834 | 0.873 (A5) | 0.96× | 1.34× | 1.31× |
| C17 | `local_jvp` | 2048 | 0.364 | 0.478 (A5) | 0.76× | 0.321 | 0.387 (A5) | 0.83× | 1.13× | 1.23× |
| C18 | `local_jvp` | 1024 | 2.04 | 2.04 (A5) | 1.00× | 1.72 | 1.99 (A5) | 0.86× | 1.19× | 1.03× |
| C19 | `local_op` | 262144 | 0.134 | 1.06 (A5) | 0.13× | 0.471 | — | NA | 0.28× | NA |
| C20 | `local_op` | 32768 | 0.535 | 1.93 (A5) | 0.28× | 0.544 | — | NA | 0.98× | NA |

## 5. 主要发现

1. **GPU 上的 AD 已经全面快过 CPU 上的手写解析导数（最大规模档）。** 3090 lane FP64 下 20/20 案例的 `CUDA-AD / CPU-A1` > 1
   （2.74×–1734×，表 4.2）。
   但**小问题反转是真的**：3090 lane 共 134 个（案例, kind, 精度, 规模）行出现 CUDA AD-best 慢于 CPU A1-opt（FP64 76 行），全部出现在各案例的小规模档或 `assembly`/`solver` 等整体路径的小网格；
   主 `local_*` kind 的临界规模 N* 例如 C01≈32.3k, C07≈39, C11≈3.3k, C19≈1.8k。GPU 并行度吃不满时启动开销占主导，这类内核应留在 CPU。
2. **编译版 AD（A5）几乎是唯一值得用的 AD 路径。** 3090 lane CUDA 行中 AD-best 为 A5 的占 870/880，
   A100 lane 365/374（其余为编译失败后退回的 A4）。
   中位增益：A4（`vmap` 批处理）相对 A3（逐样本 `autograd.grad`）1030× / 295×；A5 相对 A4 11.7× / 9.3×（3090 / A100）。
3. **AD 对比手写解析导数：GPU 上多数案例解析导数仍更快，但差距在可接受范围，少数案例 AD 反超。** 3090 lane 最大规模档 FP64 下 AD-best 快于 A1-opt 的案例 5/20（C02, C06, C08, C10, C12），
   FP32 下 5/20（C02, C04, C06, C08, C18）。解析导数优势最大的案例：C05（AD/A1=0.04×）, C19（AD/A1=0.05×）, C20（AD/A1=0.22×）, C03（AD/A1=0.23×）——这些内核的梯度有廉价的闭式表达式，Hessian/正反向路径相对昂贵。
4. **A100 对 3090：FP64 多数占优，FP32 多数落后。** FP64 A1-opt 中位 1.36×（0.46×–8.8×，n=19，14/19 案 A100 更快，C02, C03, C05, C07, C19 更慢），中位与显存带宽比（~1.66×）相符——多数 `local_*` 内核是访存受限的；
   计算密集型内核（C17 SPH 邻居列表 8.8×、C08 DG 限制器 3.4×、C12 LBM 碰撞 5.0×）才吃到 FP64 峰值差（~17×）的一小部分。
   FP32 中位仅 0.81×，14/19 案 A100 更慢（3090 的 FP32 峰值是 A100 的 1.8 倍），只有 C06（4.2×）等计算密集案例例外。
5. **torch 2.12.1 的 `vmap` 回归吞掉了 A100 lane 的大半 AD 覆盖。** A100 lane 共 895 行 ERROR，其中 724 行来自 `vmap(grad)`/`vmap(jvp)` 路径
   （`Cannot access data pointer of Tensor that doesn't have storage`、`InferenceMode::is_enabled() && primal.is_inference() …`、`Cannot access storage of TensorWrapper`），
   这些路径在 3090 lane 的 torch 2.11.0+cu130 上全部正常（同类报错 0 行）。结果是 A100 lane 在最大规模档 11/20 案例 AD-best 为 NA（C10 的最大规模档还因参考导数路径报错整档缺失），
   去重后的 `torch.compile` 失败 2241 条（其中 "fake tensor call" 1587 条）vs 3090 lane 425 条（254 条）。**这是工具链缺口，不是 A100 的硬件限制**；A100 lane 的 `A100/3090 AD-best` 列只在那 9 个两 lane 都有 AD-best 的案例上有意义。
6. **CUDA 上的解析导数本身就比 CPU 快 1–2 个数量级。** 3090 lane FP64 最大规模档 `CPU A1-opt / CUDA A1-opt` 中位 274×（表 4.2 第 4、5 列），
   所以"把求解器搬上 GPU"的收益首先来自解析导数的 GPU 化，AD 的收益在于免去手写。

## 6. 局限与注意事项

- **两 lane 的 torch 版本不同**（2.11.0+cu130 vs 2.12.1+cu130），§4.3 的跨架构比值混入了工具链差异；A100 lane 的 AD 覆盖缺口见 §5 第 5 条。
- **A100 lane 无 CPU 基线**：其 `_summary/aggregate_summary.md` 中 `GPU/CPU`、`Reversal?`、`N*` 全为 NA，"反转计数 0"不代表无反转。
- **单次运行、单机、非隔离环境**：每 lane 一轮完整跑；宿主机有其它负载（`loadavg` 记录在各案 `device_info.json`），n=5–7 的中位数不足以消除系统噪声，小于 ~10% 的差异不要解读。
- 3090 主机 NVML 初始化失败（内核/用户态驱动版本不一致），驱动版本以用户态库为准；GPU 计时不受影响。
- `EXTRAPOLATED` 状态 = 单次全量太慢，用子集样本线性外推，数值带 `note` 标注；`UNSUPPORTED` = 方法在该案例/设备不可用（含全部 A5 加速候选失败）；`TIMEOUT`/`OOM` 如实记录。
- `device_info.json`/`results.json` 中的 `harness: adbench-3090-v2.2` 是测量时的历史版本号（两条 lane 用的是同一份框架代码，名字里的 "3090" 只是历史标签）；`summary.md`、`optimization_before_after.json`、`SHA256SUMS.txt` 事后用 `adbench-v2.3`（硬件文案由 `device_info.json` 推导）离线重渲染，**原始测量文件逐字节未改**。
- FP32 组仅为信息性；`FAIL_ACC` 阈值见 `scripts/adbench.py::TOL`。

## 7. 溯源与完整性

- 源码钉死：`manifests/` 给出 9 个仓（19 个 commit）的 `git ls-tree -r` 清单（`.tree`/`.lstree.gz`）与 40 位 SHA（`.sha`）；各案 `results.json.meta` 记录 `repo@sha`，评测时 `use_source()` 校验 SHA 不符即拒跑。
- 原始测量：每案 `SHA256SUMS.txt` 覆盖 `results.json`/`timings.csv`/`device_info.json`；每 lane `_summary/SHA256SUMS.txt`（29 / 29 条）覆盖聚合产物本身。
- 本目录共 409 个文件；归档前已去除内网地址、宿主机账号与凭据路径，脚本中的路径全部相对于所在目录。
- 发布时原始测量文件与宿主机上的文件逐字节一致（两 lane 各 60 个 `results.json`/`timings.csv`/`device_info.json` 比对 SHA256 通过）。

## 8. 复现

```bash
# RTX 3090 lane（CPU + CUDA）
cd rtx3090
ln -s ../manifests manifests                        # pull_sources.py 读 lane 根目录的 manifests/
python scripts/pull_sources.py                      # 按 manifests 拉取各仓钉死 commit 的源码到 sources/
python scripts/run_full_20cases.sh                  # 20 案顺序跑；每案写 results/CXX
python scripts/aggregate.py --results results       # 生成 results/_summary/

# A100 lane（CUDA-only）
cd a100 && python scripts/run_a100_20cases.sh && python scripts/aggregate.py --results results

# 单案（每案 summary.md 顶部给出该案精确的复现命令）
python scripts/run_c01.py --out results/C01 --devices cpu cuda --dtypes fp64 fp32 --reps 7 --sizes 32 256 1024 4096 16384 65536 262144

# 只重渲染汇总（不重新计时）
python scripts/resummarize.py results
```

依赖：`torch`（CUDA 版）、`triton`（A5 需要）；实测 Python 3.12.3。`sources/` 目录（各仓源码）不随本目录分发。

## 9. 相关 lane

- SDAA（太初）异构 lane：`docs/adnum_sdaa/`（权威登记表 `docs/adnum_sdaa/registry/summary.md`，20 案例 commit 核验、统一评测框架、真实 SDAA 算子基线）。
- 总任务：`cxs503/TensorPlatform#1405`。
