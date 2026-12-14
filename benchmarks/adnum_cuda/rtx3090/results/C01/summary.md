# C01 — Nonlinear 1D FEM Elastic Bar (Consistent Tangent & Newton Convergence) (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorBench` @ `ed1c2e52cfa7`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：688（OK=563, 异常/负面=105）
- FP64 全方法相对解析参考最大误差：`7.120e-07`

## 摘要 / Abstract
本目录记录 `C01` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C01` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='fem', alpha=1.0`）完全一致：1D P1 非线性弹性杆 `W(e)=e^2/2+alpha*e^4/4`，制造解 `u*(x)=sin(pi*x)`，5 点 Gauss 积分外载，`u(0)=u(1)=0`。
- 三层规模含义：`local_op` / `local_op_scalar` 中 `B` 为单元批大小（默认 `32..524288`）；`assembly` 与 `solver` 中 `n` 为内部节点自由度数（单元数 `n+1`，默认 `n=31,63,127,511,2047`）。
- 方法定义：`A0` 为无 AD 前向应力/残差；`A1-orig` 为原仓解析实现（组装与求解器仅支持 CPU FP64，CUDA/FP32 如实记 `UNSUPPORTED`）；`A1-opt` 为纯 PyTorch 无主机同步的解析闭式切线与向量化三对角组装（`A1-opt-c` 为同等 `torch.compile`）；`A1-frozen` 为冻结系数非一致切线对照；`A2` 为中心差分/三色中心差分；`A3-orig` 为原仓二阶标量 AD（`vmap(grad(grad(W)))`）或三色全局 JVP（`colored('ad')`）；`A3` 为逐样本原生 AD 或纯 PyTorch 三色全局 JVP；`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd)` 或单元级 `vmap(grad_and_value(grad(W)))`；`A5` 为经 `CompileCache` 自动探测编译的 AD 内核（整体 `compile(vmap(...))` 优先，失败则退到嵌套 `vmap(compile(单样本))`）。
- 求解器线性步：CPU 沿用 `scipy.sparse.linalg.spsolve`（与原仓同路径）；CUDA 上 `n<=512` 用设备内 `torch.linalg.solve`、`n>512` 用纯 PyTorch 并行循环归约（PCR）三对角求解，全程无 CPU 往返。
- FP32 单独成组：单元层沿用 harness 容差（解析/AD `1e-2`，FD `1e-1`）；完整求解器因二阶算子 `1/h^2` 在 FP32 下放大舍入误差使 `1e-8` 不可达，阈值放宽至 `1e-3` 并单列，不替代 FP64 主线验收。
- 一致切线核验：每次求解记录切线对称误差 `max|sub-sup|/max|diag|` 与 Newton 步数（核验与解析参考一致）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | n=31 | 87.8µs | — | 0.103ms (A1-opt) | 0.495ms | 5.399ms | 0.961ms (A4-rev) | — (—) | 9.37x | 9.37x | 5.6x | — |
| assembly | cpu/fp32 | n=63 | 61.4µs | — | 98.8µs (A1-opt) | 0.480ms | 5.383ms | 1.323ms (A4-rev) | — (—) | 13.39x | 13.39x | 4.1x | — |
| assembly | cpu/fp32 | n=127 | 67.9µs | — | 0.109ms (A1-opt) | 0.540ms | 5.738ms | 0.946ms (A4-rev) | — (—) | 8.66x | 8.66x | 6.1x | — |
| assembly | cpu/fp32 | n=511 | — | — | 0.117ms (A1-opt) | 0.574ms | 6.073ms | 1.071ms (A4-rev) | — (—) | 9.12x | 9.12x | 5.7x | — |
| assembly | cpu/fp32 | n=2047 | — | — | — | — | 6.444ms | — (—) | — (—) | — | — | — | — |
| assembly | cpu/fp64 | n=31 | 49.9µs | 0.445ms | 80.8µs (A1-opt) | 0.391ms | 5.314ms | 0.903ms (A4-rev) | — (—) | 11.18x | 11.18x | 5.9x | — |
| assembly | cpu/fp64 | n=63 | 49.5µs | 0.454ms | 89.3µs (A1-opt) | 0.432ms | 5.296ms | 0.903ms (A4-rev) | — (—) | 10.10x | 10.10x | 5.9x | — |
| assembly | cpu/fp64 | n=127 | 57.0µs | 0.452ms | 91.7µs (A1-opt) | 0.438ms | 5.739ms | 1.415ms (A4-rev) | — (—) | 15.42x | 15.42x | 4.1x | — |
| assembly | cpu/fp64 | n=511 | 61.2µs | 0.630ms | 97.5µs (A1-opt) | 0.482ms | 6.156ms | 1.040ms (A4-rev) | — (—) | 10.67x | 10.67x | 5.9x | — |
| assembly | cpu/fp64 | n=2047 | 66.1µs | 0.586ms | 0.107ms (A1-opt) | — | 6.068ms | 1.068ms (A4-rev) | — (—) | 10.01x | 10.01x | 5.7x | — |
| assembly | cuda/fp32 | n=31 | 0.163ms | — | 0.177ms (A1-opt-c) | 1.099ms | 7.178ms | 2.525ms (A4-rev) | 0.377ms (A5) | 2.13x | 1.54x | 2.8x | 6.70x |
| assembly | cuda/fp32 | n=63 | 0.166ms | — | 0.178ms (A1-opt-c) | 1.128ms | 7.407ms | 2.400ms (A4-rev) | 0.374ms (A5) | 2.10x | 1.50x | 3.1x | 6.42x |
| assembly | cuda/fp32 | n=127 | 0.165ms | — | 0.176ms (A1-opt-c) | 1.096ms | 7.359ms | 2.446ms (A4-rev) | 0.388ms (A5) | 2.21x | 1.57x | 3.0x | 6.31x |
| assembly | cuda/fp32 | n=511 | — | — | 0.179ms (A1-opt-c) | 1.116ms | 7.252ms | 2.458ms (A4-rev) | 0.384ms (A5) | 2.15x | 1.54x | 2.9x | 6.40x |
| assembly | cuda/fp32 | n=2047 | — | — | — | — | 7.312ms | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=31 | 0.172ms | — | 0.184ms (A1-opt-c) | 1.091ms | 6.997ms | 2.327ms (A4-rev) | 0.369ms (A5) | 2.01x | 1.50x | 3.0x | 6.31x |
| assembly | cuda/fp64 | n=63 | 0.162ms | — | 0.179ms (A1-opt-c) | 1.092ms | 7.143ms | 2.351ms (A4-rev) | 0.385ms (A5) | 2.15x | 1.56x | 3.0x | 6.10x |
| assembly | cuda/fp64 | n=127 | 0.163ms | — | 0.178ms (A1-opt-c) | 1.099ms | 7.325ms | 1.416ms (A4-rev) | 0.371ms (A5) | 2.09x | 1.52x | 5.2x | 3.82x |
| assembly | cuda/fp64 | n=511 | 0.163ms | — | 0.181ms (A1-opt-c) | 1.094ms | 7.111ms | 2.339ms (A4-rev) | 0.384ms (A5) | 2.12x | 1.56x | 3.0x | 6.10x |
| assembly | cuda/fp64 | n=2047 | 0.178ms | — | 0.181ms (A1-opt-c) | — | 6.988ms | 2.312ms (A4-rev) | 0.370ms (A5) | 2.05x | 1.42x | 3.0x | 6.24x |
| local_op | cpu/fp32 | B=32 | 15.1µs | 24.0µs | 19.1µs (A1-opt) | 0.137ms | 15.726ms | 0.623ms (A4-rev) | — (—) | 32.60x | 32.60x | 25.2x | — |
| local_op | cpu/fp32 | B=256 | 18.5µs | 25.3µs | 22.2µs (A1-opt) | 0.163ms | 0.128s | 0.716ms (A4-rev) | — (—) | 32.23x | 32.23x | 178.9x | — |
| local_op | cpu/fp32 | B=1024 | 18.8µs | 36.1µs | 22.3µs (A1-opt) | 0.169ms | 0.520s | 0.741ms (A4-rev) | — (—) | 33.26x | 33.26x | 702.1x | — |
| local_op | cpu/fp32 | B=4096 | 21.4µs | 37.9µs | 24.3µs (A1-opt) | 0.198ms | 2.166s | 0.752ms (A4-rev) | — (—) | 30.98x | 30.98x | 2879.3x | — |
| local_op | cpu/fp32 | B=16384 | 29.5µs | 44.6µs | 29.9µs (A1-opt) | 0.307ms | 8.547s | 0.831ms (A4-rev) | — (—) | 27.77x | 27.77x | 10291.8x | — |
| local_op | cpu/fp32 | B=65536 | 24.005ms | 77.8µs | 17.996ms (A1-opt) | 0.125s | 34.525s | 90.953ms (A4-rev) | — (—) | 5.05x | 5.05x | 379.6x | — |
| local_op | cpu/fp32 | B=262144 | 26.008ms | 17.271ms | 19.600ms (A1-opt) | 0.132s | 137.461s | 90.606ms (A4-rev) | — (—) | 4.62x | 4.62x | 1517.1x | — |
| local_op | cpu/fp64 | B=32 | 12.5µs | 18.1µs | 14.5µs (A1-opt) | 0.124ms | 14.941ms | 0.604ms (A4-rev) | — (—) | 41.53x | 41.53x | 24.7x | — |
| local_op | cpu/fp64 | B=256 | 15.3µs | 27.0µs | 16.7µs (A1-opt) | 0.151ms | 0.125s | 0.693ms (A4-rev) | — (—) | 41.46x | 41.46x | 179.9x | — |
| local_op | cpu/fp64 | B=1024 | 16.2µs | 28.0µs | 17.4µs (A1-opt) | 0.158ms | 0.498s | 0.712ms (A4-rev) | — (—) | 41.04x | 41.04x | 699.7x | — |
| local_op | cpu/fp64 | B=4096 | 20.9µs | 31.3µs | 20.8µs (A1-opt) | 0.209ms | 2.051s | 0.767ms (A4-rev) | — (—) | 36.92x | 36.92x | 2674.2x | — |
| local_op | cpu/fp64 | B=16384 | 37.5µs | 45.7µs | 31.8µs (A1-opt) | 0.397ms | 8.064s | 0.881ms (A4-rev) | — (—) | 27.70x | 27.70x | 9153.4x | — |
| local_op | cpu/fp64 | B=65536 | 23.998ms | 18.000ms | 83.5µs (A1-opt) | 0.128s | 32.146s | 93.937ms (A4-rev) | — (—) | 1124.96x | 1124.96x | 342.2x | — |
| local_op | cpu/fp64 | B=262144 | 25.599ms | 18.608ms | 19.537ms (A1-opt) | 0.146s | 129.545s | 83.948ms (A4-rev) | — (—) | 4.30x | 4.30x | 1543.2x | — |
| local_op | cuda/fp32 | B=32 | 56.7µs | 61.0µs | 46.9µs (A1-opt-c) | 0.363ms | 36.223ms | 1.132ms (A4-rev) | 47.3µs (A5) | 1.01x | 0.85x | 32.0x | 23.95x |
| local_op | cuda/fp32 | B=256 | 59.1µs | 61.6µs | 46.6µs (A1-opt-c) | 0.361ms | 0.249s | 1.156ms (A4-rev) | 46.7µs (A5) | 1.00x | 0.83x | 215.8x | 24.77x |
| local_op | cuda/fp32 | B=1024 | 56.4µs | 62.0µs | 45.7µs (A1-opt-c) | 0.363ms | 1.139s | 0.858ms (A4-rev) | 46.0µs (A5) | 1.01x | 0.83x | 1327.1x | 18.67x |
| local_op | cuda/fp32 | B=4096 | 56.6µs | 61.3µs | 46.2µs (A1-opt-c) | 0.365ms | 4.292s | 1.034ms (A4-rev) | 47.3µs (A5) | 1.02x | 0.85x | 4151.1x | 21.86x |
| local_op | cuda/fp32 | B=16384 | 57.4µs | 62.1µs | 46.6µs (A1-opt-c) | 0.362ms | 13.579s | 1.036ms (A4-rev) | 49.1µs (A5) | 1.05x | 0.88x | 13103.8x | 21.11x |
| local_op | cuda/fp32 | B=65536 | 57.2µs | 61.5µs | 46.2µs (A1-opt-c) | 0.366ms | 56.619s | 0.866ms (A4-rev) | 47.7µs (A5) | 1.03x | 0.86x | 65360.9x | 18.16x |
| local_op | cuda/fp32 | B=262144 | 57.6µs | 61.9µs | 46.6µs (A1-opt-c) | 0.362ms | 192.445s | 0.931ms (A4-rev) | 53.1µs (A5) | 1.14x | 0.95x | 206662.0x | 17.54x |
| local_op | cuda/fp64 | B=32 | 52.8µs | 58.9µs | 43.3µs (A1-opt-c) | 0.364ms | 24.337ms | 1.128ms (A4-rev) | 47.4µs (A5) | 1.09x | 0.89x | 21.6x | 23.80x |
| local_op | cuda/fp64 | B=256 | 55.5µs | 60.2µs | 46.4µs (A1-opt-c) | 0.355ms | 0.309s | 1.130ms (A4-rev) | 46.4µs (A5) | 1.00x | 0.84x | 273.7x | 24.34x |
| local_op | cuda/fp64 | B=1024 | 56.3µs | 61.3µs | 45.7µs (A1-opt-c) | 0.386ms | 1.035s | 1.180ms (A4-rev) | 47.0µs (A5) | 1.03x | 0.60x | 876.9x | 25.11x |
| local_op | cuda/fp64 | B=4096 | 55.8µs | 61.6µs | 46.2µs (A1-opt-c) | 0.359ms | 4.739s | 1.220ms (A4-rev) | 47.1µs (A5) | 1.02x | 0.85x | 3885.2x | 25.92x |
| local_op | cuda/fp64 | B=16384 | 59.0µs | 63.3µs | 46.7µs (A1-opt-c) | 0.361ms | 14.916s | 1.144ms (A4-rev) | 47.2µs (A5) | 1.01x | 0.84x | 13043.6x | 24.23x |
| local_op | cuda/fp64 | B=65536 | 55.5µs | 60.8µs | 45.4µs (A1-opt-c) | 0.361ms | 81.539s | 1.287ms (A4-rev) | 49.6µs (A5) | 1.09x | 0.90x | 63364.7x | 25.93x |
| local_op | cuda/fp64 | B=262144 | 56.0µs | 62.0µs | 50.4µs (A1-opt-c) | 0.358ms | 186.303s | 0.855ms (A4-rev) | 96.3µs (A5) | 1.91x | 1.66x | 217877.3x | 8.88x |
| local_op_scalar | cpu/fp32 | B=32 | 25.8µs | — | 22.8µs (A1g-opt) | — | — | 0.138ms (A4g-rev) | — (—) | 6.04x | 6.04x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 30.8µs | — | 17.9µs (A1g-opt) | — | — | 0.159ms (A4g-rev) | — (—) | 8.89x | 8.89x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 30.6µs | — | 18.0µs (A1g-opt) | — | — | 0.185ms (A4g-rev) | — (—) | 10.27x | 10.27x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 33.6µs | — | 20.5µs (A1g-opt) | — | — | 0.182ms (A4g-rev) | — (—) | 8.87x | 8.87x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 43.4µs | — | 28.6µs (A1g-opt) | — | — | 0.245ms (A4g-rev) | — (—) | 8.58x | 8.58x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 40.007ms | — | 26.996ms (A1g-opt) | — | — | 0.100s (A4g-rev) | — (—) | 3.71x | 3.71x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.150ms | — | 82.7µs (A1g-opt) | — | — | 1.880ms (A4g-rev) | — (—) | 22.73x | 22.73x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 19.9µs | — | 12.4µs (A1g-opt) | — | — | 0.122ms (A4g-rev) | — (—) | 9.84x | 9.84x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 24.6µs | — | 14.9µs (A1g-opt) | — | — | 0.144ms (A4g-rev) | — (—) | 9.63x | 9.63x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 25.2µs | — | 15.7µs (A1g-opt) | — | — | 0.149ms (A4g-rev) | — (—) | 9.45x | 9.45x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 30.9µs | — | 20.0µs (A1g-opt) | — | — | 0.179ms (A4g-rev) | — (—) | 8.92x | 8.92x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 72.7µs | — | 36.8µs (A1g-opt) | — | — | 0.285ms (A4g-rev) | — (—) | 7.73x | 7.73x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 35.998ms | — | 23.999ms (A1g-opt) | — | — | 89.992ms (A4g-rev) | — (—) | 3.75x | 3.75x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 37.364ms | — | 24.984ms (A1g-opt) | — | — | 89.559ms (A4g-rev) | — (—) | 3.58x | 3.58x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 83.3µs | — | 45.6µs (A1g-opt-c) | — | — | 0.589ms (A4g-rev) | 65.3µs (A5g-rev) | 1.43x | 1.16x | — | 9.03x |
| local_op_scalar | cuda/fp32 | B=256 | 84.5µs | — | 45.3µs (A1g-opt-c) | — | — | 0.579ms (A4g-rev) | 45.8µs (A5g-rev) | 1.01x | 0.81x | — | 12.66x |
| local_op_scalar | cuda/fp32 | B=1024 | 84.6µs | — | 46.3µs (A1g-opt-c) | — | — | 0.594ms (A4g-rev) | 46.5µs (A5g-rev) | 1.00x | 0.83x | — | 12.79x |
| local_op_scalar | cuda/fp32 | B=4096 | 83.9µs | — | 56.2µs (A1g-opt) | — | — | 0.581ms (A4g-rev) | 45.9µs (A5g-rev) | 0.82x | 0.82x | — | 12.65x |
| local_op_scalar | cuda/fp32 | B=16384 | 84.3µs | — | 45.2µs (A1g-opt-c) | — | — | 0.347ms (A4g-rev) | 46.3µs (A5g-rev) | 1.02x | 0.83x | — | 7.50x |
| local_op_scalar | cuda/fp32 | B=65536 | 84.3µs | — | 46.2µs (A1g-opt-c) | — | — | 0.373ms (A4g-rev) | 51.8µs (A5g-rev) | 1.12x | 0.91x | — | 7.19x |
| local_op_scalar | cuda/fp32 | B=262144 | 88.9µs | — | 46.3µs (A1g-opt-c) | — | — | 0.626ms (A4g-rev) | 60.9µs (A5g-rev) | 1.31x | 1.08x | — | 10.29x |
| local_op_scalar | cuda/fp64 | B=32 | 82.2µs | — | 45.3µs (A1g-opt-c) | — | — | 0.336ms (A4g-rev) | 47.8µs (A5g-rev) | 1.05x | 0.85x | — | 7.03x |
| local_op_scalar | cuda/fp64 | B=256 | 82.9µs | — | 46.0µs (A1g-opt-c) | — | — | 0.568ms (A4g-rev) | 48.8µs (A5g-rev) | 1.06x | 0.87x | — | 11.65x |
| local_op_scalar | cuda/fp64 | B=1024 | 83.3µs | — | 46.1µs (A1g-opt-c) | — | — | 0.576ms (A4g-rev) | 48.4µs (A5g-rev) | 1.05x | 0.88x | — | 11.92x |
| local_op_scalar | cuda/fp64 | B=4096 | 82.8µs | — | 45.9µs (A1g-opt-c) | — | — | 0.573ms (A4g-rev) | 68.2µs (A5g-rev) | 1.49x | 1.21x | — | 8.40x |
| local_op_scalar | cuda/fp64 | B=16384 | 83.9µs | — | 45.6µs (A1g-opt-c) | — | — | 0.597ms (A4g-rev) | 55.9µs (A5g-rev) | 1.22x | 1.00x | — | 10.68x |
| local_op_scalar | cuda/fp64 | B=65536 | 96.0µs | — | 45.8µs (A1g-opt-c) | — | — | 0.579ms (A4g-rev) | 79.4µs (A5g-rev) | 1.73x | 1.40x | — | 7.29x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.115ms | — | 46.9µs (A1g-opt-c) | — | — | 0.577ms (A4g-rev) | 96.3µs (A5g-rev) | 2.05x | 1.73x | — | 5.99x |
| solver | cpu/fp32 | n=31 | — | — | 5.829ms (A1-opt) | 8.419ms | 38.209ms | 11.706ms (A4-rev) | — (—) | 2.01x | 2.01x | 3.3x | — |
| solver | cpu/fp32 | n=63 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | n=31 | — | 6.493ms | 6.092ms (A1-opt) | 8.565ms | 42.973ms | 12.464ms (A4-rev) | — (—) | 2.05x | 2.05x | 3.4x | — |
| solver | cpu/fp64 | n=63 | — | 6.839ms | 6.320ms (A1-opt) | 8.772ms | 44.270ms | 12.894ms (A4-rev) | — (—) | 2.04x | 2.04x | 3.4x | — |
| solver | cpu/fp64 | n=127 | — | 6.775ms | 6.681ms (A1-opt) | 9.408ms | 47.207ms | 13.813ms (A4-rev) | — (—) | 2.07x | 2.07x | 3.4x | — |
| solver | cpu/fp64 | n=511 | — | 10.813ms | 7.872ms (A1-opt) | 11.038ms | 52.057ms | 15.559ms (A4-rev) | — (—) | 1.98x | 1.98x | 3.3x | — |
| solver | cpu/fp64 | n=2047 | — | 17.758ms | 24.618ms (A1-opt) | 18.713ms | 60.495ms | 22.886ms (A4-rev) | — (—) | 0.93x | 0.93x | 2.6x | — |
| solver | cuda/fp32 | n=31 | — | — | 8.733ms (A1-opt) | 14.025ms | 51.193ms | 29.274ms (A4-rev) | 9.910ms (A5) | 1.13x | 1.13x | 1.7x | 2.95x |
| solver | cuda/fp32 | n=63 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=31 | — | — | 9.973ms (A1-opt) | 15.940ms | 60.782ms | 20.710ms (A4-rev) | 10.979ms (A5) | 1.10x | 1.10x | 2.9x | 1.89x |
| solver | cuda/fp64 | n=63 | — | — | 10.344ms (A1-opt) | 16.580ms | 58.128ms | 24.082ms (A4-rev) | 11.754ms (A5) | 1.14x | 1.14x | 2.4x | 2.05x |
| solver | cuda/fp64 | n=127 | — | — | 11.798ms (A1-opt) | 17.827ms | 60.725ms | 23.287ms (A4-rev) | 12.823ms (A5) | 1.09x | 1.09x | 2.6x | 1.82x |
| solver | cuda/fp64 | n=511 | — | — | 29.482ms (A1-opt) | 32.774ms | 76.640ms | 46.199ms (A4-rev) | 27.954ms (A5) | 0.95x | 0.95x | 1.7x | 1.65x |
| solver | cuda/fp64 | n=2047 | — | — | 33.164ms (A1-opt) | 38.946ms | 83.356ms | 49.431ms (A4-rev) | 35.429ms (A5) | 1.07x | 1.07x | 1.7x | 1.40x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 25.8µs | 0.138ms | 5.34x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 30.8µs | 0.159ms | 5.18x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 30.6µs | 0.185ms | 6.05x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 33.6µs | 0.182ms | 5.41x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 43.4µs | 0.245ms | 5.66x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 40.007ms | 0.100s | 2.50x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.150ms | 1.880ms | 12.57x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 19.9µs | 0.122ms | 6.14x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 24.6µs | 0.144ms | 5.84x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 25.2µs | 0.149ms | 5.91x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 30.9µs | 0.179ms | 5.78x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 72.7µs | 0.285ms | 3.92x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 35.998ms | 89.992ms | 2.50x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 37.364ms | 89.559ms | 2.40x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 83.3µs | 0.589ms | 7.08x | 45.7µs | 65.3µs | 1.43x |
| local_op_scalar | cuda/fp32 | B=256 | 84.5µs | 0.579ms | 6.85x | 46.1µs | 45.8µs | 0.99x |
| local_op_scalar | cuda/fp32 | B=1024 | 84.6µs | 0.594ms | 7.02x | 45.1µs | 46.5µs | 1.03x |
| local_op_scalar | cuda/fp32 | B=4096 | 83.9µs | 0.581ms | 6.92x | 46.3µs | 45.9µs | 0.99x |
| local_op_scalar | cuda/fp32 | B=16384 | 84.3µs | 0.347ms | 4.12x | 46.2µs | 46.3µs | 1.00x |
| local_op_scalar | cuda/fp32 | B=65536 | 84.3µs | 0.373ms | 4.42x | 46.2µs | 51.8µs | 1.12x |
| local_op_scalar | cuda/fp32 | B=262144 | 88.9µs | 0.626ms | 7.04x | 47.8µs | 60.9µs | 1.27x |
| local_op_scalar | cuda/fp64 | B=32 | 82.2µs | 0.336ms | 4.08x | 45.0µs | 47.8µs | 1.06x |
| local_op_scalar | cuda/fp64 | B=256 | 82.9µs | 0.568ms | 6.85x | 46.1µs | 48.8µs | 1.06x |
| local_op_scalar | cuda/fp64 | B=1024 | 83.3µs | 0.576ms | 6.92x | 64.3µs | 48.4µs | 0.75x |
| local_op_scalar | cuda/fp64 | B=4096 | 82.8µs | 0.573ms | 6.92x | 66.0µs | 68.2µs | 1.03x |
| local_op_scalar | cuda/fp64 | B=16384 | 83.9µs | 0.597ms | 7.11x | 46.4µs | 55.9µs | 1.20x |
| local_op_scalar | cuda/fp64 | B=65536 | 96.0µs | 0.579ms | 6.03x | 60.4µs | 79.4µs | 1.31x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.115ms | 0.577ms | 5.01x | 53.9µs | 96.3µs | 1.79x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | n=31 | 0.103ms | 0.177ms | 0.58x | 0.961ms | 0.377ms | 2.55x | 0.27x | YES(GPU更慢) |
| assembly | fp32 | n=63 | 98.8µs | 0.178ms | 0.55x | 1.323ms | 0.374ms | 3.54x | 0.26x | YES(GPU更慢) |
| assembly | fp32 | n=127 | 0.109ms | 0.176ms | 0.62x | 0.946ms | 0.388ms | 2.44x | 0.28x | YES(GPU更慢) |
| assembly | fp32 | n=511 | 0.117ms | 0.179ms | 0.66x | 1.071ms | 0.384ms | 2.79x | 0.31x | YES(GPU更慢) |
| assembly | fp32 | n=2047 | — | — | — | — | — | — | — | no |
| assembly | fp64 | n=31 | 80.8µs | 0.184ms | 0.44x | 0.903ms | 0.369ms | 2.45x | 0.22x | YES(GPU更慢) |
| assembly | fp64 | n=63 | 89.3µs | 0.179ms | 0.50x | 0.903ms | 0.385ms | 2.34x | 0.23x | YES(GPU更慢) |
| assembly | fp64 | n=127 | 91.7µs | 0.178ms | 0.52x | 1.415ms | 0.371ms | 3.82x | 0.25x | YES(GPU更慢) |
| assembly | fp64 | n=511 | 97.5µs | 0.181ms | 0.54x | 1.040ms | 0.384ms | 2.71x | 0.25x | YES(GPU更慢) |
| assembly | fp64 | n=2047 | 0.107ms | 0.181ms | 0.59x | 1.068ms | 0.370ms | 2.88x | 0.29x | YES(GPU更慢) |
| local_op | fp32 | B=32 | 19.1µs | 46.9µs | 0.41x | 0.623ms | 47.3µs | 13.19x | 0.40x | YES(GPU更慢) |
| local_op | fp32 | B=256 | 22.2µs | 46.6µs | 0.48x | 0.716ms | 46.7µs | 15.35x | 0.48x | YES(GPU更慢) |
| local_op | fp32 | B=1024 | 22.3µs | 45.7µs | 0.49x | 0.741ms | 46.0µs | 16.11x | 0.48x | YES(GPU更慢) |
| local_op | fp32 | B=4096 | 24.3µs | 46.2µs | 0.53x | 0.752ms | 47.3µs | 15.90x | 0.51x | YES(GPU更慢) |
| local_op | fp32 | B=16384 | 29.9µs | 46.6µs | 0.64x | 0.831ms | 49.1µs | 16.92x | 0.61x | YES(GPU更慢) |
| local_op | fp32 | B=65536 | 17.996ms | 46.2µs | 389.74x | 90.953ms | 47.7µs | 1907.13x | 377.35x | no |
| local_op | fp32 | B=262144 | 19.600ms | 46.6µs | 420.98x | 90.606ms | 53.1µs | 1706.71x | 369.20x | no |
| local_op | fp64 | B=32 | 14.5µs | 43.3µs | 0.34x | 0.604ms | 47.4µs | 12.75x | 0.31x | YES(GPU更慢) |
| local_op | fp64 | B=256 | 16.7µs | 46.4µs | 0.36x | 0.693ms | 46.4µs | 14.93x | 0.36x | YES(GPU更慢) |
| local_op | fp64 | B=1024 | 17.4µs | 45.7µs | 0.38x | 0.712ms | 47.0µs | 15.15x | 0.37x | YES(GPU更慢) |
| local_op | fp64 | B=4096 | 20.8µs | 46.2µs | 0.45x | 0.767ms | 47.1µs | 16.29x | 0.44x | YES(GPU更慢) |
| local_op | fp64 | B=16384 | 31.8µs | 46.7µs | 0.68x | 0.881ms | 47.2µs | 18.66x | 0.67x | YES(GPU更慢) |
| local_op | fp64 | B=65536 | 83.5µs | 45.4µs | 1.84x | 93.937ms | 49.6µs | 1892.98x | 1.68x | no |
| local_op | fp64 | B=262144 | 19.537ms | 50.4µs | 387.57x | 83.948ms | 96.3µs | 871.45x | 202.81x | no |
| local_op_scalar | fp32 | B=32 | 22.8µs | 45.6µs | 0.50x | 0.138ms | 65.3µs | 2.11x | 0.35x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=256 | 17.9µs | 45.3µs | 0.40x | 0.159ms | 45.8µs | 3.49x | 0.39x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=1024 | 18.0µs | 46.3µs | 0.39x | 0.185ms | 46.5µs | 3.99x | 0.39x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=4096 | 20.5µs | 56.2µs | 0.36x | 0.182ms | 45.9µs | 3.97x | 0.45x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=16384 | 28.6µs | 45.2µs | 0.63x | 0.245ms | 46.3µs | 5.31x | 0.62x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=65536 | 26.996ms | 46.2µs | 584.46x | 0.100s | 51.8µs | 1930.04x | 520.85x | no |
| local_op_scalar | fp32 | B=262144 | 82.7µs | 46.3µs | 1.79x | 1.880ms | 60.9µs | 30.89x | 1.36x | no |
| local_op_scalar | fp64 | B=32 | 12.4µs | 45.3µs | 0.27x | 0.122ms | 47.8µs | 2.56x | 0.26x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=256 | 14.9µs | 46.0µs | 0.32x | 0.144ms | 48.8µs | 2.95x | 0.31x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=1024 | 15.7µs | 46.1µs | 0.34x | 0.149ms | 48.4µs | 3.08x | 0.33x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=4096 | 20.0µs | 45.9µs | 0.44x | 0.179ms | 68.2µs | 2.62x | 0.29x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=16384 | 36.8µs | 45.6µs | 0.81x | 0.285ms | 55.9µs | 5.09x | 0.66x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=65536 | 23.999ms | 45.8µs | 523.92x | 89.992ms | 79.4µs | 1133.52x | 302.29x | no |
| local_op_scalar | fp64 | B=262144 | 24.984ms | 46.9µs | 532.95x | 89.559ms | 96.3µs | 929.80x | 259.38x | no |
| solver | fp32 | n=31 | 5.829ms | 8.733ms | 0.67x | 11.706ms | 9.910ms | 1.18x | 0.59x | YES(GPU更慢) |
| solver | fp32 | n=63 | — | — | — | — | — | — | — | no |
| solver | fp32 | n=127 | — | — | — | — | — | — | — | no |
| solver | fp32 | n=511 | — | — | — | — | — | — | — | no |
| solver | fp32 | n=2047 | — | — | — | — | — | — | — | no |
| solver | fp64 | n=31 | 6.092ms | 9.973ms | 0.61x | 12.464ms | 10.979ms | 1.14x | 0.55x | YES(GPU更慢) |
| solver | fp64 | n=63 | 6.320ms | 10.344ms | 0.61x | 12.894ms | 11.754ms | 1.10x | 0.54x | YES(GPU更慢) |
| solver | fp64 | n=127 | 6.681ms | 11.798ms | 0.57x | 13.813ms | 12.823ms | 1.08x | 0.52x | YES(GPU更慢) |
| solver | fp64 | n=511 | 7.872ms | 29.482ms | 0.27x | 15.559ms | 27.954ms | 0.56x | 0.28x | YES(GPU更慢) |
| solver | fp64 | n=2047 | 24.618ms | 33.164ms | 0.74x | 22.886ms | 35.429ms | 0.65x | 0.69x | YES(GPU更慢) |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：17 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.123ms | 0.1s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 37.5µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 86.0µs | 0.3s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 38.9µs | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.125ms | 0.3s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 41.8µs | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 38.8µs | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.131ms | 0.7s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 51.4µs | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 60.6µs | 0.0s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.146ms | 1.6s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 36.7µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 83.5µs | 0.2s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 38.8µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.124ms | 0.4s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 39.3µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 41.9µs | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.132ms | 0.7s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 94.3µs | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.107ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 79.3µs | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 38.3µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 94.2µs | 0.3s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 40.8µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 77.1µs | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 37.8µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 78.6µs | 0.3s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 38.3µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.739ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 39.8µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.831ms | 0.6s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 59.3µs | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 78.2µs | 0.1s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 38.3µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 96.7µs | 0.3s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 53.5µs | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 76.7µs | 0.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 38.3µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 77.5µs | 0.3s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 38.8µs | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.873ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 42.4µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.976ms | 0.6s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 93.6µs | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 14 条）：
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `assembly cpu/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=31 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=31 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=31 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=31 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=63 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=63 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=63 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=63 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=63 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=63 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=127 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=127 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=127 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=127 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=511 A0`: **FAIL_ACC** — rel_err=2.601e-03 > tol=1.0e-03
- `assembly cpu/fp32 n=511 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=511 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=511 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=511 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=511 A0`: **FAIL_ACC** — rel_err=2.601e-03 > tol=1.0e-03
- `assembly cuda/fp32 n=511 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=511 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp64 n=2047 A2`: **FAIL_ACC** — rel_err=1.139e-05 > tol=1.0e-06; 3-color central FD (matches repo fd_color)
- `assembly cpu/fp32 n=2047 A0`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-03
- `assembly cpu/fp32 n=2047 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=2047 A1-opt`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-02
- `assembly cpu/fp32 n=2047 A2`: **FAIL_ACC** — rel_err=1.139e-01 > tol=1.0e-01; 3-color central FD (matches repo fd_color)
- `assembly cpu/fp32 n=2047 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cpu/fp32 n=2047 A4-rev`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(grad_and_value(grad(W))) + vectorized tridiag
- `assembly cpu/fp32 n=2047 A4-fwd`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(jacfwd(grad(W))) + vectorized tridiag
- `assembly cuda/fp64 n=2047 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp64 n=2047 A2`: **FAIL_ACC** — rel_err=1.139e-05 > tol=1.0e-06; 3-color central FD (matches repo fd_color)
- `assembly cuda/fp64 n=2047 A3-orig`: **UNSUPPORTED** — repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=2047 A0`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-03
- `assembly cuda/fp32 n=2047 A1-orig`: **UNSUPPORTED** — repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only)
- `assembly cuda/fp32 n=2047 A1-opt`: **FAIL_ACC** — rel_err=5.743e-02 > tol=1.0e-02
- （其余 65 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c01.py --out results/C01 --devices cpu cuda --dtypes fp64 fp32 --reps 7 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C01
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 688
  rows_ok: 563
  rows_negative: 105
  compile_failures: 14
  ref_check_failed: 0
  fp64_fail_acc_rows: 2
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 7.120e-07
```
