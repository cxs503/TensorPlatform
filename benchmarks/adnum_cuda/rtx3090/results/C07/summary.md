# C07 — Conservative Nonlinear Diffusion & Matrix-Free Newton-Krylov (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorBench` @ `ed1c2e52cfa7`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：568（OK=465, 异常/负面=83）
- FP64 全方法相对解析参考最大误差：`8.858e-10`

## 摘要 / Abstract
本目录记录 `C07` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C07` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='diffusion', alpha=10.0`）完全一致：`-d[(1+alpha*u^2)du/dx]/dx=f`，制造解 `u*(x)=sin(pi*x)`，`u(0)=u(1)=0`，GMRES `rtol=1e-7, atol=1e-10, restart=30, maxiter=10`，冻结系数三对角预条件，Armijo 回溯线搜索，外迭代收敛判据 `RMS < 1e-8`（上限 150 步）。
- 三层规模含义：`local_jvp` / `local_jvp_scalar` 中 `B` 为面通量单元批大小（默认 `32..524288`）；`assembly` 中 `n` 为网格内部节点数（默认 `31,127,1023,4095,32767`，覆盖原仓 `memory_probe.py` 4095/32767 档）；`solver` 中 `n` 为完整非线性求解自由度数（默认 `31,63,127,511,2047`）。
- 方法定义：`A0` 为无 AD 面通量/全局残差；`A1-orig` 为原仓 `scipy` CSC 构造+`splu`/`gmres` 路径（CPU FP64 only，CUDA/FP32 记 `UNSUPPORTED`）；`A1-opt` 为纯 PyTorch 无矩阵解析 JVP（求解器走同框架 Newton-Krylov，保证与 A4/A5 公平对比；另附 `A1-direct` 显式三对角直接求解对照）；`A2` 为方向归一化中心差分 FD-JVP（沿用原仓 `sensitivity.py` 归一化公式，规避未归一化 FD-JVP 在 GMRES 下不收敛的已知缺陷）；`A3`/`A3-orig` 为显式三色 AD 雅可比组装/直接求解（3 次 JVP + 显式三对角存储）；`A4` 为矩阵无关单次 `torch.func.jvp`（零计算图滞留）；`A4-mixed` 为 CUDA JVP + CPU `splu` 混布路径对照；`A5` 为 `torch.compile(jvp)` + 纯 GPU GMRES（含批量内积+二次正交化+小矩阵 CPU Givens 旋转，预条件 `n<=512` 用设备内 LU、`n>512` 用 PCR 三对角求解）。
- FP32 单独成组：面通量层沿用 harness 容差；完整求解器因 `1/h^2` 放大与 GMRES 舍入，外层阈值放宽至 `1e-3`（GMRES `rtol=1e-4, atol=1e-6`）并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | n=31 | 70.2µs | — | 0.106ms (A1-opt) | 0.184ms | 5.256ms | 1.245ms (A4) | — (—) | 11.73x | 11.73x | 4.2x | — |
| assembly | cpu/fp32 | n=127 | 75.7µs | — | 0.105ms (A1-opt) | 0.195ms | 5.384ms | 1.299ms (A4) | — (—) | 12.37x | 12.37x | 4.1x | — |
| assembly | cpu/fp32 | n=1023 | — | — | 0.125ms (A1-opt) | 0.212ms | 6.148ms | 1.397ms (A4) | — (—) | 11.20x | 11.20x | 4.4x | — |
| assembly | cpu/fp32 | n=4095 | — | — | 0.135ms (A1-opt) | 0.232ms | 6.886ms | 1.441ms (A4) | — (—) | 10.64x | 10.64x | 4.8x | — |
| assembly | cpu/fp32 | n=32767 | — | — | 0.299ms (A1-opt) | 0.494ms | 25.003ms | 1.787ms (A4) | — (—) | 5.97x | 5.97x | 14.0x | — |
| assembly | cpu/fp64 | n=31 | 55.3µs | 0.556ms | 87.0µs (A1-opt) | 0.147ms | 7.073ms | 1.175ms (A4) | — (—) | 13.50x | 13.50x | 6.0x | — |
| assembly | cpu/fp64 | n=127 | 64.1µs | 0.410ms | 97.5µs (A1-opt) | 0.163ms | 5.577ms | 1.306ms (A4) | — (—) | 13.40x | 13.40x | 4.3x | — |
| assembly | cpu/fp64 | n=1023 | 69.9µs | 0.472ms | 0.109ms (A1-opt) | 0.184ms | 5.825ms | 1.350ms (A4) | — (—) | 12.44x | 12.44x | 4.3x | — |
| assembly | cpu/fp64 | n=4095 | 84.6µs | 0.586ms | 0.131ms (A1-opt) | 0.225ms | 25.987ms | 1.426ms (A4) | — (—) | 10.90x | 10.90x | 18.2x | — |
| assembly | cpu/fp64 | n=32767 | 0.256ms | 1.690ms | 0.454ms (A1-opt) | 0.794ms | 24.996ms | 2.083ms (A4) | — (—) | 4.59x | 4.59x | 12.0x | — |
| assembly | cuda/fp32 | n=31 | 0.181ms | — | 0.177ms (A1-opt-c) | 0.504ms | 7.094ms | 1.686ms (A4) | 0.197ms (A5) | 1.12x | 0.75x | 4.2x | 8.54x |
| assembly | cuda/fp32 | n=127 | 0.181ms | — | 0.180ms (A1-opt-c) | 0.487ms | 7.084ms | 1.695ms (A4) | 0.196ms (A5) | 1.09x | 0.73x | 4.2x | 8.64x |
| assembly | cuda/fp32 | n=1023 | — | — | 0.185ms (A1-opt-c) | 0.500ms | 7.090ms | 1.743ms (A4) | 0.268ms (A5) | 1.45x | 0.95x | 4.1x | 6.49x |
| assembly | cuda/fp32 | n=4095 | — | — | 0.182ms (A1-opt-c) | 0.507ms | 7.219ms | 1.753ms (A4) | 0.203ms (A5) | 1.12x | 0.76x | 4.1x | 8.62x |
| assembly | cuda/fp32 | n=32767 | — | — | 0.185ms (A1-opt-c) | 0.606ms | 7.492ms | 1.735ms (A4) | 0.207ms (A5) | 1.12x | 0.76x | 4.3x | 8.37x |
| assembly | cuda/fp64 | n=31 | 0.178ms | — | 0.182ms (A1-opt-c) | 0.485ms | 6.888ms | 1.663ms (A4) | 0.194ms (A5) | 1.06x | 0.73x | 4.1x | 8.59x |
| assembly | cuda/fp64 | n=127 | 0.179ms | — | 0.178ms (A1-opt-c) | 0.499ms | 8.121ms | 1.659ms (A4) | 0.200ms (A5) | 1.12x | 0.76x | 4.9x | 8.31x |
| assembly | cuda/fp64 | n=1023 | 0.185ms | — | 0.185ms (A1-opt-c) | 0.497ms | 7.143ms | 1.697ms (A4) | 0.206ms (A5) | 1.11x | 0.75x | 4.2x | 8.25x |
| assembly | cuda/fp64 | n=4095 | 0.182ms | — | 0.189ms (A1-opt-c) | 0.502ms | 7.044ms | 2.259ms (A4) | 0.202ms (A5) | 1.07x | 0.76x | 3.1x | 11.17x |
| assembly | cuda/fp64 | n=32767 | 0.186ms | — | 0.183ms (A1-opt-c) | 0.544ms | 7.233ms | 1.711ms (A4) | 0.205ms (A5) | 1.12x | 0.76x | 4.2x | 8.33x |
| local_jvp | cpu/fp32 | B=32 | 41.7µs | — | 71.3µs (A1-opt) | 0.234ms | 34.274ms | 0.869ms (A4-Jrev) | — (—) | 12.19x | 12.19x | 39.4x | — |
| local_jvp | cpu/fp32 | B=256 | 48.6µs | — | 83.8µs (A1-opt) | 0.255ms | 0.277s | 0.985ms (A4-Jrev) | — (—) | 11.74x | 11.74x | 281.0x | — |
| local_jvp | cpu/fp32 | B=1024 | 49.4µs | — | 88.2µs (A1-opt) | 0.274ms | 1.123s | 1.026ms (A4-Jrev) | — (—) | 11.64x | 11.64x | 1093.9x | — |
| local_jvp | cpu/fp32 | B=4096 | 57.3µs | — | 0.102ms (A1-opt) | 0.380ms | 4.434s | 1.077ms (A4-Jrev) | — (—) | 10.60x | 10.60x | 4117.1x | — |
| local_jvp | cpu/fp32 | B=16384 | 86.2µs | — | 0.167ms (A1-opt) | 11.938ms | 17.633s | 1.303ms (A4-Jrev) | — (—) | 7.79x | 7.79x | 13529.3x | — |
| local_jvp | cpu/fp32 | B=65536 | 42.004ms | — | 81.982ms (A1-opt) | 0.219s | 71.757s | 17.118ms (A4) | — (—) | 0.21x | 0.21x | 4191.9x | — |
| local_jvp | cpu/fp32 | B=262144 | 0.251ms | — | 0.598ms (A1-opt) | 2.426ms | 298.094s | 0.160s (A4) | — (—) | 267.37x | 267.37x | 1864.0x | — |
| local_jvp | cpu/fp64 | B=32 | 34.3µs | — | 57.3µs (A1-opt) | 0.206ms | 32.056ms | 0.835ms (A4-Jrev) | — (—) | 14.58x | 14.58x | 38.4x | — |
| local_jvp | cpu/fp64 | B=256 | 37.2µs | — | 67.3µs (A1-opt) | 0.245ms | 0.259s | 0.949ms (A4-Jrev) | — (—) | 14.10x | 14.10x | 272.6x | — |
| local_jvp | cpu/fp64 | B=1024 | 39.6µs | — | 71.7µs (A1-opt) | 0.257ms | 1.043s | 0.976ms (A4-Jrev) | — (—) | 13.61x | 13.61x | 1068.2x | — |
| local_jvp | cpu/fp64 | B=4096 | 48.2µs | — | 92.9µs (A1-opt) | 0.378ms | 4.127s | 1.073ms (A4-Jrev) | — (—) | 11.56x | 11.56x | 3844.5x | — |
| local_jvp | cpu/fp64 | B=16384 | 91.2µs | — | 0.198ms (A1-opt) | 12.549ms | 16.601s | 1.468ms (A4-Jrev) | — (—) | 7.42x | 7.42x | 11306.1x | — |
| local_jvp | cpu/fp64 | B=65536 | 47.987ms | — | 92.002ms (A1-opt) | 0.238s | 65.691s | 3.031ms (A4) | — (—) | 0.03x | 0.03x | 21670.5x | — |
| local_jvp | cpu/fp64 | B=262144 | 45.580ms | — | 93.910ms (A1-opt) | 0.245s | 265.313s | 9.722ms (A4-Jrev) | — (—) | 0.10x | 0.10x | 27289.3x | — |
| local_jvp | cuda/fp32 | B=32 | 0.107ms | — | 52.9µs (A1-opt-c) | 0.535ms | 45.488ms | 1.779ms (A4) | 58.1µs (A5-Jrev) | 1.10x | 0.32x | 25.6x | 30.62x |
| local_jvp | cuda/fp32 | B=256 | 0.106ms | — | 0.104ms (A1-opt-c) | 0.539ms | 0.360s | 1.774ms (A4) | 60.5µs (A5-Jrev) | 0.58x | 0.33x | 203.0x | 29.33x |
| local_jvp | cuda/fp32 | B=1024 | 0.107ms | — | 74.3µs (A1-opt-c) | 0.540ms | 1.474s | 1.826ms (A4) | 60.3µs (A5-Jrev) | 0.81x | 0.33x | 806.9x | 30.27x |
| local_jvp | cuda/fp32 | B=4096 | 0.106ms | — | 51.6µs (A1-opt-c) | 0.534ms | 5.802s | 1.360ms (A4-Jrev) | 63.3µs (A5-Jrev) | 1.23x | 0.35x | 4266.6x | 21.47x |
| local_jvp | cuda/fp32 | B=16384 | 0.107ms | — | 51.9µs (A1-opt-c) | 0.535ms | 24.071s | 1.977ms (A4-Jrev) | 71.8µs (A5) | 1.38x | 0.39x | 12178.6x | 27.53x |
| local_jvp | cuda/fp32 | B=65536 | 0.107ms | — | 52.5µs (A1-opt-c) | 0.541ms | 96.206s | 1.829ms (A4) | 76.4µs (A5) | 1.45x | 0.42x | 52594.7x | 23.96x |
| local_jvp | cuda/fp32 | B=262144 | 0.107ms | — | 76.0µs (A1-opt-c) | 0.545ms | 373.371s | 1.772ms (A4) | 0.118ms (A5) | 1.56x | 0.64x | 210741.3x | 14.97x |
| local_jvp | cuda/fp64 | B=32 | 0.104ms | — | 51.9µs (A1-opt-c) | 0.533ms | 44.707ms | 1.694ms (A4) | 57.5µs (A5) | 1.11x | 0.31x | 26.4x | 29.45x |
| local_jvp | cuda/fp64 | B=256 | 0.146ms | — | 52.1µs (A1-opt-c) | 0.535ms | 0.361s | 1.313ms (A4-Jrev) | 60.3µs (A5) | 1.16x | 0.33x | 275.3x | 21.80x |
| local_jvp | cuda/fp64 | B=1024 | 0.106ms | — | 51.3µs (A1-opt-c) | 0.533ms | 1.418s | 1.277ms (A4-Jrev) | 60.9µs (A5) | 1.19x | 0.34x | 1110.1x | 20.97x |
| local_jvp | cuda/fp64 | B=4096 | 0.106ms | — | 51.0µs (A1-opt-c) | 0.545ms | 5.753s | 1.325ms (A4-Jrev) | 61.2µs (A5) | 1.20x | 0.34x | 4340.3x | 21.64x |
| local_jvp | cuda/fp64 | B=16384 | 0.106ms | — | 52.4µs (A1-opt-c) | 0.531ms | 22.761s | 1.675ms (A4) | 62.6µs (A5) | 1.19x | 0.35x | 13589.5x | 26.76x |
| local_jvp | cuda/fp64 | B=65536 | 0.107ms | — | 57.4µs (A1-opt-c) | 0.541ms | 91.351s | 1.711ms (A4) | 70.4µs (A5) | 1.23x | 0.39x | 53399.3x | 24.32x |
| local_jvp | cuda/fp64 | B=262144 | 0.110ms | — | 98.3µs (A1-opt-c) | 0.540ms | 360.090s | 1.691ms (A4) | 0.136ms (A5) | 1.39x | 0.74x | 212924.2x | 12.42x |
| local_jvp_scalar | cpu/fp32 | B=32 | 78.1µs | — | — | — | — | 0.322ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 73.4µs | — | — | — | — | 0.331ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.109ms | — | — | — | — | 0.483ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.126ms | — | — | — | — | 0.533ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.183ms | — | — | — | — | 0.660ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 78.007ms | — | — | — | — | 0.210s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 73.998ms | — | — | — | — | 0.198s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 56.2µs | — | — | — | — | 0.284ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 85.3µs | — | — | — | — | 0.415ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 88.6µs | — | — | — | — | 0.444ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.109ms | — | — | — | — | 0.529ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 0.197ms | — | — | — | — | 0.766ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.514ms | — | — | — | — | 1.877ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.737ms | — | — | — | — | 5.200ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.166ms | — | — | — | — | 0.645ms (A4g-rev) | 58.7µs (A5g-rev) | — | — | — | 10.98x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.180ms | — | — | — | — | 0.819ms (A4g-rev) | 61.9µs (A5g-rev) | — | — | — | 13.24x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.168ms | — | — | — | — | 1.181ms (A4g-rev) | 61.3µs (A5g-rev) | — | — | — | 19.28x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.169ms | — | — | — | — | 1.318ms (A4g-rev) | 62.1µs (A5g-rev) | — | — | — | 21.22x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.170ms | — | — | — | — | 0.745ms (A4g-rev) | 64.1µs (A5g-rev) | — | — | — | 11.63x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.170ms | — | — | — | — | 1.175ms (A4g-rev) | 75.5µs (A5g-rev) | — | — | — | 15.56x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.176ms | — | — | — | — | 1.168ms (A4g-rev) | 0.104ms (A5g-rev) | — | — | — | 11.28x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.167ms | — | — | — | — | 1.258ms (A4g-rev) | 64.0µs (A5g-rev) | — | — | — | 19.64x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.168ms | — | — | — | — | 0.635ms (A4g-rev) | 68.7µs (A5g-rev) | — | — | — | 9.25x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.167ms | — | — | — | — | 1.199ms (A4g-rev) | 71.1µs (A5g-rev) | — | — | — | 16.86x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.166ms | — | — | — | — | 1.185ms (A4g-rev) | 74.3µs (A5g-rev) | — | — | — | 15.95x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.170ms | — | — | — | — | 1.194ms (A4g-rev) | 80.2µs (A5g-rev) | — | — | — | 14.89x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.177ms | — | — | — | — | 1.162ms (A4g-rev) | 0.109ms (A5g-rev) | — | — | — | 10.61x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.174ms | — | — | — | — | 0.703ms (A4g-rev) | 0.190ms (A5g-rev) | — | — | — | 3.70x |
| solver | cpu/fp32 | n=31 | — | — | 13.150ms (A1-opt) | — | 37.325ms | 0.103s (A4) | — (—) | 7.85x | 7.85x | 0.4x | — |
| solver | cpu/fp32 | n=63 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | n=31 | — | 17.791ms | 16.369ms (A1-opt) | 28.693ms | 42.022ms | 0.141s (A4) | — (—) | 8.61x | 8.61x | 0.3x | — |
| solver | cpu/fp64 | n=63 | — | 19.036ms | 17.571ms (A1-opt) | 30.124ms | 41.840ms | 0.141s (A4) | — (—) | 8.05x | 8.05x | 0.3x | — |
| solver | cpu/fp64 | n=127 | — | 20.041ms | 18.483ms (A1-opt) | 31.937ms | 45.852ms | 0.162s (A4) | — (—) | 8.76x | 8.76x | 0.3x | — |
| solver | cpu/fp64 | n=511 | — | 26.213ms | 24.164ms (A1-opt) | 43.768ms | 47.364ms | 0.173s (A4) | — (—) | 7.16x | 7.16x | 0.3x | — |
| solver | cpu/fp64 | n=2047 | — | 38.596ms | 34.677ms (A1-opt) | — | 59.130ms | 0.190s (A4) | — (—) | 5.48x | 5.48x | 0.3x | — |
| solver | cuda/fp32 | n=31 | — | — | 32.305ms (A1-opt) | — | 51.064ms | 0.130s (A4) | 32.245ms (A5) | 1.00x | 1.00x | 0.4x | 4.04x |
| solver | cuda/fp32 | n=63 | — | — | — | — | — | 0.129s (A4) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=31 | — | — | 44.945ms (A1-opt) | 55.390ms | 58.568ms | 0.182s (A4) | 45.218ms (A5) | 1.01x | 1.01x | 0.3x | 4.02x |
| solver | cuda/fp64 | n=63 | — | — | 46.916ms (A1-opt) | 58.320ms | 57.863ms | 0.185s (A4) | 46.206ms (A5) | 0.98x | 0.98x | 0.3x | 4.00x |
| solver | cuda/fp64 | n=127 | — | — | 48.131ms (A1-opt) | 59.702ms | 59.382ms | 0.199s (A4) | 46.908ms (A5) | 0.97x | 0.97x | 0.3x | 4.25x |
| solver | cuda/fp64 | n=511 | — | — | 66.666ms (A1-opt) | 83.254ms | 74.949ms | 0.199s (A4-mixed) | 64.984ms (A5) | 0.97x | 0.97x | 0.4x | 3.06x |
| solver | cuda/fp64 | n=2047 | — | — | 0.252s (A1-opt) | — | 81.458ms | 0.401s (A4) | 0.251s (A5) | 0.99x | 0.99x | 0.2x | 1.60x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | B=32 | 78.1µs | 0.322ms | 4.13x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 73.4µs | 0.331ms | 4.50x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.109ms | 0.483ms | 4.43x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.126ms | 0.533ms | 4.22x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 0.183ms | 0.660ms | 3.61x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 78.007ms | 0.210s | 2.69x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 73.998ms | 0.198s | 2.67x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 56.2µs | 0.284ms | 5.06x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 85.3µs | 0.415ms | 4.86x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 88.6µs | 0.444ms | 5.01x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.109ms | 0.529ms | 4.84x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 0.197ms | 0.766ms | 3.88x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.514ms | 1.877ms | 3.65x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.737ms | 5.200ms | 7.06x | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.166ms | 0.645ms | 3.89x | 44.3µs | 58.7µs | 1.32x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.180ms | 0.819ms | 4.56x | 43.7µs | 61.9µs | 1.42x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.168ms | 1.181ms | 7.02x | 44.5µs | 61.3µs | 1.38x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.169ms | 1.318ms | 7.80x | 74.2µs | 62.1µs | 0.84x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.170ms | 0.745ms | 4.38x | 43.9µs | 64.1µs | 1.46x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.170ms | 1.175ms | 6.91x | 46.0µs | 75.5µs | 1.64x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.176ms | 1.168ms | 6.64x | 53.2µs | 0.104ms | 1.95x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.167ms | 1.258ms | 7.54x | 45.5µs | 64.0µs | 1.41x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.168ms | 0.635ms | 3.78x | 45.5µs | 68.7µs | 1.51x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.167ms | 1.199ms | 7.18x | 44.3µs | 71.1µs | 1.61x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.166ms | 1.185ms | 7.14x | 45.8µs | 74.3µs | 1.62x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.170ms | 1.194ms | 7.02x | 50.6µs | 80.2µs | 1.59x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.177ms | 1.162ms | 6.58x | 71.0µs | 0.109ms | 1.54x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.174ms | 0.703ms | 4.03x | 94.7µs | 0.190ms | 2.01x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | n=31 | 0.106ms | 0.177ms | 0.60x | 1.245ms | 0.197ms | 6.31x | 0.54x | YES(GPU更慢) |
| assembly | fp32 | n=127 | 0.105ms | 0.180ms | 0.58x | 1.299ms | 0.196ms | 6.62x | 0.54x | YES(GPU更慢) |
| assembly | fp32 | n=1023 | 0.125ms | 0.185ms | 0.67x | 1.397ms | 0.268ms | 5.21x | 0.46x | YES(GPU更慢) |
| assembly | fp32 | n=4095 | 0.135ms | 0.182ms | 0.74x | 1.441ms | 0.203ms | 7.08x | 0.67x | YES(GPU更慢) |
| assembly | fp32 | n=32767 | 0.299ms | 0.185ms | 1.61x | 1.787ms | 0.207ms | 8.61x | 1.44x | no |
| assembly | fp64 | n=31 | 87.0µs | 0.182ms | 0.48x | 1.175ms | 0.194ms | 6.07x | 0.45x | YES(GPU更慢) |
| assembly | fp64 | n=127 | 97.5µs | 0.178ms | 0.55x | 1.306ms | 0.200ms | 6.54x | 0.49x | YES(GPU更慢) |
| assembly | fp64 | n=1023 | 0.109ms | 0.185ms | 0.59x | 1.350ms | 0.206ms | 6.56x | 0.53x | YES(GPU更慢) |
| assembly | fp64 | n=4095 | 0.131ms | 0.189ms | 0.69x | 1.426ms | 0.202ms | 7.05x | 0.65x | YES(GPU更慢) |
| assembly | fp64 | n=32767 | 0.454ms | 0.183ms | 2.48x | 2.083ms | 0.205ms | 10.14x | 2.21x | no |
| local_jvp | fp32 | B=32 | 71.3µs | 52.9µs | 1.35x | 0.869ms | 58.1µs | 14.96x | 1.23x | no |
| local_jvp | fp32 | B=256 | 83.8µs | 0.104ms | 0.81x | 0.985ms | 60.5µs | 16.28x | 1.39x | no |
| local_jvp | fp32 | B=1024 | 88.2µs | 74.3µs | 1.19x | 1.026ms | 60.3µs | 17.01x | 1.46x | no |
| local_jvp | fp32 | B=4096 | 0.102ms | 51.6µs | 1.97x | 1.077ms | 63.3µs | 17.00x | 1.60x | no |
| local_jvp | fp32 | B=16384 | 0.167ms | 51.9µs | 3.22x | 1.303ms | 71.8µs | 18.15x | 2.33x | no |
| local_jvp | fp32 | B=65536 | 81.982ms | 52.5µs | 1560.80x | 17.118ms | 76.4µs | 224.20x | 1073.75x | no |
| local_jvp | fp32 | B=262144 | 0.598ms | 76.0µs | 7.87x | 0.160s | 0.118ms | 1351.69x | 5.06x | no |
| local_jvp | fp64 | B=32 | 57.3µs | 51.9µs | 1.11x | 0.835ms | 57.5µs | 14.52x | 1.00x | YES(GPU更慢) |
| local_jvp | fp64 | B=256 | 67.3µs | 52.1µs | 1.29x | 0.949ms | 60.3µs | 15.74x | 1.12x | no |
| local_jvp | fp64 | B=1024 | 71.7µs | 51.3µs | 1.40x | 0.976ms | 60.9µs | 16.03x | 1.18x | no |
| local_jvp | fp64 | B=4096 | 92.9µs | 51.0µs | 1.82x | 1.073ms | 61.2µs | 17.53x | 1.52x | no |
| local_jvp | fp64 | B=16384 | 0.198ms | 52.4µs | 3.78x | 1.468ms | 62.6µs | 23.46x | 3.16x | no |
| local_jvp | fp64 | B=65536 | 92.002ms | 57.4µs | 1602.87x | 3.031ms | 70.4µs | 43.09x | 1307.68x | no |
| local_jvp | fp64 | B=262144 | 93.910ms | 98.3µs | 955.75x | 9.722ms | 0.136ms | 71.38x | 689.47x | no |
| local_jvp_scalar | fp32 | B=32 | — | — | — | 0.322ms | 58.7µs | 5.49x | — | no |
| local_jvp_scalar | fp32 | B=256 | — | — | — | 0.331ms | 61.9µs | 5.34x | — | no |
| local_jvp_scalar | fp32 | B=1024 | — | — | — | 0.483ms | 61.3µs | 7.88x | — | no |
| local_jvp_scalar | fp32 | B=4096 | — | — | — | 0.533ms | 62.1µs | 8.58x | — | no |
| local_jvp_scalar | fp32 | B=16384 | — | — | — | 0.660ms | 64.1µs | 10.30x | — | no |
| local_jvp_scalar | fp32 | B=65536 | — | — | — | 0.210s | 75.5µs | 2780.61x | — | no |
| local_jvp_scalar | fp32 | B=262144 | — | — | — | 0.198s | 0.104ms | 1910.70x | — | no |
| local_jvp_scalar | fp64 | B=32 | — | — | — | 0.284ms | 64.0µs | 4.44x | — | no |
| local_jvp_scalar | fp64 | B=256 | — | — | — | 0.415ms | 68.7µs | 6.03x | — | no |
| local_jvp_scalar | fp64 | B=1024 | — | — | — | 0.444ms | 71.1µs | 6.24x | — | no |
| local_jvp_scalar | fp64 | B=4096 | — | — | — | 0.529ms | 74.3µs | 7.11x | — | no |
| local_jvp_scalar | fp64 | B=16384 | — | — | — | 0.766ms | 80.2µs | 9.54x | — | no |
| local_jvp_scalar | fp64 | B=65536 | — | — | — | 1.877ms | 0.109ms | 17.14x | — | no |
| local_jvp_scalar | fp64 | B=262144 | — | — | — | 5.200ms | 0.190ms | 27.33x | — | no |
| solver | fp32 | n=31 | 13.150ms | 32.305ms | 0.41x | 0.103s | 32.245ms | 3.20x | 0.41x | YES(GPU更慢) |
| solver | fp32 | n=63 | — | — | — | — | 0.129s | — | — | no |
| solver | fp32 | n=127 | — | — | — | — | — | — | — | no |
| solver | fp32 | n=511 | — | — | — | — | — | — | — | no |
| solver | fp32 | n=2047 | — | — | — | — | — | — | — | no |
| solver | fp64 | n=31 | 16.369ms | 44.945ms | 0.36x | 0.141s | 45.218ms | 3.12x | 0.36x | YES(GPU更慢) |
| solver | fp64 | n=63 | 17.571ms | 46.916ms | 0.37x | 0.141s | 46.206ms | 3.06x | 0.38x | YES(GPU更慢) |
| solver | fp64 | n=127 | 18.483ms | 48.131ms | 0.38x | 0.162s | 46.908ms | 3.45x | 0.39x | YES(GPU更慢) |
| solver | fp64 | n=511 | 24.164ms | 66.666ms | 0.36x | 0.173s | 64.984ms | 2.66x | 0.37x | YES(GPU更慢) |
| solver | fp64 | n=2047 | 34.677ms | 0.252s | 0.14x | 0.190s | 0.251s | 0.76x | 0.14x | YES(GPU更慢) |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：17 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 81.2µs | 0.3s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 45.0µs | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 84.5µs | 0.4s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 70.7µs | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.128ms | 0.6s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 57.9µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.126ms | 0.7s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.117ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.189ms | 0.9s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 56.0µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.456ms | 1.1s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 0.372ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 79.8µs | 6.8s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 46.7µs | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.114ms | 0.4s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.121ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.138ms | 0.8s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 68.0µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.123ms | 0.7s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 0.162ms | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.247ms | 0.9s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 60.1µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 0.553ms | 1.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 0.555ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 77.9µs | 0.3s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 37.6µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.108ms | 0.8s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 51.9µs | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.462ms | 0.7s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 56.6µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.997ms | 0.9s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.102ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 76.7µs | 0.3s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 37.2µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.111ms | 0.8s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 82.2µs | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.561ms | 0.7s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 62.0µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.938ms | 0.9s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.190ms | 0.0s |  |

