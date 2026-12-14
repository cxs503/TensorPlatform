# C05 — 浅壳后屈曲能量二阶 AD 与平衡路径追踪（TensorFEM） (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `6af55760b531`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：754（OK=572, 异常/负面=162）
- FP64 全方法相对解析参考最大误差：`8.442e-08`

## 摘要 / Abstract
本目录记录 `C05` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C05` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c05.py`：浅壳条带 `L=1, A=100, D=1/1200, curvature=0.1`，8 步压缩后屈曲路径 `factor ∈ {0, 0.5, 0.9, 1.2, 1.4, 1.6, 1.8, 2.0}`（`factor=1.2` 施加 1.25 倍模态分支扰动），并记录与解析模态振幅/支反力的误差自检。
- `local_op`：固定 `ne=8 (nf=16)` 条带的批量状态刚度 `K(q) (B,16,16)`（`shortening=1.5*N_crit*L/A, seed=42`）。`A0` 为内力，`A1-orig`/`A3-orig` 逐样本调用原仓 `model.response(..., backend='analytic'|'ad')`（原仓 `_check` 强校验 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为无循环批量外积解析基线，`A4-rev`/`A4-fwd` 为对内力的一阶 `vmap(jac)`，`A4-hess-rev`/`A4-hess-fwd` 为对能量的二阶 `vmap(jac(grad))`；超宿主机内存保护阈值（`B*nf²*8 > 1.5GB`）的批量显式记 `OOM`。
- `local_op_scalar`：浅壳总势能 `E(q)` 一阶正反向（解析梯度即为 `force(q)`）。
- `assembly` 与 `solver`：`size` 为自由度 `nf=2*ne`，默认 5 档 `ne ∈ {8, 16, 32, 64, 128}`（前 3 档与示例一致）。设备端求解器复现原仓判据（`‖f‖₂ ≤ tol`、`max_iterations=30`、16 步减半线搜索、`eigvalsh((K+K^T)/2)[0] > 0` 稳定性校验），参考解取原仓 `analytic` 后端 CPU FP64 终态。
- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | ne=8(nf=16) | 45.7µs | — | 57.8µs (A1-opt) | 0.266ms | — | 1.011ms (A4-rev) | — (—) | 17.50x | 17.50x | — | — |
| assembly | cpu/fp32 | ne=16(nf=32) | 45.7µs | — | 61.6µs (A1-opt) | 0.271ms | — | 1.045ms (A4-rev) | — (—) | 16.97x | 16.97x | — | — |
| assembly | cpu/fp32 | ne=32(nf=64) | 64.8µs | — | 0.133ms (A1-opt) | 24.019ms | — | 12.035ms (A4-fwd) | — (—) | 90.30x | 90.30x | — | — |
| assembly | cpu/fp32 | ne=64(nf=128) | 68.6µs | — | 0.109ms (A1-opt) | 24.010ms | — | 12.047ms (A4-fwd) | — (—) | 110.62x | 110.62x | — | — |
| assembly | cpu/fp32 | ne=128(nf=256) | 0.108ms | — | 31.981ms (A1-opt) | 1.105ms | — | 2.048ms (A4-rev) | — (—) | 0.06x | 0.06x | — | — |
| assembly | cpu/fp64 | ne=8(nf=16) | 53.5µs | 0.244ms | 68.5µs (A1-opt) | 0.221ms | 2.092ms | 0.992ms (A4-rev) | — (—) | 14.48x | 14.48x | 2.1x | — |
| assembly | cpu/fp64 | ne=16(nf=32) | 51.9µs | 0.240ms | 68.9µs (A1-opt) | 0.233ms | 2.373ms | 1.120ms (A4-rev) | — (—) | 16.24x | 16.24x | 2.1x | — |
| assembly | cpu/fp64 | ne=32(nf=64) | 53.0µs | 0.273ms | 76.4µs (A1-opt) | 0.357ms | 2.665ms | 1.283ms (A4-rev) | — (—) | 16.78x | 16.78x | 2.1x | — |
| assembly | cpu/fp64 | ne=64(nf=128) | 59.0µs | 0.339ms | 0.162ms (A1-opt) | 0.598ms | 3.125ms | 1.536ms (A4-rev) | — (—) | 9.48x | 9.48x | 2.0x | — |
| assembly | cpu/fp64 | ne=128(nf=256) | 98.0µs | 0.585ms | 0.248ms (A1-opt) | 1.712ms | 4.476ms | 2.186ms (A4-rev) | — (—) | 8.80x | 8.80x | 2.0x | — |
| assembly | cuda/fp32 | ne=8(nf=16) | 0.144ms | — | 0.166ms (A1-opt) | 0.475ms | — | 1.748ms (A4-rev) | 0.373ms (A5) | 2.25x | 2.25x | — | 4.69x |
| assembly | cuda/fp32 | ne=16(nf=32) | 0.147ms | — | 0.168ms (A1-opt) | 0.473ms | — | 1.880ms (A4-rev) | 0.354ms (A5) | 2.10x | 2.10x | — | 5.31x |
| assembly | cuda/fp32 | ne=32(nf=64) | 0.143ms | — | 0.165ms (A1-opt) | 0.447ms | — | 1.675ms (A4-rev) | 0.356ms (A5) | 2.16x | 2.16x | — | 4.71x |
| assembly | cuda/fp32 | ne=64(nf=128) | 0.146ms | — | 0.165ms (A1-opt) | 0.452ms | — | 1.321ms (A4-rev) | 0.358ms (A5) | 2.16x | 2.16x | — | 3.69x |
| assembly | cuda/fp32 | ne=128(nf=256) | 0.157ms | — | 0.168ms (A1-opt) | 0.448ms | — | 1.079ms (A4-rev) | 0.347ms (A5) | 2.06x | 2.06x | — | 3.11x |
| assembly | cuda/fp64 | ne=8(nf=16) | 0.152ms | — | 0.170ms (A1-opt) | 0.462ms | — | 1.714ms (A4-rev) | 0.361ms (A5) | 2.12x | 2.12x | — | 4.75x |
| assembly | cuda/fp64 | ne=16(nf=32) | 0.152ms | — | 0.175ms (A1-opt) | 0.465ms | — | 1.552ms (A4-rev) | 0.358ms (A5) | 2.04x | 2.04x | — | 4.34x |
| assembly | cuda/fp64 | ne=32(nf=64) | 0.152ms | — | 0.169ms (A1-opt) | 0.458ms | — | 1.671ms (A4-rev) | 0.356ms (A5) | 2.11x | 2.11x | — | 4.69x |
| assembly | cuda/fp64 | ne=64(nf=128) | 0.163ms | — | 0.166ms (A1-opt) | 0.457ms | — | 1.733ms (A4-rev) | 0.364ms (A5) | 2.20x | 2.20x | — | 4.76x |
| assembly | cuda/fp64 | ne=128(nf=256) | 0.150ms | — | 0.168ms (A1-opt) | 0.557ms | — | 1.623ms (A4-rev) | 0.415ms (A5) | 2.46x | 2.46x | — | 3.92x |
| local_op | cpu/fp32 | B=32 | 80.3µs | — | 0.128ms (A1-opt) | — | 31.432ms | 11.979ms (A4-fwd) | — (—) | 93.52x | 93.52x | 2.6x | — |
| local_op | cpu/fp32 | B=256 | 0.171ms | — | 0.236ms (A1-opt) | — | 0.258s | 63.735ms (A4-fwd) | — (—) | 270.57x | 270.57x | 4.0x | — |
| local_op | cpu/fp32 | B=1024 | 11.995ms | — | 34.993ms (A1-opt) | — | 1.041s | 6.239ms (A4-hess-rev) | — (—) | 0.18x | 0.18x | 166.9x | — |
| local_op | cpu/fp32 | B=4096 | 15.232ms | — | 48.928ms (A1-opt) | — | 4.147s | 0.136s (A4-rev) | — (—) | 2.78x | 2.78x | 30.4x | — |
| local_op | cpu/fp32 | B=16384 | 35.994ms | — | 49.204ms (A1-opt) | — | 16.469s | 0.131s (A4-rev) | — (—) | 2.66x | 2.66x | 125.9x | — |
| local_op | cpu/fp32 | B=65536 | 0.831ms | — | 0.126s (A1-opt) | — | 66.101s | 0.276s (A4-rev) | — (—) | 2.18x | 2.18x | 239.6x | — |
| local_op | cpu/fp32 | B=262144 | 67.922ms | — | 0.245s (A1-opt) | — | 263.952s | 0.604s (A4-rev) | — (—) | 2.47x | 2.47x | 437.2x | — |
| local_op | cpu/fp64 | B=32 | 65.6µs | 6.506ms | 0.117ms (A1-opt) | 4.335ms | 31.393ms | 12.001ms (A4-fwd) | — (—) | 102.76x | 102.76x | 2.6x | — |
| local_op | cpu/fp64 | B=256 | 82.4µs | 52.729ms | 29.998ms (A1-opt) | 5.390ms | 0.259s | 4.801ms (A4-hess-rev) | — (—) | 0.16x | 0.16x | 54.0x | — |
| local_op | cpu/fp64 | B=1024 | 0.198ms | 0.210s | 36.694ms (A1-opt) | 0.403s | 1.020s | 11.248ms (A4-fwd) | — (—) | 0.31x | 0.31x | 90.7x | — |
| local_op | cpu/fp64 | B=4096 | 36.000ms | 0.847s | 47.281ms (A1-opt) | 23.738ms | 4.211s | 0.120s (A4-hess-fwd) | — (—) | 2.53x | 2.53x | 35.2x | — |
| local_op | cpu/fp64 | B=16384 | 39.288ms | 3.399s | 70.794ms (A1-opt) | 0.662s | 16.836s | 0.170s (A4-rev) | — (—) | 2.40x | 2.40x | 98.9x | — |
| local_op | cpu/fp64 | B=65536 | 63.000ms | 13.764s | 0.176s (A1-opt) | 3.389s | 66.547s | 0.396s (A4-rev) | — (—) | 2.25x | 2.25x | 168.1x | — |
| local_op | cpu/fp64 | B=262144 | 28.931ms | — | 0.449s (A1-opt) | 4.442s | 267.032s | 1.013s (A4-rev) | — (—) | 2.25x | 2.25x | 263.6x | — |
| local_op | cuda/fp32 | B=32 | 0.179ms | — | 47.8µs (A1-opt-c) | — | 59.449ms | 1.815ms (A4-rev) | 67.2µs (A5) | 1.41x | 0.35x | 32.8x | 27.01x |
| local_op | cuda/fp32 | B=256 | 0.160ms | — | 46.2µs (A1-opt-c) | — | 0.582s | 1.920ms (A4-rev) | 93.5µs (A5) | 2.02x | 0.48x | 303.3x | 20.53x |
| local_op | cuda/fp32 | B=1024 | 0.158ms | — | 46.9µs (A1-opt-c) | — | 2.309s | 2.265ms (A4-rev) | 0.177ms (A5) | 3.77x | 0.90x | 1019.8x | 12.80x |
| local_op | cuda/fp32 | B=4096 | 0.177ms | — | 78.5µs (A1-opt-c) | — | 7.142s | 2.210ms (A4-rev) | 0.474ms (A5) | 6.04x | 2.34x | 3232.1x | 4.66x |
| local_op | cuda/fp32 | B=16384 | 0.165ms | — | 0.162ms (A1-opt-c) | — | 35.503s | 3.114ms (A4-rev) | 1.885ms (A5) | 11.62x | 5.94x | 11400.8x | 1.65x |
| local_op | cuda/fp32 | B=65536 | 0.163ms | — | 0.220ms (A1-opt-c) | — | 83.970s | 9.098ms (A4-rev) | 6.519ms (A5) | 29.65x | 7.51x | 9229.4x | 1.40x |
| local_op | cuda/fp32 | B=262144 | 0.352ms | — | 0.537ms (A1-opt-c) | — | 376.427s | 32.886ms (A4-rev) | 26.309ms (A5) | 49.03x | 8.43x | 11446.4x | 1.25x |
| local_op | cuda/fp64 | B=32 | 0.202ms | — | 48.1µs (A1-opt-c) | 7.676ms | 49.399ms | 2.069ms (A4-rev) | 89.5µs (A5) | 1.86x | 0.47x | 23.9x | 23.12x |
| local_op | cuda/fp64 | B=256 | 0.165ms | — | 51.5µs (A1-opt-c) | 7.671ms | 0.576s | 2.176ms (A4-rev) | 0.134ms (A5) | 2.61x | 0.68x | 264.7x | 16.22x |
| local_op | cuda/fp64 | B=1024 | 0.161ms | — | 59.5µs (A1-opt-c) | 7.666ms | 2.431s | 2.335ms (A4-rev) | 0.297ms (A5) | 4.99x | 1.47x | 1041.1x | 7.87x |
| local_op | cuda/fp64 | B=4096 | 0.166ms | — | 0.166ms (A1-opt-c) | 7.803ms | 11.566s | 2.484ms (A4-rev) | 0.933ms (A5) | 5.61x | 4.11x | 4657.1x | 2.66x |
| local_op | cuda/fp64 | B=16384 | 0.177ms | — | 0.229ms (A1-opt-c) | 8.142ms | 24.386s | 4.317ms (A4-rev) | 3.137ms (A5) | 13.70x | 6.25x | 5649.2x | 1.38x |
| local_op | cuda/fp64 | B=65536 | 0.530ms | — | 0.531ms (A1-opt-c) | 20.590ms | 169.511s | 14.920ms (A4-rev) | 10.706ms (A5) | 20.16x | 6.08x | 11361.6x | 1.39x |
| local_op | cuda/fp64 | B=262144 | 1.804ms | — | 1.722ms (A1-opt-c) | 68.056ms | 691.029s | 51.224ms (A4-rev) | 41.938ms (A5) | 24.35x | 6.21x | 13490.3x | 1.22x |
| local_op_scalar | cpu/fp32 | B=32 | 0.105ms | — | 80.0µs (A1g-opt) | — | — | 0.458ms (A4g-rev) | — (—) | 5.72x | 5.72x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 0.120ms | — | 91.9µs (A1g-opt) | — | — | 0.497ms (A4g-rev) | — (—) | 5.40x | 5.40x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 0.215ms | — | 0.165ms (A1g-opt) | — | — | 0.739ms (A4g-rev) | — (—) | 4.47x | 4.47x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 39.946ms | — | 37.967ms (A1g-opt) | — | — | 98.985ms (A4g-rev) | — (—) | 2.61x | 2.61x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 36.983ms | — | 37.004ms (A1g-opt) | — | — | 99.621ms (A4g-rev) | — (—) | 2.69x | 2.69x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 87.999ms | — | 60.994ms (A1g-opt) | — | — | 0.201s (A4g-rev) | — (—) | 3.29x | 3.29x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 98.996ms | — | 23.876ms (A1g-opt) | — | — | 27.541ms (A4g-rev) | — (—) | 1.15x | 1.15x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 82.1µs | — | 64.5µs (A1g-opt) | — | — | 0.412ms (A4g-rev) | — (—) | 6.39x | 6.39x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.104ms | — | 81.9µs (A1g-opt) | — | — | 0.489ms (A4g-rev) | — (—) | 5.98x | 5.98x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 11.997ms | — | 11.988ms (A1g-opt) | — | — | 24.000ms (A4g-rev) | — (—) | 2.00x | 2.00x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 0.321ms | — | 0.287ms (A1g-opt) | — | — | 1.095ms (A4g-rev) | — (—) | 3.81x | 3.81x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.527ms | — | 33.001ms (A1g-opt) | — | — | 92.039ms (A4g-rev) | — (—) | 2.79x | 2.79x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 88.999ms | — | 59.320ms (A1g-opt) | — | — | 0.185s (A4g-rev) | — (—) | 3.12x | 3.12x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.110s | — | 86.100ms (A1g-opt) | — | — | 0.208s (A4g-rev) | — (—) | 2.42x | 2.42x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.206ms | — | 47.4µs (A1g-opt-c) | — | — | 1.197ms (A4g-rev) | 68.6µs (A5g-rev) | 1.45x | 0.43x | — | 17.45x |
| local_op_scalar | cuda/fp32 | B=256 | 0.209ms | — | 47.8µs (A1g-opt-c) | — | — | 1.222ms (A4g-rev) | 69.7µs (A5g-rev) | 1.46x | 0.43x | — | 17.53x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.206ms | — | 47.1µs (A1g-opt-c) | — | — | 1.235ms (A4g-rev) | 71.4µs (A5g-rev) | 1.52x | 0.45x | — | 17.30x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.210ms | — | 46.4µs (A1g-opt-c) | — | — | 1.010ms (A4g-rev) | 73.4µs (A5g-rev) | 1.58x | 0.46x | — | 13.76x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.210ms | — | 50.9µs (A1g-opt-c) | — | — | 1.255ms (A4g-rev) | 95.1µs (A5g-rev) | 1.87x | 0.58x | — | 13.20x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.209ms | — | 0.116ms (A1g-opt-c) | — | — | 0.859ms (A4g-rev) | 0.250ms (A5g-rev) | 2.16x | 1.56x | — | 3.43x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.363ms | — | 0.302ms (A1g-opt-c) | — | — | 1.298ms (A4g-rev) | 1.153ms (A5g-rev) | 3.81x | 3.27x | — | 1.13x |
| local_op_scalar | cuda/fp64 | B=32 | 0.213ms | — | 52.0µs (A1g-opt-c) | — | — | 0.884ms (A4g-rev) | 94.5µs (A5g-rev) | 1.82x | 0.58x | — | 9.35x |
| local_op_scalar | cuda/fp64 | B=256 | 0.209ms | — | 51.9µs (A1g-opt-c) | — | — | 1.219ms (A4g-rev) | 0.103ms (A5g-rev) | 1.99x | 0.63x | — | 11.78x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.280ms | — | 53.1µs (A1g-opt-c) | — | — | 0.908ms (A4g-rev) | 0.101ms (A5g-rev) | 1.91x | 0.62x | — | 8.98x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.209ms | — | 69.4µs (A1g-opt-c) | — | — | 0.808ms (A4g-rev) | 0.137ms (A5g-rev) | 1.98x | 0.84x | — | 5.88x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.218ms | — | 0.163ms (A1g-opt-c) | — | — | 1.231ms (A4g-rev) | 0.339ms (A5g-rev) | 2.09x | 1.94x | — | 3.63x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.527ms | — | 0.520ms (A1g-opt-c) | — | — | 1.315ms (A4g-rev) | 1.153ms (A5g-rev) | 2.22x | 2.18x | — | 1.14x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.687ms | — | 1.663ms (A1g-opt-c) | — | — | 3.943ms (A4g-rev) | 2.956ms (A5g-rev) | 1.78x | 1.64x | — | 1.33x |
| solver | cpu/fp32 | ne=8(nf=16) | — | — | 3.545ms (A1-opt) | 8.072ms | — | 20.469ms (A4-rev) | — (—) | 5.77x | 5.77x | — | — |
| solver | cpu/fp32 | ne=16(nf=32) | — | — | 5.064ms (A1-opt) | 8.896ms | — | 21.460ms (A4-rev) | — (—) | 4.24x | 4.24x | — | — |
| solver | cpu/fp32 | ne=32(nf=64) | — | — | — | 0.371s | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | ne=64(nf=128) | — | — | — | 3.099s | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | ne=128(nf=256) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | ne=8(nf=16) | — | 11.300ms | 8.161ms (A1-opt) | 13.334ms | 68.594ms | 38.737ms (A4-rev) | — (—) | 4.75x | 4.75x | 1.8x | — |
| solver | cpu/fp64 | ne=16(nf=32) | — | 13.863ms | 8.872ms (A1-opt) | 14.218ms | 74.279ms | 39.830ms (A4-rev) | — (—) | 4.49x | 4.49x | 1.9x | — |
| solver | cpu/fp64 | ne=32(nf=64) | — | 16.848ms | 11.300ms (A1-opt) | 0.604s | 0.743s | 0.327s (A4-rev) | — (—) | 28.92x | 28.92x | 2.3x | — |
| solver | cpu/fp64 | ne=64(nf=128) | — | 1.464s | 30.069ms (A1-opt) | 45.043ms | 3.813s | 68.898ms (A4-rev) | — (—) | 2.29x | 2.29x | 55.3x | — |
| solver | cpu/fp64 | ne=128(nf=256) | — | 0.718s | 0.177s (A1-opt) | 19.702s | 13.969s | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=8(nf=16) | — | — | 10.067ms (A1-opt) | 15.219ms | — | 44.924ms (A4-rev) | 14.565ms (A5) | 1.45x | 1.45x | — | 3.08x |
| solver | cuda/fp32 | ne=16(nf=32) | — | — | 14.948ms (A1-opt-c) | 17.656ms | — | 31.947ms (A4-rev) | 17.304ms (A5) | 1.16x | 1.12x | — | 1.85x |
| solver | cuda/fp32 | ne=32(nf=64) | — | — | — | 18.908ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=64(nf=128) | — | — | — | 24.391ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=128(nf=256) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=8(nf=16) | — | — | 21.015ms (A1-opt) | 30.003ms | — | 82.601ms (A4-rev) | 29.189ms (A5) | 1.39x | 1.39x | — | 2.83x |
| solver | cuda/fp64 | ne=16(nf=32) | — | — | 22.812ms (A1-opt) | 30.982ms | — | 64.689ms (A4-rev) | 30.849ms (A5) | 1.35x | 1.35x | — | 2.10x |
| solver | cuda/fp64 | ne=32(nf=64) | — | — | 28.014ms (A1-opt) | 35.803ms | — | 72.802ms (A4-rev) | 37.285ms (A5) | 1.33x | 1.33x | — | 1.95x |
| solver | cuda/fp64 | ne=64(nf=128) | — | — | 53.360ms (A1-opt) | 61.471ms | — | 94.678ms (A4-rev) | 61.991ms (A5) | 1.16x | 1.16x | — | 1.53x |
| solver | cuda/fp64 | ne=128(nf=256) | — | — | 97.576ms (A1-opt) | 0.107s | — | 0.131s (A4-rev) | 0.106s (A5) | 1.09x | 1.09x | — | 1.24x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 0.105ms | 0.458ms | 4.36x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 0.120ms | 0.497ms | 4.12x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 0.215ms | 0.739ms | 3.43x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 39.946ms | 98.985ms | 2.48x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 36.983ms | 99.621ms | 2.69x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 87.999ms | 0.201s | 2.28x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 98.996ms | 27.541ms | 0.28x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 82.1µs | 0.412ms | 5.02x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.104ms | 0.489ms | 4.70x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 11.997ms | 24.000ms | 2.00x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 0.321ms | 1.095ms | 3.41x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.527ms | 92.039ms | 174.52x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 88.999ms | 0.185s | 2.08x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.110s | 0.208s | 1.89x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.206ms | 1.197ms | 5.81x | 46.3µs | 68.6µs | 1.48x |
| local_op_scalar | cuda/fp32 | B=256 | 0.209ms | 1.222ms | 5.85x | 46.6µs | 69.7µs | 1.49x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.206ms | 1.235ms | 6.00x | 45.9µs | 71.4µs | 1.55x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.210ms | 1.010ms | 4.82x | 49.6µs | 73.4µs | 1.48x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.210ms | 1.255ms | 5.97x | 59.0µs | 95.1µs | 1.61x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.209ms | 0.859ms | 4.11x | 0.120ms | 0.250ms | 2.09x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.363ms | 1.298ms | 3.57x | 0.267ms | 1.153ms | 4.32x |
| local_op_scalar | cuda/fp64 | B=32 | 0.213ms | 0.884ms | 4.15x | 58.5µs | 94.5µs | 1.62x |
| local_op_scalar | cuda/fp64 | B=256 | 0.209ms | 1.219ms | 5.82x | 60.9µs | 0.103ms | 1.70x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.280ms | 0.908ms | 3.25x | 62.0µs | 0.101ms | 1.63x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.209ms | 0.808ms | 3.88x | 81.9µs | 0.137ms | 1.68x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.218ms | 1.231ms | 5.66x | 0.162ms | 0.339ms | 2.09x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.527ms | 1.315ms | 2.50x | 0.514ms | 1.153ms | 2.25x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.687ms | 3.943ms | 2.34x | 1.528ms | 2.956ms | 1.93x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | ne=8(nf=16) | 57.8µs | 0.166ms | 0.35x | 1.011ms | 0.373ms | 2.71x | 0.15x | YES(GPU更慢) |
| assembly | fp32 | ne=16(nf=32) | 61.6µs | 0.168ms | 0.37x | 1.045ms | 0.354ms | 2.95x | 0.17x | YES(GPU更慢) |
| assembly | fp32 | ne=32(nf=64) | 0.133ms | 0.165ms | 0.81x | 12.035ms | 0.356ms | 33.82x | 0.37x | YES(GPU更慢) |
| assembly | fp32 | ne=64(nf=128) | 0.109ms | 0.165ms | 0.66x | 12.047ms | 0.358ms | 33.67x | 0.30x | YES(GPU更慢) |
| assembly | fp32 | ne=128(nf=256) | 31.981ms | 0.168ms | 190.02x | 2.048ms | 0.347ms | 5.90x | 92.19x | no |
| assembly | fp64 | ne=8(nf=16) | 68.5µs | 0.170ms | 0.40x | 0.992ms | 0.361ms | 2.75x | 0.19x | YES(GPU更慢) |
| assembly | fp64 | ne=16(nf=32) | 68.9µs | 0.175ms | 0.39x | 1.120ms | 0.358ms | 3.13x | 0.19x | YES(GPU更慢) |
| assembly | fp64 | ne=32(nf=64) | 76.4µs | 0.169ms | 0.45x | 1.283ms | 0.356ms | 3.60x | 0.21x | YES(GPU更慢) |
| assembly | fp64 | ne=64(nf=128) | 0.162ms | 0.166ms | 0.98x | 1.536ms | 0.364ms | 4.22x | 0.44x | YES(GPU更慢) |
| assembly | fp64 | ne=128(nf=256) | 0.248ms | 0.168ms | 1.47x | 2.186ms | 0.415ms | 5.27x | 0.60x | YES(GPU更慢) |
| local_op | fp32 | B=32 | 0.128ms | 47.8µs | 2.68x | 11.979ms | 67.2µs | 178.28x | 1.91x | no |
| local_op | fp32 | B=256 | 0.236ms | 46.2µs | 5.10x | 63.735ms | 93.5µs | 681.77x | 2.52x | no |
| local_op | fp32 | B=1024 | 34.993ms | 46.9µs | 745.51x | 6.239ms | 0.177ms | 35.27x | 197.82x | no |
| local_op | fp32 | B=4096 | 48.928ms | 78.5µs | 623.05x | 0.136s | 0.474ms | 287.21x | 103.14x | no |
| local_op | fp32 | B=16384 | 49.204ms | 0.162ms | 303.28x | 0.131s | 1.885ms | 69.41x | 26.10x | no |
| local_op | fp32 | B=65536 | 0.126s | 0.220ms | 575.06x | 0.276s | 6.519ms | 42.32x | 19.40x | no |
| local_op | fp32 | B=262144 | 0.245s | 0.537ms | 456.00x | 0.604s | 26.309ms | 22.95x | 9.30x | no |
| local_op | fp64 | B=32 | 0.117ms | 48.1µs | 2.43x | 12.001ms | 89.5µs | 134.07x | 1.30x | no |
| local_op | fp64 | B=256 | 29.998ms | 51.5µs | 582.92x | 4.801ms | 0.134ms | 35.79x | 223.61x | no |
| local_op | fp64 | B=1024 | 36.694ms | 59.5µs | 617.13x | 11.248ms | 0.297ms | 37.90x | 123.65x | no |
| local_op | fp64 | B=4096 | 47.281ms | 0.166ms | 284.43x | 0.120s | 0.933ms | 128.29x | 50.67x | no |
| local_op | fp64 | B=16384 | 70.794ms | 0.229ms | 309.11x | 0.170s | 3.137ms | 54.24x | 22.57x | no |
| local_op | fp64 | B=65536 | 0.176s | 0.531ms | 331.45x | 0.396s | 10.706ms | 36.99x | 16.44x | no |
| local_op | fp64 | B=262144 | 0.449s | 1.722ms | 260.83x | 1.013s | 41.938ms | 24.15x | 10.71x | no |
| local_op_scalar | fp32 | B=32 | 80.0µs | 47.4µs | 1.69x | 0.458ms | 68.6µs | 6.68x | 1.17x | no |
| local_op_scalar | fp32 | B=256 | 91.9µs | 47.8µs | 1.92x | 0.497ms | 69.7µs | 7.13x | 1.32x | no |
| local_op_scalar | fp32 | B=1024 | 0.165ms | 47.1µs | 3.52x | 0.739ms | 71.4µs | 10.35x | 2.32x | no |
| local_op_scalar | fp32 | B=4096 | 37.967ms | 46.4µs | 817.69x | 98.985ms | 73.4µs | 1348.36x | 517.18x | no |
| local_op_scalar | fp32 | B=16384 | 37.004ms | 50.9µs | 727.49x | 99.621ms | 95.1µs | 1047.72x | 389.17x | no |
| local_op_scalar | fp32 | B=65536 | 60.994ms | 0.116ms | 525.33x | 0.201s | 0.250ms | 802.02x | 243.67x | no |
| local_op_scalar | fp32 | B=262144 | 23.876ms | 0.302ms | 78.93x | 27.541ms | 1.153ms | 23.88x | 20.70x | no |
| local_op_scalar | fp64 | B=32 | 64.5µs | 52.0µs | 1.24x | 0.412ms | 94.5µs | 4.36x | 0.68x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=256 | 81.9µs | 51.9µs | 1.58x | 0.489ms | 0.103ms | 4.73x | 0.79x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=1024 | 11.988ms | 53.1µs | 225.98x | 24.000ms | 0.101ms | 237.37x | 118.57x | no |
| local_op_scalar | fp64 | B=4096 | 0.287ms | 69.4µs | 4.14x | 1.095ms | 0.137ms | 7.96x | 2.09x | no |
| local_op_scalar | fp64 | B=16384 | 33.001ms | 0.163ms | 202.73x | 92.039ms | 0.339ms | 271.16x | 97.22x | no |
| local_op_scalar | fp64 | B=65536 | 59.320ms | 0.520ms | 113.98x | 0.185s | 1.153ms | 160.40x | 51.44x | no |
| local_op_scalar | fp64 | B=262144 | 86.100ms | 1.663ms | 51.78x | 0.208s | 2.956ms | 70.50x | 29.12x | no |
| solver | fp32 | ne=8(nf=16) | 3.545ms | 10.067ms | 0.35x | 20.469ms | 14.565ms | 1.41x | 0.24x | YES(GPU更慢) |
| solver | fp32 | ne=16(nf=32) | 5.064ms | 14.948ms | 0.34x | 21.460ms | 17.304ms | 1.24x | 0.29x | YES(GPU更慢) |
| solver | fp32 | ne=32(nf=64) | — | — | — | — | — | — | — | no |
| solver | fp32 | ne=64(nf=128) | — | — | — | — | — | — | — | no |
| solver | fp32 | ne=128(nf=256) | — | — | — | — | — | — | — | no |
| solver | fp64 | ne=8(nf=16) | 8.161ms | 21.015ms | 0.39x | 38.737ms | 29.189ms | 1.33x | 0.28x | YES(GPU更慢) |
| solver | fp64 | ne=16(nf=32) | 8.872ms | 22.812ms | 0.39x | 39.830ms | 30.849ms | 1.29x | 0.29x | YES(GPU更慢) |
| solver | fp64 | ne=32(nf=64) | 11.300ms | 28.014ms | 0.40x | 0.327s | 37.285ms | 8.77x | 0.30x | YES(GPU更慢) |
| solver | fp64 | ne=64(nf=128) | 30.069ms | 53.360ms | 0.56x | 68.898ms | 61.991ms | 1.11x | 0.49x | YES(GPU更慢) |
| solver | fp64 | ne=128(nf=256) | 0.177s | 97.576ms | 1.81x | — | 0.106s | — | 1.66x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.145ms | 0.1s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 38.9µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.549ms | 0.8s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 3.732ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.293ms | 0.3s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 65.0µs | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 93.1µs | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 26.327ms | 2.6s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 30.692ms | 0.2s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 45.227ms | 0.2s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.230ms | 4.7s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 46.8µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 1.705ms | 1.7s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 7.957ms | 0.1s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.300ms | 0.5s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 87.6µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.141ms | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 41.605ms | 3.1s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 52.101ms | 0.3s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 83.437ms | 0.4s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.166ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 42.8µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.245ms | 0.6s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.379ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.173ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 38.5µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.304ms | 0.6s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.414ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.106ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 67.9µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.823ms | 1.2s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.889ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.173ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 57.1µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 1.350ms | 0.8s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 1.741ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.182ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 49.3µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 1.623ms | 0.7s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 1.941ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.966ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 93.8µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 3.415ms | 1.4s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 3.692ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 15 条）：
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
  - cuda: compile(jacfwd(force)): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.430e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=32 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Double but found Float
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=32 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.430e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=32 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Float but found Double
- `local_op cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.331e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=256 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Double but found Float
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.331e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=256 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Float but found Double
- `local_op cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=1.331e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=1024 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Double but found Float
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=1.331e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=1024 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Float but found Double
- `local_op cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=1.272e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cpu/fp32 B=4096 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Double but found Float
- `local_op cuda/fp64 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=1.272e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=4096 A4-hess-fwd`: **ERROR** — RuntimeError: expected scalar type Float but found Double
- （其余 122 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c05.py --out results/C05 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C05
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 754
  rows_ok: 572
  rows_negative: 162
  compile_failures: 15
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.442e-08
```
