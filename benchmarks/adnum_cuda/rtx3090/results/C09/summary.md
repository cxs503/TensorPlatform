# C09 — 3D Periodic MAC Navier-Stokes Implicit Midpoint Newton-GMRES (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFVM` @ `f8952c348c82`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：528（OK=454, 异常/负面=54）
- FP64 全方法相对解析参考最大误差：`1.692e-11`

## 摘要 / Abstract
本目录记录 `C09` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C09` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为独立 3D MAC 双控制体对流通量模板样本数（输入 `(B,12)` -> 3×3 面对流通量），评测 A0–A5 方向导数、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；
- `field_jvp`：`size=3*N^3` 为 `N×N×N` 周期交错网格面速度自由度（`N=4/8/12/16/24`，含 `scripts/adnum_c09.py` 全部档位）；原仓 `NewtonMACSolver.residual_action` 强制 CPU FP64，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；`A1-opt`/`A4`/`A5` 采用纯函数式 3D 模板 + `torch.fft.fftn/ifftn` 投影（无原地切片写入与主机同步），`A5` 依次尝试整段编译与「编译 3D 模板 JVP + eager FFT」两候选；
- `solver`：`size=3*N^3`，完整 3 步隐式中点推进（`dt=0.05, nu=0.05`，含 Picard 固定点基线 `A0`）；原仓 `step_newton` 依赖 CPU FP64 与 scipy GMRES，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；
- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-12`、上限 100 步、12 次折半线搜索；右预处理 Givens GMRES(30) + 亥姆霍兹 FFT 预处理，判据 `||b-Ax||_2 <= max(1e-9*||b||_2, 1e-14)`，最多 10 次重启）；FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-4, atol=1e-5` 并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| field_jvp | cpu/fp32 | N=4(dof=192) | 1.414ms | — | 1.867ms (A1-opt) | 2.689ms | — | 30.884ms (A4) | — (—) | 16.54x | 16.54x | — | — |
| field_jvp | cpu/fp32 | N=8(dof=1536) | 1.956ms | — | 2.182ms (A1-opt) | 3.030ms | — | 37.170ms (A4) | — (—) | 17.03x | 17.03x | — | — |
| field_jvp | cpu/fp32 | N=12(dof=5184) | 2.258ms | — | 2.958ms (A1-opt) | 4.020ms | — | 38.214ms (A4) | — (—) | 12.92x | 12.92x | — | — |
| field_jvp | cpu/fp32 | N=16(dof=12288) | 2.429ms | — | 3.153ms (A1-opt) | 4.333ms | — | 39.111ms (A4) | — (—) | 12.40x | 12.40x | — | — |
| field_jvp | cpu/fp32 | N=24(dof=41472) | 74.913ms | — | 62.002ms (A1-opt) | 0.132s | — | 0.118s (A4) | — (—) | 1.90x | 1.90x | — | — |
| field_jvp | cpu/fp64 | N=4(dof=192) | 1.359ms | 2.429ms | 1.747ms (A1-opt) | 2.521ms | — | 29.947ms (A4) | — (—) | 17.14x | 17.14x | — | — |
| field_jvp | cpu/fp64 | N=8(dof=1536) | 1.564ms | 2.853ms | 2.061ms (A1-opt) | 3.523ms | — | 36.868ms (A4) | — (—) | 17.88x | 17.88x | — | — |
| field_jvp | cpu/fp64 | N=12(dof=5184) | 1.916ms | 3.379ms | 2.438ms (A1-opt) | 3.327ms | — | 39.304ms (A4) | — (—) | 16.12x | 16.12x | — | — |
| field_jvp | cpu/fp64 | N=16(dof=12288) | 18.580ms | 7.385ms | 18.008ms (A1-opt) | 18.000ms | — | 55.533ms (A4) | — (—) | 3.08x | 3.08x | — | — |
| field_jvp | cpu/fp64 | N=24(dof=41472) | 60.998ms | 0.176s | 63.964ms (A1-opt) | 0.144s | — | 0.119s (A4) | — (—) | 1.86x | 1.86x | — | — |
| field_jvp | cuda/fp32 | N=4(dof=192) | 3.537ms | — | 3.570ms (A1-opt) | 5.225ms | — | 40.420ms (A4) | 0.921ms (A5) | 0.26x | 0.26x | — | 43.89x |
| field_jvp | cuda/fp32 | N=8(dof=1536) | 2.857ms | — | 3.694ms (A1-opt) | 5.330ms | — | 41.682ms (A4) | 0.921ms (A5) | 0.25x | 0.25x | — | 45.25x |
| field_jvp | cuda/fp32 | N=12(dof=5184) | 2.778ms | — | 3.614ms (A1-opt) | 5.273ms | — | 40.371ms (A4) | 0.910ms (A5) | 0.25x | 0.25x | — | 44.37x |
| field_jvp | cuda/fp32 | N=16(dof=12288) | 2.790ms | — | 3.663ms (A1-opt) | 5.222ms | — | 40.727ms (A4) | 0.921ms (A5) | 0.25x | 0.25x | — | 44.23x |
| field_jvp | cuda/fp32 | N=24(dof=41472) | 2.773ms | — | 3.653ms (A1-opt) | 5.283ms | — | 41.582ms (A4) | 0.907ms (A5) | 0.25x | 0.25x | — | 45.85x |
| field_jvp | cuda/fp64 | N=4(dof=192) | 5.756ms | — | 3.535ms (A1-opt) | 5.040ms | — | 38.040ms (A4) | 0.860ms (A5) | 0.24x | 0.24x | — | 44.23x |
| field_jvp | cuda/fp64 | N=8(dof=1536) | 3.200ms | — | 3.656ms (A1-opt) | 5.213ms | — | 41.058ms (A4) | 0.934ms (A5) | 0.26x | 0.26x | — | 43.95x |
| field_jvp | cuda/fp64 | N=12(dof=5184) | 2.914ms | — | 3.698ms (A1-opt) | 5.359ms | — | 43.981ms (A4) | 0.897ms (A5) | 0.24x | 0.24x | — | 49.02x |
| field_jvp | cuda/fp64 | N=16(dof=12288) | 2.798ms | — | 3.733ms (A1-opt) | 5.211ms | — | 41.010ms (A4) | 0.904ms (A5) | 0.24x | 0.24x | — | 45.35x |
| field_jvp | cuda/fp64 | N=24(dof=41472) | 3.367ms | — | 3.684ms (A1-opt) | 5.291ms | — | 41.172ms (A4) | 0.900ms (A5) | 0.24x | 0.24x | — | 45.73x |
| local_jvp | cpu/fp32 | B=32 | 64.1µs | — | 0.124ms (A1-opt) | 0.298ms | 38.216ms | 1.138ms (A4-Jrev) | — (—) | 9.14x | 9.14x | 33.6x | — |
| local_jvp | cpu/fp32 | B=256 | 0.100ms | — | 0.197ms (A1-opt) | 0.407ms | 0.309s | 1.774ms (A4) | — (—) | 9.00x | 9.00x | 174.0x | — |
| local_jvp | cpu/fp32 | B=1024 | 0.224ms | — | 0.450ms (A1-opt) | 0.747ms | 1.237s | 2.086ms (A4) | — (—) | 4.63x | 4.63x | 593.1x | — |
| local_jvp | cpu/fp32 | B=4096 | 32.299ms | — | 65.989ms (A1-opt) | 1.487ms | 5.330s | 3.092ms (A4) | — (—) | 0.05x | 0.05x | 1723.7x | — |
| local_jvp | cpu/fp32 | B=16384 | 34.002ms | — | 74.010ms (A1-opt) | 0.129s | 22.027s | 13.080ms (A4-Jrev) | — (—) | 0.18x | 0.18x | 1684.0x | — |
| local_jvp | cpu/fp32 | B=65536 | 1.279ms | — | 2.813ms (A1-opt) | 4.173ms | 80.598s | 6.758ms (A4) | — (—) | 2.40x | 2.40x | 11926.2x | — |
| local_jvp | cpu/fp32 | B=262144 | 36.372ms | — | 78.995ms (A1-opt) | 0.223s | 330.217s | 0.113s (A4) | — (—) | 1.42x | 1.42x | 2934.3x | — |
| local_jvp | cpu/fp64 | B=32 | 58.6µs | — | 0.171ms (A1-opt) | 0.277ms | 37.017ms | 1.159ms (A4-Jrev) | — (—) | 6.78x | 6.78x | 31.9x | — |
| local_jvp | cpu/fp64 | B=256 | 96.6µs | — | 0.190ms (A1-opt) | 0.394ms | 0.301s | 1.676ms (A4) | — (—) | 8.81x | 8.81x | 179.4x | — |
| local_jvp | cpu/fp64 | B=1024 | 0.234ms | — | 0.472ms (A1-opt) | 0.789ms | 1.193s | 2.101ms (A4) | — (—) | 4.45x | 4.45x | 567.8x | — |
| local_jvp | cpu/fp64 | B=4096 | 30.977ms | — | 66.021ms (A1-opt) | 4.618ms | 4.857s | 0.102s (A4) | — (—) | 1.54x | 1.54x | 47.6x | — |
| local_jvp | cpu/fp64 | B=16384 | 1.296ms | — | 66.993ms (A1-opt) | 0.123s | 19.517s | 97.240ms (A4) | — (—) | 1.45x | 1.45x | 200.7x | — |
| local_jvp | cpu/fp64 | B=65536 | 29.994ms | — | 65.994ms (A1-opt) | 0.198s | 79.088s | 0.108s (A4) | — (—) | 1.63x | 1.63x | 734.9x | — |
| local_jvp | cpu/fp64 | B=262144 | 37.414ms | — | 83.903ms (A1-opt) | 0.228s | 312.162s | 0.113s (A4) | — (—) | 1.35x | 1.35x | 2764.5x | — |
| local_jvp | cuda/fp32 | B=32 | 0.117ms | — | 52.4µs (A1-opt-c) | 0.564ms | 48.933ms | 1.745ms (A4) | 55.2µs (A5) | 1.05x | 0.26x | 28.0x | 31.59x |
| local_jvp | cuda/fp32 | B=256 | 0.119ms | — | 51.8µs (A1-opt-c) | 0.570ms | 0.393s | 1.785ms (A4) | 53.3µs (A5) | 1.03x | 0.25x | 220.3x | 33.49x |
| local_jvp | cuda/fp32 | B=1024 | 0.118ms | — | 54.8µs (A1-opt-c) | 0.572ms | 1.545s | 1.766ms (A4) | 53.4µs (A5) | 0.97x | 0.25x | 874.7x | 33.07x |
| local_jvp | cuda/fp32 | B=4096 | 0.117ms | — | 52.5µs (A1-opt-c) | 0.575ms | 6.183s | 1.763ms (A4) | 56.2µs (A5) | 1.07x | 0.26x | 3506.8x | 31.37x |
| local_jvp | cuda/fp32 | B=16384 | 0.118ms | — | 52.0µs (A1-opt-c) | 0.579ms | 24.697s | 1.290ms (A4-Jrev) | 63.9µs (A5) | 1.23x | 0.30x | 19140.7x | 20.19x |
| local_jvp | cuda/fp32 | B=65536 | 0.119ms | — | 90.5µs (A1-opt-c) | 0.575ms | 99.178s | 1.762ms (A4) | 0.133ms (A5) | 1.46x | 0.60x | 56300.1x | 13.29x |
| local_jvp | cuda/fp32 | B=262144 | 0.215ms | — | 0.107ms (A1-opt-c) | 0.793ms | 403.413s | 1.840ms (A4) | 0.148ms (A5) | 1.39x | 0.39x | 219243.5x | 12.47x |
| local_jvp | cuda/fp64 | B=32 | 0.115ms | — | 52.7µs (A1-opt-c) | 0.570ms | 47.366ms | 1.305ms (A4-Jrev) | 55.3µs (A5) | 1.05x | 0.26x | 36.3x | 23.58x |
| local_jvp | cuda/fp64 | B=256 | 0.118ms | — | 52.1µs (A1-opt-c) | 0.565ms | 0.389s | 1.601ms (A4-Jrev) | 55.9µs (A5) | 1.07x | 0.19x | 242.7x | 28.64x |
| local_jvp | cuda/fp64 | B=1024 | 0.116ms | — | 52.3µs (A1-opt-c) | 0.572ms | 1.534s | 1.780ms (A4) | 56.2µs (A5) | 1.07x | 0.26x | 861.9x | 31.69x |
| local_jvp | cuda/fp64 | B=4096 | 0.115ms | — | 53.3µs (A1-opt-c) | 0.798ms | 6.579s | 1.763ms (A4) | 60.7µs (A5) | 1.14x | 0.28x | 3732.2x | 29.02x |
| local_jvp | cuda/fp64 | B=16384 | 0.116ms | — | 62.0µs (A1-opt-c) | 0.574ms | 24.496s | 1.764ms (A4) | 83.5µs (A5) | 1.35x | 0.39x | 13889.1x | 21.12x |
| local_jvp | cuda/fp64 | B=65536 | 0.119ms | — | 94.5µs (A1-opt-c) | 0.583ms | 99.620s | 1.833ms (A4) | 0.135ms (A5) | 1.43x | 0.58x | 54335.1x | 13.61x |
| local_jvp | cuda/fp64 | B=262144 | 0.317ms | — | 0.177ms (A1-opt-c) | 1.528ms | 405.232s | 1.882ms (A4) | 0.206ms (A5) | 1.16x | 0.30x | 215271.3x | 9.16x |
| local_jvp_scalar | cpu/fp32 | B=32 | 99.3µs | — | — | — | — | 0.427ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.195ms | — | — | — | — | 0.704ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.388ms | — | — | — | — | 0.908ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.773ms | — | — | — | — | 1.672ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.885ms | — | — | — | — | 2.579ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 61.997ms | — | — | — | — | 0.161s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 61.997ms | — | — | — | — | 0.177s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.123ms | — | — | — | — | 0.405ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.189ms | — | — | — | — | 0.729ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.396ms | — | — | — | — | 1.081ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 54.600ms | — | — | — | — | 0.159s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 52.008ms | — | — | — | — | 0.189s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 61.989ms | — | — | — | — | 0.184s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 59.997ms | — | — | — | — | 0.221s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.185ms | — | — | — | — | 0.976ms (A4g-rev) | 61.0µs (A5g-rev) | — | — | — | 16.01x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.193ms | — | — | — | — | 1.385ms (A4g-rev) | 61.7µs (A5g-rev) | — | — | — | 22.44x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.185ms | — | — | — | — | 1.345ms (A4g-rev) | 62.1µs (A5g-rev) | — | — | — | 21.68x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.185ms | — | — | — | — | 0.816ms (A4g-rev) | 64.3µs (A5g-rev) | — | — | — | 12.68x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.197ms | — | — | — | — | 0.698ms (A4g-rev) | 77.7µs (A5g-rev) | — | — | — | 8.98x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.187ms | — | — | — | — | 1.375ms (A4g-rev) | 0.171ms (A5g-rev) | — | — | — | 8.05x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.277ms | — | — | — | — | 1.190ms (A4g-rev) | 0.541ms (A5g-rev) | — | — | — | 2.20x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.186ms | — | — | — | — | 1.389ms (A4g-rev) | 65.8µs (A5g-rev) | — | — | — | 21.11x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.187ms | — | — | — | — | 1.422ms (A4g-rev) | 69.8µs (A5g-rev) | — | — | — | 20.38x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.183ms | — | — | — | — | 1.474ms (A4g-rev) | 71.6µs (A5g-rev) | — | — | — | 20.58x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.184ms | — | — | — | — | 0.769ms (A4g-rev) | 77.7µs (A5g-rev) | — | — | — | 9.90x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.184ms | — | — | — | — | 1.361ms (A4g-rev) | 0.112ms (A5g-rev) | — | — | — | 12.16x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.259ms | — | — | — | — | 1.378ms (A4g-rev) | 0.391ms (A5g-rev) | — | — | — | 3.52x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.517ms | — | — | — | — | 1.456ms (A4g-rev) | 0.959ms (A5g-rev) | — | — | — | 1.52x |
| solver | cpu/fp32 | N=4(dof=192,steps=3) | 8.843ms | — | 0.198s (A1-opt) | 0.213s | — | 0.513s (A4) | — (—) | 2.59x | 2.59x | — | — |
| solver | cpu/fp32 | N=8(dof=1536,steps=3) | 14.875ms | — | 0.189s (A1-opt) | 0.199s | — | 0.680s (A4) | — (—) | 3.60x | 3.60x | — | — |
| solver | cpu/fp32 | N=12(dof=5184,steps=3) | 20.519ms | — | 0.340s (A1-opt) | 0.353s | — | 0.804s (A4) | — (—) | 2.37x | 2.37x | — | — |
| solver | cpu/fp32 | N=16(dof=12288,steps=3) | 25.863ms | — | 0.353s (A1-opt) | 0.333s | — | 0.847s (A4) | — (—) | 2.40x | 2.40x | — | — |
| solver | cpu/fp64 | N=4(dof=192,steps=3) | 25.551ms | 0.748s | 0.504s (A1-opt) | 0.580s | — | 1.719s (A4) | — (—) | 3.41x | 3.41x | — | — |
| solver | cpu/fp64 | N=8(dof=1536,steps=3) | 41.126ms | 0.373s | 0.682s (A1-opt) | 0.674s | — | 2.282s (A4) | — (—) | 3.35x | 3.35x | — | — |
| solver | cpu/fp64 | N=12(dof=5184,steps=3) | 52.578ms | 1.063s | 0.950s (A1-opt) | 0.870s | — | 2.269s (A4) | — (—) | 2.39x | 2.39x | — | — |
| solver | cpu/fp64 | N=16(dof=12288,steps=3) | 0.633s | 10.332s | 0.507s (A1-opt) | 2.667s | — | 4.955s (A4) | — (—) | 9.78x | 9.78x | — | — |
| solver | cuda/fp32 | N=4(dof=192,steps=3) | 16.637ms | — | 72.856ms (A1-opt) | 90.682ms | — | 0.528s (A4) | 39.657ms (A5) | 0.54x | 0.54x | — | 13.31x |
| solver | cuda/fp32 | N=8(dof=1536,steps=3) | 25.536ms | — | 74.141ms (A1-opt) | 91.804ms | — | 0.521s (A4) | 40.470ms (A5) | 0.55x | 0.55x | — | 12.88x |
| solver | cuda/fp32 | N=12(dof=5184,steps=3) | 25.184ms | — | 89.224ms (A1-opt) | 0.109s | — | 0.651s (A4) | 44.194ms (A5) | 0.50x | 0.50x | — | 14.74x |
| solver | cuda/fp32 | N=16(dof=12288,steps=3) | 33.428ms | — | 84.779ms (A1-opt) | 0.109s | — | 0.644s (A4) | 44.653ms (A5) | 0.53x | 0.53x | — | 14.42x |
| solver | cuda/fp64 | N=4(dof=192,steps=3) | 50.772ms | — | 0.182s (A1-opt) | 0.235s | — | 1.501s (A4) | 84.390ms (A5) | 0.46x | 0.46x | — | 17.79x |
| solver | cuda/fp64 | N=8(dof=1536,steps=3) | 67.557ms | — | 0.212s (A1-opt) | 0.278s | — | 1.779s (A4) | 95.743ms (A5) | 0.45x | 0.45x | — | 18.58x |
| solver | cuda/fp64 | N=12(dof=5184,steps=3) | 78.259ms | — | 0.211s (A1-opt) | 0.276s | — | 1.758s (A4) | 97.024ms (A5) | 0.46x | 0.46x | — | 18.12x |
| solver | cuda/fp64 | N=16(dof=12288,steps=3) | 93.193ms | — | 0.286s (A1-opt) | 0.368s | — | 2.411s (A4) | 0.129s (A5) | 0.45x | 0.45x | — | 18.70x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | B=32 | 99.3µs | 0.427ms | 4.30x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.195ms | 0.704ms | 3.61x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.388ms | 0.908ms | 2.34x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.773ms | 1.672ms | 2.16x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.885ms | 2.579ms | 2.91x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 61.997ms | 0.161s | 2.60x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 61.997ms | 0.177s | 2.85x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.123ms | 0.405ms | 3.28x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.189ms | 0.729ms | 3.87x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.396ms | 1.081ms | 2.73x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 54.600ms | 0.159s | 2.91x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 52.008ms | 0.189s | 3.64x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 61.989ms | 0.184s | 2.97x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 59.997ms | 0.221s | 3.69x | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.185ms | 0.976ms | 5.28x | 44.5µs | 61.0µs | 1.37x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.193ms | 1.385ms | 7.18x | 44.3µs | 61.7µs | 1.39x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.185ms | 1.345ms | 7.26x | 45.3µs | 62.1µs | 1.37x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.185ms | 0.816ms | 4.42x | 44.2µs | 64.3µs | 1.46x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.197ms | 0.698ms | 3.55x | 44.6µs | 77.7µs | 1.74x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.187ms | 1.375ms | 7.36x | 73.4µs | 0.171ms | 2.32x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.277ms | 1.190ms | 4.30x | 0.121ms | 0.541ms | 4.49x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.186ms | 1.389ms | 7.48x | 44.4µs | 65.8µs | 1.48x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.187ms | 1.422ms | 7.62x | 45.2µs | 69.8µs | 1.55x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.183ms | 1.474ms | 8.07x | 44.3µs | 71.6µs | 1.62x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.184ms | 0.769ms | 4.17x | 44.1µs | 77.7µs | 1.76x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.184ms | 1.361ms | 7.41x | 59.1µs | 0.112ms | 1.89x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.259ms | 1.378ms | 5.32x | 0.126ms | 0.391ms | 3.09x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.517ms | 1.456ms | 2.82x | 0.175ms | 0.959ms | 5.48x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| field_jvp | fp32 | N=4(dof=192) | 1.867ms | 3.570ms | 0.52x | 30.884ms | 0.921ms | 33.53x | 2.03x | no |
| field_jvp | fp32 | N=8(dof=1536) | 2.182ms | 3.694ms | 0.59x | 37.170ms | 0.921ms | 40.36x | 2.37x | no |
| field_jvp | fp32 | N=12(dof=5184) | 2.958ms | 3.614ms | 0.82x | 38.214ms | 0.910ms | 42.00x | 3.25x | no |
| field_jvp | fp32 | N=16(dof=12288) | 3.153ms | 3.663ms | 0.86x | 39.111ms | 0.921ms | 42.48x | 3.42x | no |
| field_jvp | fp32 | N=24(dof=41472) | 62.002ms | 3.653ms | 16.97x | 0.118s | 0.907ms | 130.12x | 68.37x | no |
| field_jvp | fp64 | N=4(dof=192) | 1.747ms | 3.535ms | 0.49x | 29.947ms | 0.860ms | 34.82x | 2.03x | no |
| field_jvp | fp64 | N=8(dof=1536) | 2.061ms | 3.656ms | 0.56x | 36.868ms | 0.934ms | 39.47x | 2.21x | no |
| field_jvp | fp64 | N=12(dof=5184) | 2.438ms | 3.698ms | 0.66x | 39.304ms | 0.897ms | 43.80x | 2.72x | no |
| field_jvp | fp64 | N=16(dof=12288) | 18.008ms | 3.733ms | 4.82x | 55.533ms | 0.904ms | 61.41x | 19.91x | no |
| field_jvp | fp64 | N=24(dof=41472) | 63.964ms | 3.684ms | 17.36x | 0.119s | 0.900ms | 132.18x | 71.05x | no |
| local_jvp | fp32 | B=32 | 0.124ms | 52.4µs | 2.37x | 1.138ms | 55.2µs | 20.61x | 2.25x | no |
| local_jvp | fp32 | B=256 | 0.197ms | 51.8µs | 3.81x | 1.774ms | 53.3µs | 33.28x | 3.70x | no |
| local_jvp | fp32 | B=1024 | 0.450ms | 54.8µs | 8.22x | 2.086ms | 53.4µs | 39.05x | 8.43x | no |
| local_jvp | fp32 | B=4096 | 65.989ms | 52.5µs | 1256.78x | 3.092ms | 56.2µs | 55.00x | 1173.82x | no |
| local_jvp | fp32 | B=16384 | 74.010ms | 52.0µs | 1424.59x | 13.080ms | 63.9µs | 204.70x | 1158.24x | no |
| local_jvp | fp32 | B=65536 | 2.813ms | 90.5µs | 31.10x | 6.758ms | 0.133ms | 51.00x | 21.23x | no |
| local_jvp | fp32 | B=262144 | 78.995ms | 0.107ms | 741.52x | 0.113s | 0.148ms | 762.65x | 535.35x | no |
| local_jvp | fp64 | B=32 | 0.171ms | 52.7µs | 3.24x | 1.159ms | 55.3µs | 20.95x | 3.09x | no |
| local_jvp | fp64 | B=256 | 0.190ms | 52.1µs | 3.65x | 1.676ms | 55.9µs | 29.97x | 3.40x | no |
| local_jvp | fp64 | B=1024 | 0.472ms | 52.3µs | 9.02x | 2.101ms | 56.2µs | 37.40x | 8.40x | no |
| local_jvp | fp64 | B=4096 | 66.021ms | 53.3µs | 1239.04x | 0.102s | 60.7µs | 1678.78x | 1086.81x | no |
| local_jvp | fp64 | B=16384 | 66.993ms | 62.0µs | 1080.06x | 97.240ms | 83.5µs | 1164.28x | 802.13x | no |
| local_jvp | fp64 | B=65536 | 65.994ms | 94.5µs | 698.44x | 0.108s | 0.135ms | 798.89x | 489.92x | no |
| local_jvp | fp64 | B=262144 | 83.903ms | 0.177ms | 475.26x | 0.113s | 0.206ms | 549.23x | 408.11x | no |
| local_jvp_scalar | fp32 | B=32 | — | — | — | 0.427ms | 61.0µs | 7.00x | — | no |
| local_jvp_scalar | fp32 | B=256 | — | — | — | 0.704ms | 61.7µs | 11.41x | — | no |
| local_jvp_scalar | fp32 | B=1024 | — | — | — | 0.908ms | 62.1µs | 14.63x | — | no |
| local_jvp_scalar | fp32 | B=4096 | — | — | — | 1.672ms | 64.3µs | 25.99x | — | no |
| local_jvp_scalar | fp32 | B=16384 | — | — | — | 2.579ms | 77.7µs | 33.19x | — | no |
| local_jvp_scalar | fp32 | B=65536 | — | — | — | 0.161s | 0.171ms | 943.48x | — | no |
| local_jvp_scalar | fp32 | B=262144 | — | — | — | 0.177s | 0.541ms | 327.15x | — | no |
| local_jvp_scalar | fp64 | B=32 | — | — | — | 0.405ms | 65.8µs | 6.15x | — | no |
| local_jvp_scalar | fp64 | B=256 | — | — | — | 0.729ms | 69.8µs | 10.45x | — | no |
| local_jvp_scalar | fp64 | B=1024 | — | — | — | 1.081ms | 71.6µs | 15.10x | — | no |
| local_jvp_scalar | fp64 | B=4096 | — | — | — | 0.159s | 77.7µs | 2047.16x | — | no |
| local_jvp_scalar | fp64 | B=16384 | — | — | — | 0.189s | 0.112ms | 1692.05x | — | no |
| local_jvp_scalar | fp64 | B=65536 | — | — | — | 0.184s | 0.391ms | 470.96x | — | no |
| local_jvp_scalar | fp64 | B=262144 | — | — | — | 0.221s | 0.959ms | 231.00x | — | no |
| solver | fp32 | N=4(dof=192,steps=3) | 0.198s | 72.856ms | 2.72x | 0.513s | 39.657ms | 12.93x | 5.00x | no |
| solver | fp32 | N=8(dof=1536,steps=3) | 0.189s | 74.141ms | 2.55x | 0.680s | 40.470ms | 16.80x | 4.67x | no |
| solver | fp32 | N=12(dof=5184,steps=3) | 0.340s | 89.224ms | 3.81x | 0.804s | 44.194ms | 18.20x | 7.69x | no |
| solver | fp32 | N=16(dof=12288,steps=3) | 0.353s | 84.779ms | 4.16x | 0.847s | 44.653ms | 18.97x | 7.91x | no |
| solver | fp64 | N=4(dof=192,steps=3) | 0.504s | 0.182s | 2.77x | 1.719s | 84.390ms | 20.37x | 5.98x | no |
| solver | fp64 | N=8(dof=1536,steps=3) | 0.682s | 0.212s | 3.21x | 2.282s | 95.743ms | 23.83x | 7.12x | no |
| solver | fp64 | N=12(dof=5184,steps=3) | 0.950s | 0.211s | 4.50x | 2.269s | 97.024ms | 23.39x | 9.79x | no |
| solver | fp64 | N=16(dof=12288,steps=3) | 0.507s | 0.286s | 1.77x | 4.955s | 0.129s | 38.44x | 3.93x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：12 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 77.0µs | 0.1s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 47.2µs | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.101ms | 0.5s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.414ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.120ms | 0.2s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 51.9µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.138ms | 0.9s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.534ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.220ms | 0.3s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 60.3µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 1.197ms | 1.4s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 3.521ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 79.1µs | 2.5s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 45.9µs | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.168ms | 0.5s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.790ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.119ms | 0.4s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 53.6µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.202ms | 0.8s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 1.022ms | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.221ms | 0.4s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 65.2µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 2.928ms | 1.3s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 7.167ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 92.9µs | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 37.7µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.110ms | 0.9s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.265ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.610ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 59.3µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.626ms | 1.3s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.738ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 93.2µs | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 37.8µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.168ms | 0.9s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.538ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.871ms | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 65.2µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.908ms | 1.4s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 1.447ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 1 条）：
  - cuda: compile(res_action_ad_full): InductorError: AttributeError: 'StrictLessThan' object has no attribute 'diff'
- `field_jvp cpu/fp32 N=4(dof=192) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=4(dof=192) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=4(dof=192) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=4(dof=192) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=4(dof=192) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=4(dof=192) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=8(dof=1536) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=8(dof=1536) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=8(dof=1536) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=8(dof=1536) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=8(dof=1536) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=8(dof=1536) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=12(dof=5184) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=12(dof=5184) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=12(dof=5184) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=12(dof=5184) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=12(dof=5184) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=12(dof=5184) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=16(dof=12288) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=16(dof=12288) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=16(dof=12288) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=16(dof=12288) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=16(dof=12288) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=16(dof=12288) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=24(dof=41472) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cpu/fp32 N=24(dof=41472) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=24(dof=41472) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=24(dof=41472) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=24(dof=41472) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=24(dof=41472) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `solver cpu/fp32 N=4(dof=192,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cpu/fp32 N=4(dof=192,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=4(dof=192,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=4(dof=192,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=4(dof=192,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=4(dof=192,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cpu/fp32 N=8(dof=1536,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cpu/fp32 N=8(dof=1536,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=8(dof=1536,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=8(dof=1536,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- （其余 14 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c09.py --out results/C09 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C09
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 528
  rows_ok: 454
  rows_negative: 54
  compile_failures: 1
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 1.692e-11
```