- `assembly cpu/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cpu/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cpu/fp32 n=1023 A0`: **FAIL_ACC** — rel_err=5.107e-03 > tol=1.0e-03
- `assembly cpu/fp32 n=1023 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=1023 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=1023 A0`: **FAIL_ACC** — rel_err=5.107e-03 > tol=1.0e-03
- `assembly cuda/fp32 n=1023 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cpu/fp32 n=4095 A0`: **FAIL_ACC** — rel_err=9.013e-02 > tol=1.0e-03
- `assembly cpu/fp32 n=4095 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=4095 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=4095 A0`: **FAIL_ACC** — rel_err=9.013e-02 > tol=1.0e-03
- `assembly cuda/fp32 n=4095 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cpu/fp32 n=32767 A0`: **FAIL_ACC** — rel_err=5.998e+00 > tol=1.0e-03
- `assembly cpu/fp32 n=32767 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp64 n=32767 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `assembly cuda/fp32 n=32767 A0`: **FAIL_ACC** — rel_err=5.998e+00 > tol=1.0e-03
- `assembly cuda/fp32 n=32767 A1-orig`: **UNSUPPORTED** — repo analytic() + CSC matvec is CPU FP64 only
- `solver cpu/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cpu/fp32 n=31 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=199 rms=4.23e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common criterion
- `solver cuda/fp64 n=31 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=31 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=16 rms=4.23e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=4.02e-01); solver did not converge under the common criterion
- `solver cpu/fp32 n=63 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cpu/fp32 n=63 A1-opt`: **NO_CONVERGE** — matrix-free analytic JVP Newton-Krylov; iters=6 krylov=44 rms=1.12e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cpu/fp32 n=63 A1-direct`: **NO_CONVERGE** — explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.34e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cpu/fp32 n=63 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=203 rms=4.19e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common criterion
- `solver cpu/fp32 n=63 A3`: **NO_CONVERGE** — explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.34e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cpu/fp32 n=63 A4`: **NO_CONVERGE** — matrix-free torch.func.jvp Newton-Krylov; iters=6 krylov=45 rms=1.15e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp64 n=63 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=63 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- `solver cuda/fp32 n=63 A1-opt`: **NO_CONVERGE** — matrix-free analytic JVP Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A1-direct`: **NO_CONVERGE** — explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A2`: **NO_CONVERGE** — direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=17 rms=4.19e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.61e+00); solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A3`: **NO_CONVERGE** — explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cuda/fp32 n=63 A5`: **NO_CONVERGE** — A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=6 krylov=36 rms=1.37e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the common criterion
- `solver cpu/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only)
- （其余 43 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c07.py --out results/C07 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C07
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 568
  rows_ok: 465
  rows_negative: 83
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.858e-10
```
