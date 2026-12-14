# C10 — 1D Compressible Euler DG Linearization (Physical/HLLC/DG-JVP/RK3) (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorDG` @ `54ca5a394bda`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：792（OK=706, 异常/负面=46）
- FP64 全方法相对解析参考最大误差：`5.847e-10`

## 摘要 / Abstract
本目录记录 `C10` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C10` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op_phys` / `local_op_hllc`：`size=B` 为独立状态/界面样本数（与 `benchmarks/adnum_c10.py` 同一采样分布）；原仓 `physical_flux_jacobian`/`hllc_flux_jacobian` 按设计强制 FP64，在 FP32 下调用 `A1-orig` 如实得到 `UNSUPPORTED`；`A1-opt` 为闭式 1D Euler 雅科夫与 `_hllc_analytic`（去除主机同步校验，FP64/FP32 与 CPU/CUDA 通用）；`*_scalar` 使用代理目标 `J=0.5*||F||^2` 评正反向开销比；
- `dg_jvp`：`size=9*N` 为周期 P2（3 模态 × 3 守恒量 × N 单元）总自由度，与 `benchmarks/adnum_c10.py` 规模档一致；`A1-orig`/`A4-orig` 为原仓 `dg_rhs_jvp`（FP32 下如实 `UNSUPPORTED`），`A1-opt`/`A4`/`A5` 预计算 Gauss-Legendre 模态算子并去除主机同步；
- `rollout`：`size=9*N` 为 20 步周期声波 P2 SSP-RK3 切线性推进（固定步长 `dt`，所有方法执行完全相同的三阶 RK 步序列）；
- FP32 组单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dg_jvp | cpu/fp32 | N=24(dof=216) | 1.300ms | — | 3.018ms (A1-opt) | 3.538ms | — | 13.153ms (A4) | — (—) | 4.36x | 4.36x | — | — |
| dg_jvp | cpu/fp32 | N=192(dof=1728) | 13.888ms | — | 12.715ms (A1-opt) | 23.995ms | — | 25.359ms (A4) | — (—) | 1.99x | 1.99x | — | — |
| dg_jvp | cpu/fp32 | N=1536(dof=13824) | 3.262ms | — | 23.999ms (A1-opt) | 23.995ms | — | 29.348ms (A4) | — (—) | 1.22x | 1.22x | — | — |
| dg_jvp | cpu/fp32 | N=8192(dof=73728) | 92.215ms | — | 1.379s (A1-opt) | 0.223s | — | 0.227s (A4) | — (—) | 0.16x | 0.16x | — | — |
| dg_jvp | cpu/fp64 | N=24(dof=216) | 1.254ms | 4.496ms | 2.971ms (A1-opt) | 2.544ms | — | 12.936ms (A4) | — (—) | 4.35x | 4.35x | — | — |
| dg_jvp | cpu/fp64 | N=192(dof=1728) | 11.994ms | 19.433ms | 13.068ms (A1-opt) | 26.639ms | — | 31.457ms (A4-orig) | — (—) | 2.41x | 2.41x | — | — |
| dg_jvp | cpu/fp64 | N=1536(dof=13824) | 16.018ms | 59.904ms | 26.803ms (A1-opt) | 24.006ms | — | 29.329ms (A4) | — (—) | 1.09x | 1.09x | — | — |
| dg_jvp | cpu/fp64 | N=8192(dof=73728) | 83.987ms | 1.712s | 22.899ms (A1-opt) | 25.396ms | — | 0.225s (A4) | — (—) | 9.82x | 9.82x | — | — |
| dg_jvp | cuda/fp32 | N=24(dof=216) | 2.285ms | — | 5.491ms (A1-opt) | 4.667ms | — | 18.359ms (A4) | 0.713ms (A5) | 0.13x | 0.13x | — | 25.76x |
| dg_jvp | cuda/fp32 | N=192(dof=1728) | 2.309ms | — | 5.388ms (A1-opt) | 4.732ms | — | 18.673ms (A4) | 0.731ms (A5) | 0.14x | 0.14x | — | 25.53x |
| dg_jvp | cuda/fp32 | N=1536(dof=13824) | 2.329ms | — | 5.359ms (A1-opt) | 4.696ms | — | 18.784ms (A4) | 1.052ms (A5) | 0.20x | 0.20x | — | 17.85x |
| dg_jvp | cuda/fp32 | N=8192(dof=73728) | 2.343ms | — | 5.397ms (A1-opt) | 4.709ms | — | 18.569ms (A4) | 0.736ms (A5) | 0.14x | 0.14x | — | 25.22x |
| dg_jvp | cuda/fp64 | N=24(dof=216) | 2.283ms | 8.155ms | 5.343ms (A1-opt) | 4.666ms | — | 18.336ms (A4) | 0.734ms (A5) | 0.14x | 0.14x | — | 24.98x |
| dg_jvp | cuda/fp64 | N=192(dof=1728) | 2.261ms | 8.223ms | 5.454ms (A1-opt) | 4.647ms | — | 18.253ms (A4) | 0.745ms (A5) | 0.14x | 0.14x | — | 24.49x |
| dg_jvp | cuda/fp64 | N=1536(dof=13824) | 2.283ms | 8.122ms | 5.541ms (A1-opt) | 4.693ms | — | 18.027ms (A4) | 0.735ms (A5) | 0.13x | 0.13x | — | 24.52x |
| dg_jvp | cuda/fp64 | N=8192(dof=73728) | 2.334ms | 8.229ms | 5.346ms (A1-opt) | 4.776ms | — | 18.740ms (A4) | 1.053ms (A5) | 0.20x | 0.20x | — | 17.79x |
| local_op_hllc | cpu/fp32 | B=32 | 1.235ms | — | 2.047ms (A1-opt) | 10.025ms | 0.159s | 6.904ms (A4-rev) | — (—) | 3.37x | 3.37x | 23.1x | — |
| local_op_hllc | cpu/fp32 | B=256 | 11.996ms | — | 11.975ms (A1-opt) | 12.661ms | 1.266s | 15.787ms (A4-fwd) | — (—) | 1.32x | 1.32x | 80.2x | — |
| local_op_hllc | cpu/fp32 | B=1024 | 11.990ms | — | 14.158ms (A1-opt) | 0.155s | 5.118s | 25.330ms (A4-rev) | — (—) | 1.79x | 1.79x | 202.1x | — |
| local_op_hllc | cpu/fp32 | B=4096 | 16.275ms | — | 10.112ms (A1-opt) | 21.430ms | 20.261s | 0.130s (A4-fwd) | — (—) | 12.86x | 12.86x | 155.8x | — |
| local_op_hllc | cpu/fp32 | B=16384 | 71.004ms | — | 16.713ms (A1-opt) | 39.019ms | 81.047s | 1.569s (A4-fwd) | — (—) | 93.87x | 93.87x | 51.7x | — |
| local_op_hllc | cpu/fp32 | B=65536 | 6.171ms | — | 2.169s (A1-opt) | 86.684ms | 322.087s | 62.039ms (A4-rev) | — (—) | 0.03x | 0.03x | 5191.7x | — |
| local_op_hllc | cpu/fp32 | B=262144 | 12.309ms | — | 2.188s (A1-opt) | 0.184s | 1289.637s | 2.726s (A4-fwd) | — (—) | 1.25x | 1.25x | 473.1x | — |
| local_op_hllc | cpu/fp64 | B=32 | 0.673ms | 2.189ms | 1.936ms (A1-opt) | 8.576ms | 0.149s | 6.627ms (A4-rev) | — (—) | 3.42x | 3.42x | 22.5x | — |
| local_op_hllc | cpu/fp64 | B=256 | 13.006ms | 12.191ms | 3.187ms (A1-opt) | 12.930ms | 1.241s | 27.100ms (A4-fwd) | — (—) | 8.50x | 8.50x | 45.8x | — |
| local_op_hllc | cpu/fp64 | B=1024 | 11.994ms | 24.171ms | 13.263ms (A1-opt) | 49.765ms | 4.784s | 21.915ms (A4-rev) | — (—) | 1.65x | 1.65x | 218.3x | — |
| local_op_hllc | cpu/fp64 | B=4096 | 24.104ms | 0.145s | 99.985ms (A1-opt) | 0.163s | 19.277s | 0.129s (A4-fwd) | — (—) | 1.29x | 1.29x | 149.4x | — |
| local_op_hllc | cpu/fp64 | B=16384 | 4.215ms | 1.212s | 1.269s (A1-opt) | 1.028s | 79.088s | 38.651ms (A4-rev) | — (—) | 0.03x | 0.03x | 2046.2x | — |
| local_op_hllc | cpu/fp64 | B=65536 | 10.328ms | 67.841ms | 2.203s (A1-opt) | — | 309.629s | 0.479s (A4-rev) | — (—) | 0.22x | 0.22x | 645.9x | — |
| local_op_hllc | cpu/fp64 | B=262144 | 31.823ms | 2.644s | 2.317s (A1-opt) | 8.381s | 1309.701s | 0.826s (A4-rev) | — (—) | 0.36x | 0.36x | 1586.4x | — |
| local_op_hllc | cuda/fp32 | B=32 | 1.604ms | — | 0.240ms (A1-opt-c) | 19.907ms | 0.503s | 13.595ms (A4-rev) | 0.468ms (A5) | 1.95x | 0.11x | 37.0x | 29.07x |
| local_op_hllc | cuda/fp32 | B=256 | 1.636ms | — | 0.240ms (A1-opt-c) | 21.848ms | 4.901s | 17.154ms (A4-fwd) | 0.464ms (A5) | 1.93x | 0.08x | 285.7x | 36.96x |
| local_op_hllc | cuda/fp32 | B=1024 | 1.617ms | — | 0.246ms (A1-opt-c) | 20.467ms | 21.642s | 17.526ms (A4-fwd) | 0.473ms (A5) | 1.92x | 0.11x | 1234.8x | 37.04x |
| local_op_hllc | cuda/fp32 | B=4096 | 1.625ms | — | 0.240ms (A1-opt-c) | 20.281ms | 67.862s | 17.667ms (A4-fwd) | 0.480ms (A5) | 2.00x | 0.11x | 3841.2x | 36.83x |
| local_op_hllc | cuda/fp32 | B=16384 | 1.618ms | — | 0.252ms (A1-opt-c) | 20.417ms | 356.691s | 17.859ms (A4-fwd) | 0.493ms (A5) | 1.96x | 0.12x | 19972.3x | 36.19x |
| local_op_hllc | cuda/fp32 | B=65536 | 1.641ms | — | 0.466ms (A1-opt-c) | 20.307ms | 1307.327s | 17.352ms (A4-fwd) | 0.494ms (A5) | 1.06x | 0.12x | 75341.3x | 35.14x |
| local_op_hllc | cuda/fp32 | B=262144 | 1.713ms | — | 0.650ms (A1-opt-c) | 20.399ms | 4675.816s | 18.190ms (A4-fwd) | 0.748ms (A5) | 1.15x | 0.13x | 257048.7x | 24.32x |
| local_op_hllc | cuda/fp64 | B=32 | 1.616ms | 4.760ms | 0.236ms (A1-opt-c) | 19.918ms | 0.596s | 17.834ms (A4-fwd) | 0.708ms (A5) | 3.00x | 0.17x | 33.4x | 25.20x |
| local_op_hllc | cuda/fp64 | B=256 | 1.627ms | 5.013ms | 0.242ms (A1-opt-c) | 20.166ms | 4.896s | 17.469ms (A4-fwd) | 0.469ms (A5) | 1.94x | 0.11x | 280.3x | 37.29x |
| local_op_hllc | cuda/fp64 | B=1024 | 1.716ms | 4.881ms | 0.241ms (A1-opt-c) | 20.278ms | 20.023s | 13.292ms (A4-rev) | 0.480ms (A5) | 1.99x | 0.11x | 1506.3x | 27.71x |
| local_op_hllc | cuda/fp64 | B=4096 | 1.620ms | 4.804ms | 0.344ms (A1-opt-c) | 20.300ms | 46.783s | 12.549ms (A4-rev) | 0.483ms (A5) | 1.41x | 0.11x | 3728.0x | 25.98x |
| local_op_hllc | cuda/fp64 | B=16384 | 1.635ms | 5.016ms | 0.916ms (A1-opt-c) | 24.517ms | 325.833s | 17.773ms (A4-fwd) | 0.675ms (A5) | 0.74x | 0.16x | 18332.7x | 26.33x |
| local_op_hllc | cuda/fp64 | B=65536 | 1.616ms | 4.928ms | 2.219ms (A1-opt-c) | — | 1256.550s | 18.040ms (A4-fwd) | 1.361ms (A5) | 0.61x | 0.32x | 69653.3x | 13.26x |
| local_op_hllc | cuda/fp64 | B=262144 | 1.740ms | 12.085ms | 8.259ms (A1-opt-c) | 20.809ms | 5362.794s | 20.089ms (A4-rev) | 3.919ms (A5) | 0.47x | 0.36x | 266953.0x | 5.13x |
| local_op_hllc_scalar | cpu/fp32 | B=32 | 0.775ms | — | — | — | — | 3.140ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=256 | 11.985ms | — | — | — | — | 4.242ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=1024 | 12.000ms | — | — | — | — | 10.020ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=4096 | 13.275ms | — | — | — | — | 22.309ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=16384 | 9.469ms | — | — | — | — | 0.652s (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=65536 | 5.890ms | — | — | — | — | 26.216ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=262144 | 9.923ms | — | — | — | — | 59.690ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=32 | 0.696ms | — | — | — | — | 2.988ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=256 | 12.567ms | — | — | — | — | 16.005ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=1024 | 11.997ms | — | — | — | — | 12.000ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=4096 | 12.036ms | — | — | — | — | 21.132ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=16384 | 4.307ms | — | — | — | — | 0.628s (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=65536 | 0.285s | — | — | — | — | 0.607s (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=262144 | 0.831s | — | — | — | — | 0.414s (A4g-rev) | — (—) | — | — | — | — |
| local_op_hllc_scalar | cuda/fp32 | B=32 | 1.672ms | — | — | — | — | 10.342ms (A4g-rev) | 0.702ms (A5g-rev) | — | — | — | 14.72x |
| local_op_hllc_scalar | cuda/fp32 | B=256 | 1.670ms | — | — | — | — | 14.033ms (A4g-rev) | 0.785ms (A5g-rev) | — | — | — | 17.87x |
| local_op_hllc_scalar | cuda/fp32 | B=1024 | 1.704ms | — | — | — | — | 11.335ms (A4g-rev) | 0.793ms (A5g-rev) | — | — | — | 14.29x |
| local_op_hllc_scalar | cuda/fp32 | B=4096 | 1.690ms | — | — | — | — | 12.260ms (A4g-rev) | 0.804ms (A5g-rev) | — | — | — | 15.25x |
| local_op_hllc_scalar | cuda/fp32 | B=16384 | 1.725ms | — | — | — | — | 12.902ms (A4g-rev) | 0.849ms (A5g-rev) | — | — | — | 15.20x |
| local_op_hllc_scalar | cuda/fp32 | B=65536 | 1.714ms | — | — | — | — | 13.073ms (A4g-rev) | 1.068ms (A5g-rev) | — | — | — | 12.24x |
| local_op_hllc_scalar | cuda/fp32 | B=262144 | 1.722ms | — | — | — | — | 10.933ms (A4g-rev) | 1.611ms (A5g-rev) | — | — | — | 6.79x |
| local_op_hllc_scalar | cuda/fp64 | B=32 | 1.671ms | — | — | — | — | 10.068ms (A4g-rev) | 0.819ms (A5g-rev) | — | — | — | 12.30x |
| local_op_hllc_scalar | cuda/fp64 | B=256 | 1.687ms | — | — | — | — | 13.285ms (A4g-rev) | 0.965ms (A5g-rev) | — | — | — | 13.77x |
| local_op_hllc_scalar | cuda/fp64 | B=1024 | 1.684ms | — | — | — | — | 12.349ms (A4g-rev) | 1.523ms (A5g-rev) | — | — | — | 8.11x |
| local_op_hllc_scalar | cuda/fp64 | B=4096 | 1.699ms | — | — | — | — | 12.037ms (A4g-rev) | 1.211ms (A5g-rev) | — | — | — | 9.94x |
| local_op_hllc_scalar | cuda/fp64 | B=16384 | 1.719ms | — | — | — | — | 13.494ms (A4g-rev) | 1.290ms (A5g-rev) | — | — | — | 10.46x |
| local_op_hllc_scalar | cuda/fp64 | B=65536 | 1.703ms | — | — | — | — | 13.748ms (A4g-rev) | 1.133ms (A5g-rev) | — | — | — | 12.14x |
| local_op_hllc_scalar | cuda/fp64 | B=262144 | 2.351ms | — | — | — | — | 12.943ms (A4g-rev) | 2.971ms (A5g-rev) | — | — | — | 4.36x |
| local_op_phys | cpu/fp32 | B=32 | 82.9µs | — | 0.126ms (A1-opt) | 0.792ms | 34.188ms | 1.367ms (A4-rev) | — (—) | 10.87x | 10.87x | 25.0x | — |
| local_op_phys | cpu/fp32 | B=256 | 96.2µs | — | 0.231ms (A1-opt) | 0.924ms | 0.268s | 1.497ms (A4-rev) | — (—) | 6.48x | 6.48x | 178.8x | — |
| local_op_phys | cpu/fp32 | B=1024 | 0.105ms | — | 0.197ms (A1-opt) | 1.032ms | 1.059s | 1.593ms (A4-rev) | — (—) | 8.09x | 8.09x | 664.9x | — |
| local_op_phys | cpu/fp32 | B=4096 | 0.127ms | — | 0.375ms (A1-opt) | 1.288ms | 5.054s | 6.343ms (A4-fwd) | — (—) | 16.91x | 16.91x | 796.9x | — |
| local_op_phys | cpu/fp32 | B=16384 | 0.235ms | — | 17.662ms (A1-opt) | 89.991ms | 18.095s | 0.163s (A4-fwd) | — (—) | 9.22x | 9.22x | 111.1x | — |
| local_op_phys | cpu/fp32 | B=65536 | 91.354ms | — | 1.206ms (A1-opt) | 5.366ms | 67.960s | 0.247s (A4-fwd) | — (—) | 204.83x | 204.83x | 275.0x | — |
| local_op_phys | cpu/fp32 | B=262144 | 83.997ms | — | 0.187s (A1-opt) | 0.798s | 269.963s | 0.264s (A4-fwd) | — (—) | 1.41x | 1.41x | 1021.5x | — |
| local_op_phys | cpu/fp64 | B=32 | 76.4µs | 0.299ms | 0.106ms (A1-opt) | 0.740ms | 33.051ms | 1.340ms (A4-rev) | — (—) | 12.69x | 12.69x | 24.7x | — |
| local_op_phys | cpu/fp64 | B=256 | 91.9µs | 0.471ms | 0.134ms (A1-opt) | 0.920ms | 0.275s | 1.507ms (A4-rev) | — (—) | 11.23x | 11.23x | 182.6x | — |
| local_op_phys | cpu/fp64 | B=1024 | 98.2µs | 0.579ms | 0.186ms (A1-opt) | 1.020ms | 1.064s | 1.610ms (A4-rev) | — (—) | 8.67x | 8.67x | 661.2x | — |
| local_op_phys | cpu/fp64 | B=4096 | 0.133ms | 29.216ms | 0.402ms (A1-opt) | 1.457ms | 4.299s | 6.449ms (A4-fwd) | — (—) | 16.03x | 16.03x | 666.6x | — |
| local_op_phys | cpu/fp64 | B=16384 | 0.311ms | 0.195s | 20.989ms (A1-opt) | 3.921ms | 17.454s | 4.568ms (A4-fwd) | — (—) | 0.22x | 0.22x | 3820.8x | — |
| local_op_phys | cpu/fp64 | B=65536 | 87.000ms | 6.438ms | 1.788ms (A1-opt) | 8.256ms | 69.537s | 0.276s (A4-fwd) | — (—) | 154.58x | 154.58x | 251.6x | — |
| local_op_phys | cpu/fp64 | B=262144 | 82.561ms | 18.352ms | 0.186s (A1-opt) | 0.807s | 275.362s | 31.401ms (A4-fwd) | — (—) | 0.17x | 0.17x | 8769.3x | — |
| local_op_phys | cuda/fp32 | B=32 | 0.209ms | — | 49.6µs (A1-opt-c) | 1.814ms | 0.135s | 2.878ms (A4-fwd) | 74.4µs (A5) | 1.50x | 0.22x | 47.0x | 38.68x |
| local_op_phys | cuda/fp32 | B=256 | 0.213ms | — | 52.2µs (A1-opt-c) | 1.772ms | 0.797s | 2.793ms (A4-fwd) | 82.9µs (A5) | 1.59x | 0.25x | 285.3x | 33.68x |
| local_op_phys | cuda/fp32 | B=1024 | 0.211ms | — | 52.9µs (A1-opt-c) | 1.772ms | 4.064s | 2.550ms (A4-rev) | 84.2µs (A5) | 1.59x | 0.26x | 1593.8x | 30.29x |
| local_op_phys | cuda/fp32 | B=4096 | 0.209ms | — | 53.1µs (A1-opt-c) | 1.776ms | 14.797s | 2.665ms (A4-rev) | 85.7µs (A5) | 1.61x | 0.26x | 5551.5x | 31.11x |
| local_op_phys | cuda/fp32 | B=16384 | 0.209ms | — | 57.9µs (A1-opt-c) | 1.795ms | 38.491s | 2.537ms (A4-rev) | 92.1µs (A5) | 1.59x | 0.21x | 15170.3x | 27.55x |
| local_op_phys | cuda/fp32 | B=65536 | 0.215ms | — | 81.2µs (A1-opt-c) | 1.788ms | 230.140s | 2.869ms (A4-fwd) | 0.137ms (A5) | 1.68x | 0.41x | 80224.7x | 20.99x |
| local_op_phys | cuda/fp32 | B=262144 | 0.216ms | — | 0.119ms (A1-opt-c) | 1.818ms | 1181.615s | 2.658ms (A4-rev) | 0.198ms (A5) | 1.67x | 0.55x | 444555.1x | 13.39x |
| local_op_phys | cuda/fp64 | B=32 | 0.211ms | 0.743ms | 51.9µs (A1-opt-c) | 1.762ms | 0.124s | 2.693ms (A4-fwd) | 80.0µs (A5) | 1.54x | 0.25x | 46.2x | 33.66x |
| local_op_phys | cuda/fp64 | B=256 | 0.211ms | 0.780ms | 57.3µs (A1-opt-c) | 1.840ms | 0.943s | 2.820ms (A4-fwd) | 94.6µs (A5) | 1.65x | 0.28x | 334.5x | 29.81x |
| local_op_phys | cuda/fp64 | B=1024 | 0.208ms | 0.767ms | 58.3µs (A1-opt-c) | 1.801ms | 4.657s | 2.777ms (A4-fwd) | 96.9µs (A5) | 1.66x | 0.30x | 1676.6x | 28.66x |
| local_op_phys | cuda/fp64 | B=4096 | 0.210ms | 1.031ms | 59.3µs (A1-opt-c) | 1.751ms | 18.029s | 2.802ms (A4-fwd) | 99.1µs (A5) | 1.67x | 0.31x | 6435.3x | 28.26x |
| local_op_phys | cuda/fp64 | B=16384 | 0.212ms | 0.767ms | 64.5µs (A1-opt-c) | 1.772ms | 68.900s | 2.828ms (A4-fwd) | 0.116ms (A5) | 1.79x | 0.36x | 24361.3x | 24.49x |
| local_op_phys | cuda/fp64 | B=65536 | 0.214ms | 0.773ms | 0.108ms (A1-opt-c) | 1.783ms | 291.247s | 2.832ms (A4-fwd) | 0.267ms (A5) | 2.47x | 0.74x | 102840.3x | 10.60x |
| local_op_phys | cuda/fp64 | B=262144 | 0.221ms | 1.026ms | 0.383ms (A1-opt-c) | 1.913ms | 588.282s | 2.908ms (A4-fwd) | 0.942ms (A5) | 2.46x | 2.34x | 202269.4x | 3.09x |
| local_op_phys_scalar | cpu/fp32 | B=32 | 0.119ms | — | — | — | — | 0.541ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=256 | 0.179ms | — | — | — | — | 0.630ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=1024 | 0.199ms | — | — | — | — | 0.785ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=4096 | 0.274ms | — | — | — | — | 0.810ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=16384 | 11.996ms | — | — | — | — | 0.120s (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=65536 | 0.129s | — | — | — | — | 0.445s (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=262144 | 0.123s | — | — | — | — | 0.431s (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=32 | 0.107ms | — | — | — | — | 0.503ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=256 | 0.175ms | — | — | — | — | 0.704ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=1024 | 0.220ms | — | — | — | — | 0.808ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=4096 | 0.425ms | — | — | — | — | 0.947ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=16384 | 0.646ms | — | — | — | — | 2.043ms (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=65536 | 0.122s | — | — | — | — | 0.451s (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=262144 | 44.562ms | — | — | — | — | 0.431s (A4g-rev) | — (—) | — | — | — | — |
| local_op_phys_scalar | cuda/fp32 | B=32 | 0.282ms | — | — | — | — | 2.398ms (A4g-rev) | 0.103ms (A5g-rev) | — | — | — | 23.32x |
| local_op_phys_scalar | cuda/fp32 | B=256 | 0.287ms | — | — | — | — | 2.304ms (A4g-rev) | 0.113ms (A5g-rev) | — | — | — | 20.43x |
| local_op_phys_scalar | cuda/fp32 | B=1024 | 0.272ms | — | — | — | — | 2.332ms (A4g-rev) | 0.111ms (A5g-rev) | — | — | — | 20.98x |
| local_op_phys_scalar | cuda/fp32 | B=4096 | 0.273ms | — | — | — | — | 2.308ms (A4g-rev) | 0.120ms (A5g-rev) | — | — | — | 19.22x |
| local_op_phys_scalar | cuda/fp32 | B=16384 | 0.284ms | — | — | — | — | 2.310ms (A4g-rev) | 0.118ms (A5g-rev) | — | — | — | 19.56x |
| local_op_phys_scalar | cuda/fp32 | B=65536 | 0.276ms | — | — | — | — | 2.487ms (A4g-rev) | 0.146ms (A5g-rev) | — | — | — | 17.00x |
| local_op_phys_scalar | cuda/fp32 | B=262144 | 0.285ms | — | — | — | — | 1.192ms (A4g-rev) | 0.320ms (A5g-rev) | — | — | — | 3.73x |
| local_op_phys_scalar | cuda/fp64 | B=32 | 0.267ms | — | — | — | — | 2.297ms (A4g-rev) | 0.111ms (A5g-rev) | — | — | — | 20.66x |
| local_op_phys_scalar | cuda/fp64 | B=256 | 0.274ms | — | — | — | — | 2.286ms (A4g-rev) | 0.130ms (A5g-rev) | — | — | — | 17.57x |
| local_op_phys_scalar | cuda/fp64 | B=1024 | 0.270ms | — | — | — | — | 1.558ms (A4g-rev) | 0.141ms (A5g-rev) | — | — | — | 11.03x |
| local_op_phys_scalar | cuda/fp64 | B=4096 | 0.278ms | — | — | — | — | 2.310ms (A4g-rev) | 0.145ms (A5g-rev) | — | — | — | 15.93x |
| local_op_phys_scalar | cuda/fp64 | B=16384 | 0.275ms | — | — | — | — | 2.330ms (A4g-rev) | 0.158ms (A5g-rev) | — | — | — | 14.75x |
| local_op_phys_scalar | cuda/fp64 | B=65536 | 0.278ms | — | — | — | — | 2.300ms (A4g-rev) | 0.237ms (A5g-rev) | — | — | — | 9.69x |
| local_op_phys_scalar | cuda/fp64 | B=262144 | 0.284ms | — | — | — | — | 1.545ms (A4g-rev) | 0.800ms (A5g-rev) | — | — | — | 1.93x |
| rollout | cpu/fp32 | N=16(dof=144) | 75.931ms | — | 0.258s (A1-opt) | 0.231s | — | 0.855s (A4) | — (—) | 3.32x | 3.32x | — | — |
| rollout | cpu/fp32 | N=32(dof=288) | 78.379ms | — | 0.268s (A1-opt) | 0.238s | — | 0.865s (A4) | — (—) | 3.23x | 3.23x | — | — |
| rollout | cpu/fp32 | N=64(dof=576) | 81.175ms | — | 0.286s (A1-opt) | 0.245s | — | 0.901s (A4) | — (—) | 3.15x | 3.15x | — | — |
| rollout | cpu/fp32 | N=128(dof=1152) | 0.741s | — | 1.533s (A1-opt) | 0.386s | — | 1.697s (A4) | — (—) | 1.11x | 1.11x | — | — |
| rollout | cpu/fp64 | N=16(dof=144) | 74.481ms | — | 0.251s (A1-opt) | 0.223s | — | 0.858s (A4) | — (—) | 3.42x | 3.42x | — | — |
| rollout | cpu/fp64 | N=32(dof=288) | 75.258ms | — | 0.257s (A1-opt) | 0.227s | — | 0.854s (A4) | — (—) | 3.32x | 3.32x | — | — |
| rollout | cpu/fp64 | N=64(dof=576) | 79.822ms | — | 0.275s (A1-opt) | 0.240s | — | 0.885s (A4) | — (—) | 3.22x | 3.22x | — | — |
| rollout | cpu/fp64 | N=128(dof=1152) | 0.102s | — | 1.643s (A1-opt) | 1.638s | — | 1.621s (A4) | — (—) | 0.99x | 0.99x | — | — |
| rollout | cuda/fp32 | N=16(dof=144) | 0.133s | — | 0.447s (A1-opt) | 0.401s | — | 1.175s (A4) | 51.079ms (A5) | 0.11x | 0.11x | — | 23.01x |
| rollout | cuda/fp32 | N=32(dof=288) | 0.132s | — | 0.451s (A1-opt) | 0.401s | — | 1.193s (A4) | 36.003ms (A5) | 0.08x | 0.08x | — | 33.13x |
| rollout | cuda/fp32 | N=64(dof=576) | 0.137s | — | 0.455s (A1-opt) | 0.410s | — | 1.178s (A4) | 41.255ms (A5) | 0.09x | 0.09x | — | 28.55x |
| rollout | cuda/fp32 | N=128(dof=1152) | 0.135s | — | 0.463s (A1-opt) | 0.406s | — | 1.187s (A4) | 37.501ms (A5) | 0.08x | 0.08x | — | 31.65x |
| rollout | cuda/fp64 | N=16(dof=144) | 0.139s | — | 0.451s (A1-opt) | 0.400s | — | 1.165s (A4) | 36.885ms (A5) | 0.08x | 0.08x | — | 31.58x |
| rollout | cuda/fp64 | N=32(dof=288) | 0.135s | — | 0.452s (A1-opt) | 0.408s | — | 1.158s (A4) | 37.166ms (A5) | 0.08x | 0.08x | — | 31.16x |
| rollout | cuda/fp64 | N=64(dof=576) | 0.133s | — | 0.450s (A1-opt) | 0.402s | — | 1.169s (A4) | 39.241ms (A5) | 0.09x | 0.09x | — | 29.78x |
| rollout | cuda/fp64 | N=128(dof=1152) | 0.134s | — | 0.458s (A1-opt) | 0.406s | — | 1.182s (A4) | 38.091ms (A5) | 0.08x | 0.08x | — | 31.02x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_hllc_scalar | cpu/fp32 | B=32 | 0.775ms | 3.140ms | 4.05x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=256 | 11.985ms | 4.242ms | 0.35x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=1024 | 12.000ms | 10.020ms | 0.84x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=4096 | 13.275ms | 22.309ms | 1.68x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=16384 | 9.469ms | 0.652s | 68.86x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=65536 | 5.890ms | 26.216ms | 4.45x | — | — | — |
| local_op_hllc_scalar | cpu/fp32 | B=262144 | 9.923ms | 59.690ms | 6.02x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=32 | 0.696ms | 2.988ms | 4.29x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=256 | 12.567ms | 16.005ms | 1.27x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=1024 | 11.997ms | 12.000ms | 1.00x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=4096 | 12.036ms | 21.132ms | 1.76x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=16384 | 4.307ms | 0.628s | 145.80x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=65536 | 0.285s | 0.607s | 2.12x | — | — | — |
| local_op_hllc_scalar | cpu/fp64 | B=262144 | 0.831s | 0.414s | 0.50x | — | — | — |
| local_op_hllc_scalar | cuda/fp32 | B=32 | 1.672ms | 10.342ms | 6.19x | 0.142ms | 0.702ms | 4.94x |
| local_op_hllc_scalar | cuda/fp32 | B=256 | 1.670ms | 14.033ms | 8.40x | 0.141ms | 0.785ms | 5.58x |
| local_op_hllc_scalar | cuda/fp32 | B=1024 | 1.704ms | 11.335ms | 6.65x | 0.144ms | 0.793ms | 5.51x |
| local_op_hllc_scalar | cuda/fp32 | B=4096 | 1.690ms | 12.260ms | 7.25x | 0.144ms | 0.804ms | 5.59x |
| local_op_hllc_scalar | cuda/fp32 | B=16384 | 1.725ms | 12.902ms | 7.48x | 0.190ms | 0.849ms | 4.47x |
| local_op_hllc_scalar | cuda/fp32 | B=65536 | 1.714ms | 13.073ms | 7.63x | 0.179ms | 1.068ms | 5.96x |
| local_op_hllc_scalar | cuda/fp32 | B=262144 | 1.722ms | 10.933ms | 6.35x | 0.191ms | 1.611ms | 8.44x |
| local_op_hllc_scalar | cuda/fp64 | B=32 | 1.671ms | 10.068ms | 6.02x | 0.140ms | 0.819ms | 5.83x |
| local_op_hllc_scalar | cuda/fp64 | B=256 | 1.687ms | 13.285ms | 7.88x | 0.143ms | 0.965ms | 6.75x |
| local_op_hllc_scalar | cuda/fp64 | B=1024 | 1.684ms | 12.349ms | 7.33x | 0.148ms | 1.523ms | 10.31x |
| local_op_hllc_scalar | cuda/fp64 | B=4096 | 1.699ms | 12.037ms | 7.09x | 0.149ms | 1.211ms | 8.12x |
| local_op_hllc_scalar | cuda/fp64 | B=16384 | 1.719ms | 13.494ms | 7.85x | 0.264ms | 1.290ms | 4.88x |
| local_op_hllc_scalar | cuda/fp64 | B=65536 | 1.703ms | 13.748ms | 8.07x | 0.437ms | 1.133ms | 2.59x |
| local_op_hllc_scalar | cuda/fp64 | B=262144 | 2.351ms | 12.943ms | 5.51x | 1.488ms | 2.971ms | 2.00x |
| local_op_phys_scalar | cpu/fp32 | B=32 | 0.119ms | 0.541ms | 4.53x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=256 | 0.179ms | 0.630ms | 3.51x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=1024 | 0.199ms | 0.785ms | 3.95x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=4096 | 0.274ms | 0.810ms | 2.95x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=16384 | 11.996ms | 0.120s | 10.00x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=65536 | 0.129s | 0.445s | 3.45x | — | — | — |
| local_op_phys_scalar | cpu/fp32 | B=262144 | 0.123s | 0.431s | 3.50x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=32 | 0.107ms | 0.503ms | 4.71x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=256 | 0.175ms | 0.704ms | 4.03x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=1024 | 0.220ms | 0.808ms | 3.68x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=4096 | 0.425ms | 0.947ms | 2.23x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=16384 | 0.646ms | 2.043ms | 3.16x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=65536 | 0.122s | 0.451s | 3.70x | — | — | — |
| local_op_phys_scalar | cpu/fp64 | B=262144 | 44.562ms | 0.431s | 9.67x | — | — | — |
| local_op_phys_scalar | cuda/fp32 | B=32 | 0.282ms | 2.398ms | 8.49x | 46.4µs | 0.103ms | 2.22x |
| local_op_phys_scalar | cuda/fp32 | B=256 | 0.287ms | 2.304ms | 8.04x | 46.4µs | 0.113ms | 2.43x |
| local_op_phys_scalar | cuda/fp32 | B=1024 | 0.272ms | 2.332ms | 8.58x | 46.9µs | 0.111ms | 2.37x |
| local_op_phys_scalar | cuda/fp32 | B=4096 | 0.273ms | 2.308ms | 8.45x | 47.5µs | 0.120ms | 2.53x |
| local_op_phys_scalar | cuda/fp32 | B=16384 | 0.284ms | 2.310ms | 8.14x | 49.0µs | 0.118ms | 2.41x |
| local_op_phys_scalar | cuda/fp32 | B=65536 | 0.276ms | 2.487ms | 9.01x | 59.4µs | 0.146ms | 2.46x |
| local_op_phys_scalar | cuda/fp32 | B=262144 | 0.285ms | 1.192ms | 4.19x | 91.2µs | 0.320ms | 3.51x |
| local_op_phys_scalar | cuda/fp64 | B=32 | 0.267ms | 2.297ms | 8.59x | 48.7µs | 0.111ms | 2.28x |
| local_op_phys_scalar | cuda/fp64 | B=256 | 0.274ms | 2.286ms | 8.36x | 52.0µs | 0.130ms | 2.50x |
| local_op_phys_scalar | cuda/fp64 | B=1024 | 0.270ms | 1.558ms | 5.77x | 55.7µs | 0.141ms | 2.54x |
| local_op_phys_scalar | cuda/fp64 | B=4096 | 0.278ms | 2.310ms | 8.30x | 58.2µs | 0.145ms | 2.49x |
| local_op_phys_scalar | cuda/fp64 | B=16384 | 0.275ms | 2.330ms | 8.48x | 64.4µs | 0.158ms | 2.45x |
| local_op_phys_scalar | cuda/fp64 | B=65536 | 0.278ms | 2.300ms | 8.27x | 95.5µs | 0.237ms | 2.49x |
| local_op_phys_scalar | cuda/fp64 | B=262144 | 0.284ms | 1.545ms | 5.44x | 0.224ms | 0.800ms | 3.57x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| dg_jvp | fp32 | N=24(dof=216) | 3.018ms | 5.491ms | 0.55x | 13.153ms | 0.713ms | 18.46x | 4.23x | no |
| dg_jvp | fp32 | N=192(dof=1728) | 12.715ms | 5.388ms | 2.36x | 25.359ms | 0.731ms | 34.67x | 17.38x | no |
| dg_jvp | fp32 | N=1536(dof=13824) | 23.999ms | 5.359ms | 4.48x | 29.348ms | 1.052ms | 27.89x | 22.81x | no |
| dg_jvp | fp32 | N=8192(dof=73728) | 1.379s | 5.397ms | 255.49x | 0.227s | 0.736ms | 308.26x | 1872.83x | no |
| dg_jvp | fp64 | N=24(dof=216) | 2.971ms | 5.343ms | 0.56x | 12.936ms | 0.734ms | 17.62x | 4.05x | no |
| dg_jvp | fp64 | N=192(dof=1728) | 13.068ms | 5.454ms | 2.40x | 31.457ms | 0.745ms | 42.20x | 17.53x | no |
| dg_jvp | fp64 | N=1536(dof=13824) | 26.803ms | 5.541ms | 4.84x | 29.329ms | 0.735ms | 39.89x | 36.46x | no |
| dg_jvp | fp64 | N=8192(dof=73728) | 22.899ms | 5.346ms | 4.28x | 0.225s | 1.053ms | 213.56x | 21.74x | no |
| local_op_hllc | fp32 | B=32 | 2.047ms | 0.240ms | 8.53x | 6.904ms | 0.468ms | 14.76x | 4.38x | no |
| local_op_hllc | fp32 | B=256 | 11.975ms | 0.240ms | 49.92x | 15.787ms | 0.464ms | 34.02x | 25.80x | no |
| local_op_hllc | fp32 | B=1024 | 14.158ms | 0.246ms | 57.45x | 25.330ms | 0.473ms | 53.53x | 29.92x | no |
| local_op_hllc | fp32 | B=4096 | 10.112ms | 0.240ms | 42.07x | 0.130s | 0.480ms | 271.19x | 21.08x | no |
| local_op_hllc | fp32 | B=16384 | 16.713ms | 0.252ms | 66.35x | 1.569s | 0.493ms | 3179.75x | 33.87x | no |
| local_op_hllc | fp32 | B=65536 | 2.169s | 0.466ms | 4659.64x | 62.039ms | 0.494ms | 125.63x | 4393.06x | no |
| local_op_hllc | fp32 | B=262144 | 2.188s | 0.650ms | 3367.73x | 2.726s | 0.748ms | 3644.66x | 2925.03x | no |
| local_op_hllc | fp64 | B=32 | 1.936ms | 0.236ms | 8.20x | 6.627ms | 0.708ms | 9.36x | 2.74x | no |
| local_op_hllc | fp64 | B=256 | 3.187ms | 0.242ms | 13.18x | 27.100ms | 0.469ms | 57.84x | 6.80x | no |
| local_op_hllc | fp64 | B=1024 | 13.263ms | 0.241ms | 54.98x | 21.915ms | 0.480ms | 45.69x | 27.65x | no |
| local_op_hllc | fp64 | B=4096 | 99.985ms | 0.344ms | 290.95x | 0.129s | 0.483ms | 267.05x | 207.01x | no |
| local_op_hllc | fp64 | B=16384 | 1.269s | 0.916ms | 1385.23x | 38.651ms | 0.675ms | 57.25x | 1879.73x | no |
| local_op_hllc | fp64 | B=65536 | 2.203s | 2.219ms | 992.76x | 0.479s | 1.361ms | 352.27x | 1618.77x | no |
| local_op_hllc | fp64 | B=262144 | 2.317s | 8.259ms | 280.55x | 0.826s | 3.919ms | 210.68x | 591.30x | no |
| local_op_hllc_scalar | fp32 | B=32 | — | — | — | 3.140ms | 0.702ms | 4.47x | — | no |
| local_op_hllc_scalar | fp32 | B=256 | — | — | — | 4.242ms | 0.785ms | 5.40x | — | no |
| local_op_hllc_scalar | fp32 | B=1024 | — | — | — | 10.020ms | 0.793ms | 12.63x | — | no |
| local_op_hllc_scalar | fp32 | B=4096 | — | — | — | 22.309ms | 0.804ms | 27.75x | — | no |
| local_op_hllc_scalar | fp32 | B=16384 | — | — | — | 0.652s | 0.849ms | 768.15x | — | no |
| local_op_hllc_scalar | fp32 | B=65536 | — | — | — | 26.216ms | 1.068ms | 24.54x | — | no |
| local_op_hllc_scalar | fp32 | B=262144 | — | — | — | 59.690ms | 1.611ms | 37.05x | — | no |
| local_op_hllc_scalar | fp64 | B=32 | — | — | — | 2.988ms | 0.819ms | 3.65x | — | no |
| local_op_hllc_scalar | fp64 | B=256 | — | — | — | 16.005ms | 0.965ms | 16.59x | — | no |
| local_op_hllc_scalar | fp64 | B=1024 | — | — | — | 12.000ms | 1.523ms | 7.88x | — | no |
| local_op_hllc_scalar | fp64 | B=4096 | — | — | — | 21.132ms | 1.211ms | 17.45x | — | no |
| local_op_hllc_scalar | fp64 | B=16384 | — | — | — | 0.628s | 1.290ms | 486.74x | — | no |
| local_op_hllc_scalar | fp64 | B=65536 | — | — | — | 0.607s | 1.133ms | 535.63x | — | no |
| local_op_hllc_scalar | fp64 | B=262144 | — | — | — | 0.414s | 2.971ms | 139.40x | — | no |
| local_op_phys | fp32 | B=32 | 0.126ms | 49.6µs | 2.53x | 1.367ms | 74.4µs | 18.37x | 1.69x | no |
| local_op_phys | fp32 | B=256 | 0.231ms | 52.2µs | 4.43x | 1.497ms | 82.9µs | 18.05x | 2.79x | no |
| local_op_phys | fp32 | B=1024 | 0.197ms | 52.9µs | 3.73x | 1.593ms | 84.2µs | 18.92x | 2.34x | no |
| local_op_phys | fp32 | B=4096 | 0.375ms | 53.1µs | 7.07x | 6.343ms | 85.7µs | 74.04x | 4.38x | no |
| local_op_phys | fp32 | B=16384 | 17.662ms | 57.9µs | 304.80x | 0.163s | 92.1µs | 1767.70x | 191.78x | no |
| local_op_phys | fp32 | B=65536 | 1.206ms | 81.2µs | 14.86x | 0.247s | 0.137ms | 1808.23x | 8.83x | no |
| local_op_phys | fp32 | B=262144 | 0.187s | 0.119ms | 1576.35x | 0.264s | 0.198ms | 1331.40x | 942.89x | no |
| local_op_phys | fp64 | B=32 | 0.106ms | 51.9µs | 2.04x | 1.340ms | 80.0µs | 16.75x | 1.32x | no |
| local_op_phys | fp64 | B=256 | 0.134ms | 57.3µs | 2.34x | 1.507ms | 94.6µs | 15.94x | 1.42x | no |
| local_op_phys | fp64 | B=1024 | 0.186ms | 58.3µs | 3.19x | 1.610ms | 96.9µs | 16.61x | 1.92x | no |
| local_op_phys | fp64 | B=4096 | 0.402ms | 59.3µs | 6.79x | 6.449ms | 99.1µs | 65.04x | 4.06x | no |
| local_op_phys | fp64 | B=16384 | 20.989ms | 64.5µs | 325.30x | 4.568ms | 0.116ms | 39.55x | 181.73x | no |
| local_op_phys | fp64 | B=65536 | 1.788ms | 0.108ms | 16.55x | 0.276s | 0.267ms | 1034.72x | 6.69x | no |
| local_op_phys | fp64 | B=262144 | 0.186s | 0.383ms | 485.48x | 31.401ms | 0.942ms | 33.34x | 197.50x | no |
| local_op_phys_scalar | fp32 | B=32 | — | — | — | 0.541ms | 0.103ms | 5.26x | — | no |
| local_op_phys_scalar | fp32 | B=256 | — | — | — | 0.630ms | 0.113ms | 5.58x | — | no |
| local_op_phys_scalar | fp32 | B=1024 | — | — | — | 0.785ms | 0.111ms | 7.07x | — | no |
| local_op_phys_scalar | fp32 | B=4096 | — | — | — | 0.810ms | 0.120ms | 6.74x | — | no |
| local_op_phys_scalar | fp32 | B=16384 | — | — | — | 0.120s | 0.118ms | 1015.97x | — | no |
| local_op_phys_scalar | fp32 | B=65536 | — | — | — | 0.445s | 0.146ms | 3040.10x | — | no |
| local_op_phys_scalar | fp32 | B=262144 | — | — | — | 0.431s | 0.320ms | 1346.94x | — | no |
| local_op_phys_scalar | fp64 | B=32 | — | — | — | 0.503ms | 0.111ms | 4.52x | — | no |
| local_op_phys_scalar | fp64 | B=256 | — | — | — | 0.704ms | 0.130ms | 5.41x | — | no |
| local_op_phys_scalar | fp64 | B=1024 | — | — | — | 0.808ms | 0.141ms | 5.72x | — | no |
| local_op_phys_scalar | fp64 | B=4096 | — | — | — | 0.947ms | 0.145ms | 6.53x | — | no |
| local_op_phys_scalar | fp64 | B=16384 | — | — | — | 2.043ms | 0.158ms | 12.93x | — | no |
| local_op_phys_scalar | fp64 | B=65536 | — | — | — | 0.451s | 0.237ms | 1899.92x | — | no |
| local_op_phys_scalar | fp64 | B=262144 | — | — | — | 0.431s | 0.800ms | 538.78x | — | no |
| rollout | fp32 | N=16(dof=144) | 0.258s | 0.447s | 0.58x | 0.855s | 51.079ms | 16.75x | 5.05x | no |
| rollout | fp32 | N=32(dof=288) | 0.268s | 0.451s | 0.59x | 0.865s | 36.003ms | 24.02x | 7.45x | no |
| rollout | fp32 | N=64(dof=576) | 0.286s | 0.455s | 0.63x | 0.901s | 41.255ms | 21.83x | 6.92x | no |
| rollout | fp32 | N=128(dof=1152) | 1.533s | 0.463s | 3.31x | 1.697s | 37.501ms | 45.26x | 40.88x | no |
| rollout | fp64 | N=16(dof=144) | 0.251s | 0.451s | 0.56x | 0.858s | 36.885ms | 23.26x | 6.80x | no |
| rollout | fp64 | N=32(dof=288) | 0.257s | 0.452s | 0.57x | 0.854s | 37.166ms | 22.98x | 6.91x | no |
| rollout | fp64 | N=64(dof=576) | 0.275s | 0.450s | 0.61x | 0.885s | 39.241ms | 22.55x | 7.00x | no |
| rollout | fp64 | N=128(dof=1152) | 1.643s | 0.458s | 3.59x | 1.621s | 38.091ms | 42.55x | 43.13x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：18 组，不合格 0 组
- 加速卡候选择优实测记录（共 112 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op_hllc/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.222ms | 0.6s |  |
| local_op_hllc/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.443ms | 0.0s |  |
| local_op_hllc/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.622ms | 9.8s |  |
| local_op_hllc/fp32/B=262144/A1-opt-c | cuda_graph | OK | 5.065ms | 0.0s |  |
| local_op_hllc/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.480ms | 0.7s |  |
| local_op_hllc/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.707ms | 0.1s |  |
| local_op_hllc/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_hllc/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.563ms | 0.1s |  |
| local_op_hllc/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.740ms | 10.3s |  |
| local_op_hllc/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 6.211ms | 0.1s |  |
| local_op_hllc/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_hllc/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 7.723ms | 0.1s |  |
| local_op_hllc/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.224ms | 0.6s |  |
| local_op_hllc/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.520ms | 0.0s |  |
| local_op_hllc/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 8.233ms | 10.9s |  |
| local_op_hllc/fp64/B=262144/A1-opt-c | cuda_graph | OK | 10.573ms | 0.1s |  |
| local_op_hllc/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.443ms | 0.7s |  |
| local_op_hllc/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.802ms | 0.1s |  |
| local_op_hllc/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_hllc/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.655ms | 0.1s |  |
| local_op_hllc/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 3.913ms | 11.5s |  |
| local_op_hllc/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 13.145ms | 0.1s |  |
| local_op_hllc/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_hllc/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 15.465ms | 0.1s |  |
| local_op_hllc_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.130ms | 0.2s |  |
| local_op_hllc_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.180ms | 0.0s |  |
| local_op_hllc_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.182ms | 3.5s |  |
| local_op_hllc_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.787ms | 0.0s |  |
| local_op_hllc_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.085ms | 0.3s |  |
| local_op_hllc_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.704ms | 0.1s |  |
| local_op_hllc_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.221ms | 8.8s |  |
| local_op_hllc_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 2.708ms | 0.1s |  |
| local_op_hllc_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.132ms | 0.2s |  |
| local_op_hllc_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.205ms | 0.0s |  |
| local_op_hllc_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 1.625ms | 4.0s |  |
| local_op_hllc_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 1.484ms | 0.0s |  |
| local_op_hllc_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.606ms | 0.3s |  |
| local_op_hllc_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.803ms | 0.0s |  |
| local_op_hllc_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 3.404ms | 10.1s |  |
| local_op_hllc_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 6.171ms | 0.0s |  |
| local_op_phys/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.105ms | 0.1s |  |
| local_op_phys/fp32/B=32/A1-opt-c | cuda_graph | OK | 48.2µs | 0.0s |  |
| local_op_phys/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.107ms | 0.8s |  |
| local_op_phys/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.202ms | 0.0s |  |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.183ms | 0.4s |  |
| local_op_phys/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 93.3µs | 0.0s |  |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 72.5µs | 0.0s |  |
| local_op_phys/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.186ms | 1.4s |  |
| local_op_phys/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 0.773ms | 0.0s |  |
| local_op_phys/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.449ms | 0.0s |  |
| local_op_phys/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 96.3µs | 2.6s |  |
| local_op_phys/fp64/B=32/A1-opt-c | cuda_graph | OK | 50.6µs | 0.0s |  |
| local_op_phys/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.456ms | 0.8s |  |
| local_op_phys/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.382ms | 0.0s |  |
| local_op_phys/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.171ms | 0.5s |  |
| local_op_phys/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.101ms | 0.0s |  |
| local_op_phys/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 78.7µs | 0.0s |  |
| local_op_phys/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.928ms | 1.5s |  |
| local_op_phys/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 1.664ms | 0.0s |  |
| local_op_phys/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 1.011ms | 0.0s |  |
| local_op_phys_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.101ms | 0.1s |  |
| local_op_phys_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 42.3µs | 0.0s |  |
| local_op_phys_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.143ms | 1.3s |  |
| local_op_phys_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 89.7µs | 0.0s |  |
| local_op_phys_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.713ms | 0.1s |  |
| local_op_phys_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.101ms | 0.0s |  |
| local_op_phys_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.988ms | 1.2s |  |
| local_op_phys_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.319ms | 0.0s |  |
| local_op_phys_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 97.3µs | 0.1s |  |
| local_op_phys_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 44.4µs | 0.0s |  |
| local_op_phys_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.389ms | 1.2s |  |
| local_op_phys_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.219ms | 0.0s |  |
| local_op_phys_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.844ms | 0.1s |  |
| local_op_phys_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.108ms | 0.0s |  |
| local_op_phys_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.848ms | 1.4s |  |
| local_op_phys_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.799ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 28 条）：
  - cuda [local_op_hllc/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_hllc/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_phys cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp64 B=65536 A2`: **FAIL_ACC** — rel_err=1.324e-02 > tol=1.0e-06
- `local_op_hllc cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp64 B=65536 A2`: **FAIL_ACC** — rel_err=1.324e-02 > tol=1.0e-06
- `local_op_hllc cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_hllc cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=24(dof=216) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=24(dof=216) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cuda/fp32 N=24(dof=216) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cuda/fp32 N=24(dof=216) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=192(dof=1728) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=192(dof=1728) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cuda/fp32 N=192(dof=1728) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cuda/fp32 N=192(dof=1728) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=1536(dof=13824) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cpu/fp32 N=1536(dof=13824) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- （其余 6 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c10.py --out results/C10 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C10
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 792
  rows_ok: 706
  rows_negative: 46
  compile_failures: 28
  ref_check_failed: 0
  fp64_fail_acc_rows: 2
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 5.847e-10
```
