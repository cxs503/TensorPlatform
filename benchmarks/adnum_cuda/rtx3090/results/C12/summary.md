# C12 — D2Q9 LBM Collision Linearization & von Neumann Stability (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorLBM` @ `ec13847a5d5e`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：802（OK=750, 异常/负面=12）
- FP64 全方法相对解析参考最大误差：`5.410e-10`

## 摘要 / Abstract
本目录记录 `C12` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C12` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op_bgk` / `local_op_mrt`：`size=B` 为独立 D2Q9 格点数（与 `examples/adnum_c12.py` 同一平衡态采样 `u~U(-0.09,0.09)`、`tau=0.8`）；`A1-orig` 为原仓 `collision_jacobian_batch(..., backend='analytic')`（含主机同步校验与每步 `C.to`/`W_EXACT` 分配）；`A1-opt` 缓存设备常量并去除主机同步，保持完全相同的解析雅科夫代数；`local_op_*_scalar` 采用代理目标 `J=0.5*||f^post||^2` 及其解析梯度 `A1g-opt`；
- `spectral_scan`：`size=12*n_theta^2` 为 `(tau∈{0.45,0.55,0.8,1.2}×Ma∈{0,0.15,0.35})×(n_theta×n_theta)` 波矢网格总点数；原仓 `von_neumann.lambda_max_grid` 为 NumPy CPU FP64 实现，在 CUDA 与 FP32 下如实记为 `UNSUPPORTED`；`A1-opt`/`A4-rev`/`A5` 为等价纯 PyTorch 设备端批量 `eigvals` 扫描（同一碰撞矩阵与波矢离散）；
- `rollout`：`size=9*N^2` 为 `N×N` 周期盒总分布自由度，沿用 `examples/adnum_c12.py` 20 步模态回放设置（`u0=(0.05,0)`、`kx=2π/N, ky=4π/N`、`amp=1e-6`），对比矩阵无关 `A4`（`jvp`）、逐格点雅科夫矩阵形式 `A4-Jrev`（`vmap(jacrev)`）与编译版 `A5`；
- FP32 组单独列示，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op_bgk | cpu/fp32 | B=32 | 0.319ms | 6.468ms | 5.998ms (A1-opt) | 7.143ms | 41.369ms | 2.157ms (A4-rev) | — (—) | 0.36x | 0.36x | 19.2x | — |
| local_op_bgk | cpu/fp32 | B=256 | 0.359ms | 13.737ms | 13.997ms (A1-opt) | 8.072ms | 0.315s | 6.002ms (A4-rev) | — (—) | 0.43x | 0.43x | 52.4x | — |
| local_op_bgk | cpu/fp32 | B=1024 | 0.454ms | 30.948ms | 1.283ms (A1-opt) | 9.887ms | 1.242s | 3.815ms (A4-rev) | — (—) | 2.97x | 2.97x | 325.5x | — |
| local_op_bgk | cpu/fp32 | B=4096 | 0.772ms | 2.302ms | 0.111s (A1-opt) | 2.443s | 4.962s | 0.282s (A4-rev) | — (—) | 2.54x | 2.54x | 17.6x | — |
| local_op_bgk | cpu/fp32 | B=16384 | 0.124s | 0.165s | 3.795ms (A1-opt) | 1.912s | 20.012s | 0.319s (A4-rev) | — (—) | 84.06x | 84.06x | 62.7x | — |
| local_op_bgk | cpu/fp32 | B=65536 | 0.173s | 0.223s | 0.197s (A1-opt) | 67.745ms | 80.203s | 60.106ms (A4-rev) | — (—) | 0.31x | 0.31x | 1334.4x | — |
| local_op_bgk | cpu/fp32 | B=262144 | 0.188s | 0.296s | 0.257s (A1-opt) | 0.546s | 318.427s | 0.579s (A4-rev) | — (—) | 2.25x | 2.25x | 550.0x | — |
| local_op_bgk | cpu/fp64 | B=32 | 0.316ms | 5.998ms | 5.999ms (A1-opt) | 6.992ms | 39.148ms | 2.220ms (A4-rev) | — (—) | 0.37x | 0.37x | 17.6x | — |
| local_op_bgk | cpu/fp64 | B=256 | 0.350ms | 15.044ms | 11.998ms (A1-opt) | 7.653ms | 0.327s | 12.348ms (A4-fwd) | — (—) | 1.03x | 1.03x | 26.5x | — |
| local_op_bgk | cpu/fp64 | B=1024 | 0.472ms | 29.994ms | 31.980ms (A1-opt) | 11.140ms | 1.343s | 0.125s (A4-rev) | — (—) | 3.90x | 3.90x | 10.8x | — |
| local_op_bgk | cpu/fp64 | B=4096 | 0.115s | 0.142s | 0.126s (A1-opt) | 2.415s | 5.021s | 0.325s (A4-rev) | — (—) | 2.58x | 2.58x | 15.5x | — |
| local_op_bgk | cpu/fp64 | B=16384 | 0.120s | 0.179s | 0.142s (A1-opt) | 40.033ms | 20.895s | 0.296s (A4-rev) | — (—) | 2.08x | 2.08x | 70.7x | — |
| local_op_bgk | cpu/fp64 | B=65536 | 0.172s | 0.239s | 0.210s (A1-opt) | 0.315s | 81.744s | 0.418s (A4-rev) | — (—) | 1.99x | 1.99x | 195.4x | — |
| local_op_bgk | cpu/fp64 | B=262144 | 0.217s | 0.199s | 0.333s (A1-opt) | 4.552s | 325.709s | 0.863s (A4-rev) | — (—) | 2.59x | 2.59x | 377.2x | — |
| local_op_bgk | cuda/fp32 | B=32 | 0.465ms | 0.795ms | 65.3µs (A1-opt-c) | 9.384ms | 86.697ms | 4.146ms (A4-rev) | 0.110ms (A5) | 1.69x | 0.23x | 20.9x | 37.67x |
| local_op_bgk | cuda/fp32 | B=256 | 0.460ms | 0.794ms | 71.0µs (A1-opt-c) | 9.382ms | 1.078s | 4.236ms (A4-rev) | 0.124ms (A5) | 1.75x | 0.26x | 254.4x | 34.09x |
| local_op_bgk | cuda/fp32 | B=1024 | 0.465ms | 0.800ms | 84.0µs (A1-opt-c) | 9.326ms | 4.908s | 4.080ms (A4-rev) | 0.167ms (A5) | 1.99x | 0.35x | 1202.8x | 24.40x |
| local_op_bgk | cuda/fp32 | B=4096 | 0.465ms | 0.830ms | 0.140ms (A1-opt-c) | 9.537ms | 19.461s | 2.785ms (A4-rev) | 0.252ms (A5) | 1.79x | 0.51x | 6988.0x | 11.07x |
| local_op_bgk | cuda/fp32 | B=16384 | 0.475ms | 1.024ms | 0.418ms (A1-opt-c) | 9.564ms | 71.234s | 4.227ms (A4-rev) | 0.713ms (A5) | 1.71x | 0.99x | 16852.9x | 5.92x |
| local_op_bgk | cuda/fp32 | B=65536 | 0.614ms | 2.065ms | 1.540ms (A1-opt-c) | 9.708ms | 171.538s | 5.178ms (A4-fwd) | 2.943ms (A5) | 1.91x | 1.67x | 33125.3x | 1.76x |
| local_op_bgk | cuda/fp32 | B=262144 | 0.641ms | 6.307ms | 5.479ms (A1-opt-c) | 13.595ms | 775.802s | 13.248ms (A4-fwd) | 13.069ms (A5) | 2.39x | 2.19x | 58560.6x | 1.01x |
| local_op_bgk | cuda/fp64 | B=32 | 0.455ms | 0.781ms | 88.5µs (A1-opt-c) | 9.473ms | 0.150s | 2.518ms (A4-rev) | 0.152ms (A5) | 1.71x | 0.32x | 59.5x | 16.60x |
| local_op_bgk | cuda/fp64 | B=256 | 0.462ms | 0.797ms | 0.135ms (A1-opt-c) | 9.424ms | 0.820s | 3.872ms (A4-rev) | 0.177ms (A5) | 1.31x | 0.37x | 211.7x | 21.92x |
| local_op_bgk | cuda/fp64 | B=1024 | 0.459ms | 0.874ms | 0.262ms (A1-opt-c) | 9.432ms | 3.967s | 3.814ms (A4-rev) | 0.285ms (A5) | 1.09x | 0.51x | 1040.0x | 13.40x |
| local_op_bgk | cuda/fp64 | B=4096 | 0.466ms | 1.368ms | 0.772ms (A1-opt-c) | 9.541ms | 19.327s | 4.353ms (A4-rev) | 0.786ms (A5) | 1.02x | 0.74x | 4440.3x | 5.54x |
| local_op_bgk | cuda/fp64 | B=16384 | 0.477ms | 3.451ms | 2.948ms (A1-opt-c) | 9.497ms | 82.621s | 3.938ms (A4-rev) | 2.906ms (A5) | 0.99x | 0.92x | 20978.4x | 1.36x |
| local_op_bgk | cuda/fp64 | B=65536 | 0.619ms | 11.916ms | 10.055ms (A1-opt-c) | 10.119ms | 322.329s | 12.037ms (A4-rev) | 9.616ms (A5) | 0.96x | 0.94x | 26778.3x | 1.25x |
| local_op_bgk | cuda/fp64 | B=262144 | 1.839ms | 40.784ms | 39.385ms (A1-opt-c) | 34.797ms | 618.445s | 39.334ms (A4-rev) | 37.007ms (A5) | 0.94x | 0.91x | 15723.0x | 1.06x |
| local_op_bgk_scalar | cpu/fp32 | B=32 | 0.198ms | — | 5.998ms (A1g-opt) | — | — | 0.830ms (A4g-rev) | — (—) | 0.14x | 0.14x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=256 | 0.223ms | — | 11.997ms (A1g-opt) | — | — | 0.912ms (A4g-rev) | — (—) | 0.08x | 0.08x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=1024 | 0.312ms | — | 1.798ms (A1g-opt) | — | — | 1.131ms (A4g-rev) | — (—) | 0.63x | 0.63x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=4096 | 85.017ms | — | 0.205s (A1g-opt) | — | — | 0.232s (A4g-rev) | — (—) | 1.13x | 1.13x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=16384 | 0.105s | — | 0.250s (A1g-opt) | — | — | 0.253s (A4g-rev) | — (—) | 1.01x | 1.01x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=65536 | 0.150s | — | 0.319s (A1g-opt) | — | — | 0.428s (A4g-rev) | — (—) | 1.34x | 1.34x | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=262144 | 0.165s | — | 0.151s (A1g-opt) | — | — | 0.391s (A4g-rev) | — (—) | 2.59x | 2.59x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=32 | 0.172ms | — | 6.974ms (A1g-opt) | — | — | 0.774ms (A4g-rev) | — (—) | 0.11x | 0.11x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=256 | 0.208ms | — | 12.989ms (A1g-opt) | — | — | 0.886ms (A4g-rev) | — (—) | 0.07x | 0.07x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=1024 | 0.340ms | — | 39.957ms (A1g-opt) | — | — | 1.223ms (A4g-rev) | — (—) | 0.03x | 0.03x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=4096 | 1.032ms | — | 5.019ms (A1g-opt) | — | — | 2.646ms (A4g-rev) | — (—) | 0.53x | 0.53x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=16384 | 0.103s | — | 0.250s (A1g-opt) | — | — | 0.269s (A4g-rev) | — (—) | 1.08x | 1.08x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=65536 | 0.169s | — | 0.333s (A1g-opt) | — | — | 0.395s (A4g-rev) | — (—) | 1.19x | 1.19x | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=262144 | 0.174s | — | 0.527s (A1g-opt) | — | — | 0.424s (A4g-rev) | — (—) | 0.81x | 0.81x | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=32 | 0.359ms | — | 97.1µs (A1g-opt-c) | — | — | 2.279ms (A4g-rev) | 0.113ms (A5g-rev) | 1.16x | 0.14x | — | 20.15x |
| local_op_bgk_scalar | cuda/fp32 | B=256 | 0.358ms | — | 0.103ms (A1g-opt-c) | — | — | 2.309ms (A4g-rev) | 0.116ms (A5g-rev) | 1.12x | 0.14x | — | 19.90x |
| local_op_bgk_scalar | cuda/fp32 | B=1024 | 0.380ms | — | 0.118ms (A1g-opt-c) | — | — | 2.332ms (A4g-rev) | 0.116ms (A5g-rev) | 0.99x | 0.14x | — | 20.07x |
| local_op_bgk_scalar | cuda/fp32 | B=4096 | 0.362ms | — | 0.177ms (A1g-opt-c) | — | — | 2.346ms (A4g-rev) | 0.120ms (A5g-rev) | 0.68x | 0.14x | — | 19.60x |
| local_op_bgk_scalar | cuda/fp32 | B=16384 | 0.359ms | — | 0.477ms (A1g-opt-c) | — | — | 2.316ms (A4g-rev) | 0.148ms (A5g-rev) | 0.31x | 0.15x | — | 15.67x |
| local_op_bgk_scalar | cuda/fp32 | B=65536 | 0.364ms | — | 1.726ms (A1g-opt-c) | — | — | 2.405ms (A4g-rev) | 0.325ms (A5g-rev) | 0.19x | 0.15x | — | 7.39x |
| local_op_bgk_scalar | cuda/fp32 | B=262144 | 0.546ms | — | 6.220ms (A1g-opt-c) | — | — | 2.558ms (A4g-rev) | 1.427ms (A5g-rev) | 0.23x | 0.21x | — | 1.79x |
| local_op_bgk_scalar | cuda/fp64 | B=32 | 0.356ms | — | 0.140ms (A1g-opt-c) | — | — | 2.323ms (A4g-rev) | 0.170ms (A5g-rev) | 1.21x | 0.21x | — | 13.66x |
| local_op_bgk_scalar | cuda/fp64 | B=256 | 0.354ms | — | 0.193ms (A1g-opt-c) | — | — | 2.320ms (A4g-rev) | 0.167ms (A5g-rev) | 0.87x | 0.20x | — | 13.88x |
| local_op_bgk_scalar | cuda/fp64 | B=1024 | 0.366ms | — | 0.320ms (A1g-opt-c) | — | — | 1.237ms (A4g-rev) | 0.171ms (A5g-rev) | 0.54x | 0.21x | — | 7.24x |
| local_op_bgk_scalar | cuda/fp64 | B=4096 | 0.360ms | — | 0.862ms (A1g-opt-c) | — | — | 1.560ms (A4g-rev) | 0.216ms (A5g-rev) | 0.25x | 0.16x | — | 7.23x |
| local_op_bgk_scalar | cuda/fp64 | B=16384 | 0.378ms | — | 3.187ms (A1g-opt-c) | — | — | 2.385ms (A4g-rev) | 0.485ms (A5g-rev) | 0.15x | 0.14x | — | 4.92x |
| local_op_bgk_scalar | cuda/fp64 | B=65536 | 0.721ms | — | 10.961ms (A1g-opt-c) | — | — | 2.174ms (A4g-rev) | 1.624ms (A5g-rev) | 0.15x | 0.13x | — | 1.34x |
| local_op_bgk_scalar | cuda/fp64 | B=262144 | 2.497ms | — | 42.373ms (A1g-opt-c) | — | — | 5.519ms (A4g-rev) | 4.858ms (A5g-rev) | 0.11x | 0.11x | — | 1.14x |
| local_op_mrt | cpu/fp32 | B=32 | 0.335ms | 8.100ms | 5.998ms (A1-opt) | 7.487ms | 40.280ms | 2.262ms (A4-rev) | — (—) | 0.38x | 0.38x | 17.8x | — |
| local_op_mrt | cpu/fp32 | B=256 | 0.514ms | 12.995ms | 12.009ms (A1-opt) | 7.864ms | 0.316s | 6.007ms (A4-rev) | — (—) | 0.50x | 0.50x | 52.5x | — |
| local_op_mrt | cpu/fp32 | B=1024 | 0.455ms | 1.573ms | 30.002ms (A1-opt) | 10.059ms | 1.273s | 0.106s (A4-rev) | — (—) | 3.54x | 3.54x | 12.0x | — |
| local_op_mrt | cpu/fp32 | B=4096 | 0.114s | 5.131ms | 0.122s (A1-opt) | 20.522ms | 4.996s | 4.995ms (A4-rev) | — (—) | 0.04x | 0.04x | 1000.2x | — |
| local_op_mrt | cpu/fp32 | B=16384 | 0.970ms | 4.481ms | 3.233ms (A1-opt) | 23.586ms | 20.045s | 0.199s (A4-rev) | — (—) | 61.43x | 61.43x | 100.9x | — |
| local_op_mrt | cpu/fp32 | B=65536 | 2.427ms | 20.558ms | 20.635ms (A1-opt) | 0.927s | 79.799s | 56.072ms (A4-rev) | — (—) | 2.72x | 2.72x | 1423.1x | — |
| local_op_mrt | cpu/fp32 | B=262144 | 0.194s | 0.339s | 0.252s (A1-opt) | 2.359s | 321.404s | 0.595s (A4-rev) | — (—) | 2.36x | 2.36x | 540.6x | — |
| local_op_mrt | cpu/fp64 | B=32 | 0.308ms | 5.997ms | 6.003ms (A1-opt) | 6.805ms | 38.813ms | 2.171ms (A4-rev) | — (—) | 0.36x | 0.36x | 17.9x | — |
| local_op_mrt | cpu/fp64 | B=256 | 0.346ms | 0.988ms | 11.993ms (A1-opt) | 8.174ms | 0.328s | 12.248ms (A4-rev) | — (—) | 1.02x | 1.02x | 26.8x | — |
| local_op_mrt | cpu/fp64 | B=1024 | 0.727ms | 31.965ms | 31.870ms (A1-opt) | 10.806ms | 1.352s | 7.867ms (A4-fwd) | — (—) | 0.25x | 0.25x | 171.9x | — |
| local_op_mrt | cpu/fp64 | B=4096 | 0.123s | 0.169s | 0.126s (A1-opt) | 30.415ms | 5.253s | 7.302ms (A4-rev) | — (—) | 0.06x | 0.06x | 719.3x | — |
| local_op_mrt | cpu/fp64 | B=16384 | 0.133s | 8.582ms | 91.809ms (A1-opt) | 2.447s | 20.857s | 0.303s (A4-rev) | — (—) | 3.31x | 3.31x | 68.7x | — |
| local_op_mrt | cpu/fp64 | B=65536 | 0.200s | 0.249s | 43.840ms (A1-opt) | 4.071s | 81.973s | 0.288s (A4-rev) | — (—) | 6.58x | 6.58x | 284.4x | — |
| local_op_mrt | cpu/fp64 | B=262144 | 47.120ms | 0.375s | 0.330s (A1-opt) | 2.206s | 324.903s | 0.891s (A4-rev) | — (—) | 2.70x | 2.70x | 364.7x | — |
| local_op_mrt | cuda/fp32 | B=32 | 0.487ms | 0.822ms | 66.5µs (A1-opt-c) | 9.787ms | 0.159s | 3.923ms (A4-rev) | 0.110ms (A5) | 1.66x | 0.22x | 40.4x | 35.62x |
| local_op_mrt | cuda/fp32 | B=256 | 0.607ms | 0.800ms | 70.4µs (A1-opt-c) | 9.371ms | 0.863s | 2.911ms (A4-rev) | 0.125ms (A5) | 1.77x | 0.26x | 296.3x | 23.38x |
| local_op_mrt | cuda/fp32 | B=1024 | 0.470ms | 0.796ms | 83.8µs (A1-opt-c) | 9.434ms | 2.632s | 3.879ms (A4-rev) | 0.164ms (A5) | 1.96x | 0.34x | 678.6x | 23.67x |
| local_op_mrt | cuda/fp32 | B=4096 | 0.458ms | 0.813ms | 0.139ms (A1-opt-c) | 9.518ms | 18.690s | 2.618ms (A4-rev) | 0.252ms (A5) | 1.81x | 0.51x | 7139.8x | 10.38x |
| local_op_mrt | cuda/fp32 | B=16384 | 0.465ms | 1.036ms | 0.418ms (A1-opt-c) | 9.526ms | 66.980s | 4.761ms (A4-rev) | 0.714ms (A5) | 1.71x | 1.00x | 14068.2x | 6.67x |
| local_op_mrt | cuda/fp32 | B=65536 | 0.456ms | 2.064ms | 1.539ms (A1-opt-c) | 9.787ms | 163.663s | 5.190ms (A4-fwd) | 2.940ms (A5) | 1.91x | 1.69x | 31531.3x | 1.77x |
| local_op_mrt | cuda/fp32 | B=262144 | 0.645ms | 6.303ms | 5.224ms (A1-opt-c) | 13.537ms | 1123.407s | 13.267ms (A4-fwd) | 13.062ms (A5) | 2.50x | 2.18x | 84679.6x | 1.02x |
| local_op_mrt | cuda/fp64 | B=32 | 0.484ms | 0.819ms | 89.0µs (A1-opt-c) | 9.488ms | 94.087ms | 2.291ms (A4-rev) | 0.152ms (A5) | 1.71x | 0.32x | 41.1x | 15.04x |
| local_op_mrt | cuda/fp64 | B=256 | 0.467ms | 0.815ms | 0.138ms (A1-opt-c) | 9.500ms | 0.911s | 4.008ms (A4-rev) | 0.177ms (A5) | 1.28x | 0.36x | 227.4x | 22.67x |
| local_op_mrt | cuda/fp64 | B=1024 | 0.488ms | 0.883ms | 0.262ms (A1-opt-c) | 9.642ms | 5.125s | 2.312ms (A4-rev) | 0.286ms (A5) | 1.09x | 0.51x | 2217.0x | 8.09x |
| local_op_mrt | cuda/fp64 | B=4096 | 0.473ms | 1.368ms | 0.772ms (A1-opt-c) | 9.529ms | 9.623s | 2.989ms (A4-rev) | 0.786ms (A5) | 1.02x | 0.73x | 3219.0x | 3.80x |
| local_op_mrt | cuda/fp64 | B=16384 | 0.476ms | 3.458ms | 2.970ms (A1-opt-c) | 9.494ms | 78.149s | 4.570ms (A4-rev) | 2.904ms (A5) | 0.98x | 0.92x | 17101.9x | 1.57x |
| local_op_mrt | cuda/fp64 | B=65536 | 0.620ms | 12.063ms | 10.139ms (A1-opt-c) | 10.530ms | 230.381s | 11.616ms (A4-rev) | 9.532ms (A5) | 0.94x | 0.93x | 19833.9x | 1.22x |
| local_op_mrt | cuda/fp64 | B=262144 | 1.841ms | 40.881ms | 39.880ms (A1-opt-c) | 34.893ms | 1074.498s | 39.867ms (A4-rev) | 37.280ms (A5) | 0.93x | 0.91x | 26952.3x | 1.07x |
| local_op_mrt_scalar | cpu/fp32 | B=32 | 0.198ms | — | 7.992ms (A1g-opt) | — | — | 0.872ms (A4g-rev) | — (—) | 0.11x | 0.11x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=256 | 0.223ms | — | 13.248ms (A1g-opt) | — | — | 0.921ms (A4g-rev) | — (—) | 0.07x | 0.07x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=1024 | 0.305ms | — | 39.995ms (A1g-opt) | — | — | 1.142ms (A4g-rev) | — (—) | 0.03x | 0.03x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=4096 | 0.713ms | — | 2.673ms (A1g-opt) | — | — | 2.187ms (A4g-rev) | — (—) | 0.82x | 0.82x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=16384 | 0.114s | — | 0.250s (A1g-opt) | — | — | 0.270s (A4g-rev) | — (—) | 1.08x | 1.08x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=65536 | 0.153s | — | 0.325s (A1g-opt) | — | — | 0.437s (A4g-rev) | — (—) | 1.35x | 1.35x | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=262144 | 0.152s | — | 0.114s (A1g-opt) | — | — | 31.680ms (A4g-rev) | — (—) | 0.28x | 0.28x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=32 | 0.248ms | — | 5.994ms (A1g-opt) | — | — | 0.787ms (A4g-rev) | — (—) | 0.13x | 0.13x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=256 | 0.209ms | — | 12.016ms (A1g-opt) | — | — | 0.918ms (A4g-rev) | — (—) | 0.08x | 0.08x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=1024 | 0.347ms | — | 1.903ms (A1g-opt) | — | — | 1.238ms (A4g-rev) | — (—) | 0.65x | 0.65x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=4096 | 0.835ms | — | 9.149ms (A1g-opt) | — | — | 0.212s (A4g-rev) | — (—) | 23.17x | 23.17x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=16384 | 0.113s | — | 0.265s (A1g-opt) | — | — | 0.257s (A4g-rev) | — (—) | 0.97x | 0.97x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=65536 | 0.162s | — | 0.342s (A1g-opt) | — | — | 0.401s (A4g-rev) | — (—) | 1.17x | 1.17x | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=262144 | 0.181s | — | 0.515s (A1g-opt) | — | — | 0.465s (A4g-rev) | — (—) | 0.90x | 0.90x | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=32 | 0.362ms | — | 97.5µs (A1g-opt-c) | — | — | 2.364ms (A4g-rev) | 0.114ms (A5g-rev) | 1.17x | 0.13x | — | 20.75x |
| local_op_mrt_scalar | cuda/fp32 | B=256 | 0.364ms | — | 0.103ms (A1g-opt-c) | — | — | 2.299ms (A4g-rev) | 0.116ms (A5g-rev) | 1.12x | 0.14x | — | 19.79x |
| local_op_mrt_scalar | cuda/fp32 | B=1024 | 0.361ms | — | 0.118ms (A1g-opt-c) | — | — | 2.407ms (A4g-rev) | 0.117ms (A5g-rev) | 0.99x | 0.14x | — | 20.66x |
| local_op_mrt_scalar | cuda/fp32 | B=4096 | 0.366ms | — | 0.178ms (A1g-opt-c) | — | — | 2.413ms (A4g-rev) | 0.119ms (A5g-rev) | 0.67x | 0.14x | — | 20.24x |
| local_op_mrt_scalar | cuda/fp32 | B=16384 | 0.361ms | — | 0.474ms (A1g-opt-c) | — | — | 2.302ms (A4g-rev) | 0.148ms (A5g-rev) | 0.31x | 0.15x | — | 15.51x |
| local_op_mrt_scalar | cuda/fp32 | B=65536 | 0.371ms | — | 1.711ms (A1g-opt-c) | — | — | 2.307ms (A4g-rev) | 0.329ms (A5g-rev) | 0.19x | 0.16x | — | 7.01x |
| local_op_mrt_scalar | cuda/fp32 | B=262144 | 0.545ms | — | 5.633ms (A1g-opt-c) | — | — | 2.363ms (A4g-rev) | 1.275ms (A5g-rev) | 0.23x | 0.19x | — | 1.85x |
| local_op_mrt_scalar | cuda/fp64 | B=32 | 0.369ms | — | 0.141ms (A1g-opt-c) | — | — | 2.332ms (A4g-rev) | 0.154ms (A5g-rev) | 1.10x | 0.18x | — | 15.11x |
| local_op_mrt_scalar | cuda/fp64 | B=256 | 0.363ms | — | 0.191ms (A1g-opt-c) | — | — | 1.205ms (A4g-rev) | 0.167ms (A5g-rev) | 0.87x | 0.20x | — | 7.21x |
| local_op_mrt_scalar | cuda/fp64 | B=1024 | 0.370ms | — | 0.320ms (A1g-opt-c) | — | — | 1.463ms (A4g-rev) | 0.171ms (A5g-rev) | 0.53x | 0.21x | — | 8.58x |
| local_op_mrt_scalar | cuda/fp64 | B=4096 | 0.374ms | — | 0.861ms (A1g-opt-c) | — | — | 2.347ms (A4g-rev) | 0.216ms (A5g-rev) | 0.25x | 0.16x | — | 10.88x |
| local_op_mrt_scalar | cuda/fp64 | B=16384 | 0.370ms | — | 3.185ms (A1g-opt-c) | — | — | 2.377ms (A4g-rev) | 0.492ms (A5g-rev) | 0.15x | 0.14x | — | 4.83x |
| local_op_mrt_scalar | cuda/fp64 | B=65536 | 0.718ms | — | 10.926ms (A1g-opt-c) | — | — | 2.366ms (A4g-rev) | 1.593ms (A5g-rev) | 0.15x | 0.13x | — | 1.49x |
| local_op_mrt_scalar | cuda/fp64 | B=262144 | 2.515ms | — | 42.459ms (A1g-opt-c) | — | — | 5.508ms (A4g-rev) | 4.867ms (A5g-rev) | 0.11x | 0.11x | — | 1.13x |
| rollout | cpu/fp32 | N=16(dof=2304) | 9.509ms | — | 39.522ms (A1-opt) | 28.542ms | — | 77.632ms (A4) | — (—) | 1.96x | 1.96x | — | — |
| rollout | cpu/fp32 | N=32(dof=9216) | 12.030ms | — | 0.734s (A1-opt) | 36.760ms | — | 84.867ms (A4) | — (—) | 0.12x | 0.12x | — | — |
| rollout | cpu/fp32 | N=64(dof=36864) | 28.910ms | — | 74.050ms (A1-opt) | 2.817s | — | 0.116s (A4) | — (—) | 1.57x | 1.57x | — | — |
| rollout | cpu/fp64 | N=16(dof=2304) | 9.663ms | — | 0.257s (A1-opt) | 28.423ms | — | 78.268ms (A4) | — (—) | 0.30x | 0.30x | — | — |
| rollout | cpu/fp64 | N=32(dof=9216) | 13.136ms | — | 57.947ms (A1-opt) | 39.344ms | — | 87.906ms (A4) | — (—) | 1.52x | 1.52x | — | — |
| rollout | cpu/fp64 | N=64(dof=36864) | 74.174ms | — | 91.854ms (A1-opt) | 4.269s | — | 4.211s (A4) | — (—) | 45.85x | 45.85x | — | — |
| rollout | cuda/fp32 | N=16(dof=2304) | 11.919ms | — | 28.276ms (A1-opt) | 35.461ms | — | 85.424ms (A4) | 15.191ms (A5) | 0.54x | 0.54x | — | 5.62x |
| rollout | cuda/fp32 | N=32(dof=9216) | 11.956ms | — | 28.391ms (A1-opt) | 35.375ms | — | 85.930ms (A4) | 14.945ms (A5) | 0.53x | 0.53x | — | 5.75x |
| rollout | cuda/fp32 | N=64(dof=36864) | 12.021ms | — | 29.268ms (A1-opt) | 35.587ms | — | 90.130ms (A4) | 15.036ms (A5) | 0.51x | 0.51x | — | 5.99x |
| rollout | cuda/fp64 | N=16(dof=2304) | 11.950ms | — | 28.327ms (A1-opt) | 35.527ms | — | 72.293ms (A4-Jrev) | 15.122ms (A5) | 0.53x | 0.53x | — | 4.78x |
| rollout | cuda/fp64 | N=32(dof=9216) | 12.021ms | — | 28.607ms (A1-opt) | 35.572ms | — | 85.248ms (A4) | 15.332ms (A5) | 0.54x | 0.54x | — | 5.56x |
| rollout | cuda/fp64 | N=64(dof=36864) | 12.163ms | — | 28.821ms (A1-opt) | 38.105ms | — | 86.373ms (A4) | 15.321ms (A5) | 0.53x | 0.53x | — | 5.64x |
| spectral_scan | cpu/fp32 | K=17x17(pts=3468) | — | — | 0.172s (A1-opt) | — | — | 0.172s (A4-rev) | — (—) | 1.00x | 1.00x | — | — |
| spectral_scan | cpu/fp32 | K=33x33(pts=13068) | — | — | 0.597s (A1-opt) | — | — | 0.586s (A4-rev) | — (—) | 0.98x | 0.98x | — | — |
| spectral_scan | cpu/fp64 | K=17x17(pts=3468) | — | 0.252s | 0.212s (A1-opt) | — | — | 0.218s (A4-rev) | — (—) | 1.03x | 1.03x | — | — |
| spectral_scan | cpu/fp64 | K=33x33(pts=13068) | — | 0.941s | 0.751s (A1-opt) | — | — | 0.762s (A4-rev) | — (—) | 1.01x | 1.01x | — | — |
| spectral_scan | cuda/fp32 | K=17x17(pts=3468) | — | — | 1.485s (A1-opt) | — | — | 1.485s (A4-rev) | 1.456s (A5) | 0.98x | 0.98x | — | 1.02x |
| spectral_scan | cuda/fp32 | K=33x33(pts=13068) | — | — | 5.634s (A1-opt) | — | — | 5.561s (A4-rev) | 5.544s (A5) | 0.98x | 0.98x | — | 1.00x |
| spectral_scan | cuda/fp64 | K=17x17(pts=3468) | — | — | 2.406s (A1-opt) | — | — | 2.410s (A4-rev) | 2.396s (A5) | 1.00x | 1.00x | — | 1.01x |
| spectral_scan | cuda/fp64 | K=33x33(pts=13068) | — | — | 9.115s (A1-opt) | — | — | 9.067s (A4-rev) | 9.050s (A5) | 0.99x | 0.99x | — | 1.00x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_bgk_scalar | cpu/fp32 | B=32 | 0.198ms | 0.830ms | 4.20x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=256 | 0.223ms | 0.912ms | 4.10x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=1024 | 0.312ms | 1.131ms | 3.62x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=4096 | 85.017ms | 0.232s | 2.73x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=16384 | 0.105s | 0.253s | 2.41x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=65536 | 0.150s | 0.428s | 2.85x | — | — | — |
| local_op_bgk_scalar | cpu/fp32 | B=262144 | 0.165s | 0.391s | 2.37x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=32 | 0.172ms | 0.774ms | 4.50x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=256 | 0.208ms | 0.886ms | 4.26x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=1024 | 0.340ms | 1.223ms | 3.60x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=4096 | 1.032ms | 2.646ms | 2.56x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=16384 | 0.103s | 0.269s | 2.61x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=65536 | 0.169s | 0.395s | 2.34x | — | — | — |
| local_op_bgk_scalar | cpu/fp64 | B=262144 | 0.174s | 0.424s | 2.44x | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=32 | 0.359ms | 2.279ms | 6.35x | 59.0µs | 0.113ms | 1.92x |
| local_op_bgk_scalar | cuda/fp32 | B=256 | 0.358ms | 2.309ms | 6.44x | 60.0µs | 0.116ms | 1.93x |
| local_op_bgk_scalar | cuda/fp32 | B=1024 | 0.380ms | 2.332ms | 6.13x | 60.3µs | 0.116ms | 1.93x |
| local_op_bgk_scalar | cuda/fp32 | B=4096 | 0.362ms | 2.346ms | 6.48x | 61.4µs | 0.120ms | 1.95x |
| local_op_bgk_scalar | cuda/fp32 | B=16384 | 0.359ms | 2.316ms | 6.45x | 75.0µs | 0.148ms | 1.97x |
| local_op_bgk_scalar | cuda/fp32 | B=65536 | 0.364ms | 2.405ms | 6.61x | 0.147ms | 0.325ms | 2.21x |
| local_op_bgk_scalar | cuda/fp32 | B=262144 | 0.546ms | 2.558ms | 4.68x | 0.304ms | 1.427ms | 4.70x |
| local_op_bgk_scalar | cuda/fp64 | B=32 | 0.356ms | 2.323ms | 6.53x | 79.9µs | 0.170ms | 2.13x |
| local_op_bgk_scalar | cuda/fp64 | B=256 | 0.354ms | 2.320ms | 6.55x | 83.9µs | 0.167ms | 1.99x |
| local_op_bgk_scalar | cuda/fp64 | B=1024 | 0.366ms | 1.237ms | 3.38x | 85.4µs | 0.171ms | 2.00x |
| local_op_bgk_scalar | cuda/fp64 | B=4096 | 0.360ms | 1.560ms | 4.33x | 0.109ms | 0.216ms | 1.99x |
| local_op_bgk_scalar | cuda/fp64 | B=16384 | 0.378ms | 2.385ms | 6.31x | 0.238ms | 0.485ms | 2.04x |
| local_op_bgk_scalar | cuda/fp64 | B=65536 | 0.721ms | 2.174ms | 3.01x | 0.730ms | 1.624ms | 2.22x |
| local_op_bgk_scalar | cuda/fp64 | B=262144 | 2.497ms | 5.519ms | 2.21x | 2.430ms | 4.858ms | 2.00x |
| local_op_mrt_scalar | cpu/fp32 | B=32 | 0.198ms | 0.872ms | 4.41x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=256 | 0.223ms | 0.921ms | 4.14x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=1024 | 0.305ms | 1.142ms | 3.74x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=4096 | 0.713ms | 2.187ms | 3.07x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=16384 | 0.114s | 0.270s | 2.37x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=65536 | 0.153s | 0.437s | 2.86x | — | — | — |
| local_op_mrt_scalar | cpu/fp32 | B=262144 | 0.152s | 31.680ms | 0.21x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=32 | 0.248ms | 0.787ms | 3.17x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=256 | 0.209ms | 0.918ms | 4.40x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=1024 | 0.347ms | 1.238ms | 3.57x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=4096 | 0.835ms | 0.212s | 254.03x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=16384 | 0.113s | 0.257s | 2.28x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=65536 | 0.162s | 0.401s | 2.48x | — | — | — |
| local_op_mrt_scalar | cpu/fp64 | B=262144 | 0.181s | 0.465s | 2.57x | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=32 | 0.362ms | 2.364ms | 6.54x | 59.1µs | 0.114ms | 1.93x |
| local_op_mrt_scalar | cuda/fp32 | B=256 | 0.364ms | 2.299ms | 6.31x | 60.9µs | 0.116ms | 1.91x |
| local_op_mrt_scalar | cuda/fp32 | B=1024 | 0.361ms | 2.407ms | 6.66x | 60.5µs | 0.117ms | 1.93x |
| local_op_mrt_scalar | cuda/fp32 | B=4096 | 0.366ms | 2.413ms | 6.59x | 61.5µs | 0.119ms | 1.94x |
| local_op_mrt_scalar | cuda/fp32 | B=16384 | 0.361ms | 2.302ms | 6.38x | 73.8µs | 0.148ms | 2.01x |
| local_op_mrt_scalar | cuda/fp32 | B=65536 | 0.371ms | 2.307ms | 6.21x | 0.153ms | 0.329ms | 2.15x |
| local_op_mrt_scalar | cuda/fp32 | B=262144 | 0.545ms | 2.363ms | 4.33x | 0.306ms | 1.275ms | 4.16x |
| local_op_mrt_scalar | cuda/fp64 | B=32 | 0.369ms | 2.332ms | 6.33x | 79.1µs | 0.154ms | 1.95x |
| local_op_mrt_scalar | cuda/fp64 | B=256 | 0.363ms | 1.205ms | 3.32x | 84.4µs | 0.167ms | 1.98x |
| local_op_mrt_scalar | cuda/fp64 | B=1024 | 0.370ms | 1.463ms | 3.96x | 85.4µs | 0.171ms | 2.00x |
| local_op_mrt_scalar | cuda/fp64 | B=4096 | 0.374ms | 2.347ms | 6.27x | 0.109ms | 0.216ms | 1.97x |
| local_op_mrt_scalar | cuda/fp64 | B=16384 | 0.370ms | 2.377ms | 6.42x | 0.243ms | 0.492ms | 2.02x |
| local_op_mrt_scalar | cuda/fp64 | B=65536 | 0.718ms | 2.366ms | 3.30x | 0.743ms | 1.593ms | 2.14x |
| local_op_mrt_scalar | cuda/fp64 | B=262144 | 2.515ms | 5.508ms | 2.19x | 2.433ms | 4.867ms | 2.00x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_op_bgk | fp32 | B=32 | 5.998ms | 65.3µs | 91.87x | 2.157ms | 0.110ms | 19.60x | 54.51x | no |
| local_op_bgk | fp32 | B=256 | 13.997ms | 71.0µs | 197.22x | 6.002ms | 0.124ms | 48.31x | 112.66x | no |
| local_op_bgk | fp32 | B=1024 | 1.283ms | 84.0µs | 15.27x | 3.815ms | 0.167ms | 22.82x | 7.67x | no |
| local_op_bgk | fp32 | B=4096 | 0.111s | 0.140ms | 791.09x | 0.282s | 0.252ms | 1121.02x | 441.14x | no |
| local_op_bgk | fp32 | B=16384 | 3.795ms | 0.418ms | 9.09x | 0.319s | 0.713ms | 447.13x | 5.32x | no |
| local_op_bgk | fp32 | B=65536 | 0.197s | 1.540ms | 127.60x | 60.106ms | 2.943ms | 20.42x | 66.76x | no |
| local_op_bgk | fp32 | B=262144 | 0.257s | 5.479ms | 46.90x | 0.579s | 13.069ms | 44.30x | 19.66x | no |
| local_op_bgk | fp64 | B=32 | 5.999ms | 88.5µs | 67.79x | 2.220ms | 0.152ms | 14.64x | 39.57x | no |
| local_op_bgk | fp64 | B=256 | 11.998ms | 0.135ms | 88.66x | 12.348ms | 0.177ms | 69.91x | 67.93x | no |
| local_op_bgk | fp64 | B=1024 | 31.980ms | 0.262ms | 122.14x | 0.125s | 0.285ms | 437.77x | 112.38x | no |
| local_op_bgk | fp64 | B=4096 | 0.126s | 0.772ms | 163.24x | 0.325s | 0.786ms | 413.05x | 160.40x | no |
| local_op_bgk | fp64 | B=16384 | 0.142s | 2.948ms | 48.22x | 0.296s | 2.906ms | 101.73x | 48.92x | no |
| local_op_bgk | fp64 | B=65536 | 0.210s | 10.055ms | 20.92x | 0.418s | 9.616ms | 43.50x | 21.88x | no |
| local_op_bgk | fp64 | B=262144 | 0.333s | 39.385ms | 8.45x | 0.863s | 37.007ms | 23.33x | 8.99x | no |
| local_op_bgk_scalar | fp32 | B=32 | 5.998ms | 97.1µs | 61.76x | 0.830ms | 0.113ms | 7.34x | 53.03x | no |
| local_op_bgk_scalar | fp32 | B=256 | 11.997ms | 0.103ms | 115.97x | 0.912ms | 0.116ms | 7.87x | 103.44x | no |
| local_op_bgk_scalar | fp32 | B=1024 | 1.798ms | 0.118ms | 15.27x | 1.131ms | 0.116ms | 9.73x | 15.47x | no |
| local_op_bgk_scalar | fp32 | B=4096 | 0.205s | 0.177ms | 1156.76x | 0.232s | 0.120ms | 1937.56x | 1712.07x | no |
| local_op_bgk_scalar | fp32 | B=16384 | 0.250s | 0.477ms | 523.88x | 0.253s | 0.148ms | 1712.21x | 1691.82x | no |
| local_op_bgk_scalar | fp32 | B=65536 | 0.319s | 1.726ms | 184.51x | 0.428s | 0.325ms | 1315.98x | 979.37x | no |
| local_op_bgk_scalar | fp32 | B=262144 | 0.151s | 6.220ms | 24.22x | 0.391s | 1.427ms | 273.87x | 105.56x | no |
| local_op_bgk_scalar | fp64 | B=32 | 6.974ms | 0.140ms | 49.68x | 0.774ms | 0.170ms | 4.55x | 41.02x | no |
| local_op_bgk_scalar | fp64 | B=256 | 12.989ms | 0.193ms | 67.25x | 0.886ms | 0.167ms | 5.30x | 77.70x | no |
| local_op_bgk_scalar | fp64 | B=1024 | 39.957ms | 0.320ms | 125.03x | 1.223ms | 0.171ms | 7.15x | 233.62x | no |
| local_op_bgk_scalar | fp64 | B=4096 | 5.019ms | 0.862ms | 5.82x | 2.646ms | 0.216ms | 12.26x | 23.25x | no |
| local_op_bgk_scalar | fp64 | B=16384 | 0.250s | 3.187ms | 78.36x | 0.269s | 0.485ms | 554.89x | 514.70x | no |
| local_op_bgk_scalar | fp64 | B=65536 | 0.333s | 10.961ms | 30.37x | 0.395s | 1.624ms | 243.24x | 205.03x | no |
| local_op_bgk_scalar | fp64 | B=262144 | 0.527s | 42.373ms | 12.43x | 0.424s | 4.858ms | 87.38x | 108.45x | no |
| local_op_mrt | fp32 | B=32 | 5.998ms | 66.5µs | 90.18x | 2.262ms | 0.110ms | 20.54x | 54.46x | no |
| local_op_mrt | fp32 | B=256 | 12.009ms | 70.4µs | 170.54x | 6.007ms | 0.125ms | 48.24x | 96.43x | no |
| local_op_mrt | fp32 | B=1024 | 30.002ms | 83.8µs | 358.00x | 0.106s | 0.164ms | 647.46x | 183.12x | no |
| local_op_mrt | fp32 | B=4096 | 0.122s | 0.139ms | 875.43x | 4.995ms | 0.252ms | 19.81x | 483.89x | no |
| local_op_mrt | fp32 | B=16384 | 3.233ms | 0.418ms | 7.74x | 0.199s | 0.714ms | 278.26x | 4.53x | no |
| local_op_mrt | fp32 | B=65536 | 20.635ms | 1.539ms | 13.41x | 56.072ms | 2.940ms | 19.07x | 7.02x | no |
| local_op_mrt | fp32 | B=262144 | 0.252s | 5.224ms | 48.15x | 0.595s | 13.062ms | 45.52x | 19.26x | no |
| local_op_mrt | fp64 | B=32 | 6.003ms | 89.0µs | 67.47x | 2.171ms | 0.152ms | 14.25x | 39.40x | no |
| local_op_mrt | fp64 | B=256 | 11.993ms | 0.138ms | 87.10x | 12.248ms | 0.177ms | 69.28x | 67.84x | no |
| local_op_mrt | fp64 | B=1024 | 31.870ms | 0.262ms | 121.84x | 7.867ms | 0.286ms | 27.53x | 111.52x | no |
| local_op_mrt | fp64 | B=4096 | 0.126s | 0.772ms | 163.12x | 7.302ms | 0.786ms | 9.29x | 160.23x | no |
| local_op_mrt | fp64 | B=16384 | 91.809ms | 2.970ms | 30.91x | 0.303s | 2.904ms | 104.48x | 31.61x | no |
| local_op_mrt | fp64 | B=65536 | 43.840ms | 10.139ms | 4.32x | 0.288s | 9.532ms | 30.24x | 4.60x | no |
| local_op_mrt | fp64 | B=262144 | 0.330s | 39.880ms | 8.26x | 0.891s | 37.280ms | 23.90x | 8.84x | no |
| local_op_mrt_scalar | fp32 | B=32 | 7.992ms | 97.5µs | 81.95x | 0.872ms | 0.114ms | 7.65x | 70.14x | no |
| local_op_mrt_scalar | fp32 | B=256 | 13.248ms | 0.103ms | 128.13x | 0.921ms | 0.116ms | 7.93x | 114.04x | no |
| local_op_mrt_scalar | fp32 | B=1024 | 39.995ms | 0.118ms | 338.25x | 1.142ms | 0.117ms | 9.80x | 343.21x | no |
| local_op_mrt_scalar | fp32 | B=4096 | 2.673ms | 0.178ms | 15.04x | 2.187ms | 0.119ms | 18.34x | 22.42x | no |
| local_op_mrt_scalar | fp32 | B=16384 | 0.250s | 0.474ms | 527.82x | 0.270s | 0.148ms | 1819.41x | 1684.12x | no |
| local_op_mrt_scalar | fp32 | B=65536 | 0.325s | 1.711ms | 189.93x | 0.437s | 0.329ms | 1327.75x | 987.00x | no |
| local_op_mrt_scalar | fp32 | B=262144 | 0.114s | 5.633ms | 20.28x | 31.680ms | 1.275ms | 24.84x | 89.61x | no |
| local_op_mrt_scalar | fp64 | B=32 | 5.994ms | 0.141ms | 42.60x | 0.787ms | 0.154ms | 5.10x | 38.84x | no |
| local_op_mrt_scalar | fp64 | B=256 | 12.016ms | 0.191ms | 62.78x | 0.918ms | 0.167ms | 5.49x | 71.86x | no |
| local_op_mrt_scalar | fp64 | B=1024 | 1.903ms | 0.320ms | 5.95x | 1.238ms | 0.171ms | 7.26x | 11.16x | no |
| local_op_mrt_scalar | fp64 | B=4096 | 9.149ms | 0.861ms | 10.62x | 0.212s | 0.216ms | 982.92x | 42.42x | no |
| local_op_mrt_scalar | fp64 | B=16384 | 0.265s | 3.185ms | 83.20x | 0.257s | 0.492ms | 522.42x | 538.61x | no |
| local_op_mrt_scalar | fp64 | B=65536 | 0.342s | 10.926ms | 31.33x | 0.401s | 1.593ms | 251.74x | 214.86x | no |
| local_op_mrt_scalar | fp64 | B=262144 | 0.515s | 42.459ms | 12.12x | 0.465s | 4.867ms | 95.54x | 105.75x | no |
| rollout | fp32 | N=16(dof=2304) | 39.522ms | 28.276ms | 1.40x | 77.632ms | 15.191ms | 5.11x | 2.60x | no |
| rollout | fp32 | N=32(dof=9216) | 0.734s | 28.391ms | 25.85x | 84.867ms | 14.945ms | 5.68x | 49.11x | no |
| rollout | fp32 | N=64(dof=36864) | 74.050ms | 29.268ms | 2.53x | 0.116s | 15.036ms | 7.72x | 4.92x | no |
| rollout | fp64 | N=16(dof=2304) | 0.257s | 28.327ms | 9.07x | 78.268ms | 15.122ms | 5.18x | 16.99x | no |
| rollout | fp64 | N=32(dof=9216) | 57.947ms | 28.607ms | 2.03x | 87.906ms | 15.332ms | 5.73x | 3.78x | no |
| rollout | fp64 | N=64(dof=36864) | 91.854ms | 28.821ms | 3.19x | 4.211s | 15.321ms | 274.86x | 6.00x | no |
| spectral_scan | fp32 | K=17x17(pts=3468) | 0.172s | 1.485s | 0.12x | 0.172s | 1.456s | 0.12x | 0.12x | YES(GPU更慢) |
| spectral_scan | fp32 | K=33x33(pts=13068) | 0.597s | 5.634s | 0.11x | 0.586s | 5.544s | 0.11x | 0.11x | YES(GPU更慢) |
| spectral_scan | fp64 | K=17x17(pts=3468) | 0.212s | 2.406s | 0.09x | 0.218s | 2.396s | 0.09x | 0.09x | YES(GPU更慢) |
| spectral_scan | fp64 | K=33x33(pts=13068) | 0.751s | 9.115s | 0.08x | 0.762s | 9.050s | 0.08x | 0.08x | YES(GPU更慢) |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：14 组，不合格 0 组
- 加速卡候选择优实测记录（共 140 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op_bgk/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.280ms | 0.1s |  |
| local_op_bgk/fp32/B=32/A1-opt-c | cuda_graph | OK | 63.4µs | 0.0s |  |
| local_op_bgk/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 5.554ms | 0.1s |  |
| local_op_bgk/fp32/B=262144/A1-opt-c | cuda_graph | OK | 6.139ms | 0.0s |  |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.414ms | 0.4s |  |
| local_op_bgk/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.110ms | 0.0s |  |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.137ms | 0.0s |  |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 16.197ms | 0.5s |  |
| local_op_bgk/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 17.244ms | 0.1s |  |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 13.116ms | 0.1s |  |
| local_op_bgk/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.279ms | 2.7s |  |
| local_op_bgk/fp64/B=32/A1-opt-c | cuda_graph | OK | 86.6µs | 0.0s |  |
| local_op_bgk/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 39.748ms | 0.2s |  |
| local_op_bgk/fp64/B=262144/A1-opt-c | cuda_graph | OK | 40.916ms | 0.2s |  |
| local_op_bgk/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.411ms | 0.5s |  |
| local_op_bgk/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.150ms | 0.0s |  |
| local_op_bgk/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.192ms | 0.0s |  |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 36.888ms | 0.5s |  |
| local_op_bgk/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 39.410ms | 0.2s |  |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 60.234ms | 0.3s |  |
| local_op_bgk_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.255ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 57.6µs | 0.0s |  |
| local_op_bgk_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.299ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.529ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.506ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 95.9µs | 0.0s |  |
| local_op_bgk_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 6.173ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 6.842ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.375ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.112ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.042ms | 0.1s |  |
| local_op_bgk_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 1.273ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.244ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 77.4µs | 0.0s |  |
| local_op_bgk_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 2.442ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 2.799ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.437ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.139ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 42.122ms | 0.2s |  |
| local_op_bgk_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 43.537ms | 0.2s |  |
| local_op_bgk_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.375ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.153ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 4.293ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 6.064ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.291ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A1-opt-c | cuda_graph | OK | 63.8µs | 0.0s |  |
| local_op_mrt/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 5.526ms | 0.0s |  |
| local_op_mrt/fp32/B=262144/A1-opt-c | cuda_graph | OK | 6.140ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.418ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.109ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.137ms | 0.0s |  |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 14.997ms | 0.0s |  |
| local_op_mrt/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 17.306ms | 0.1s |  |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 13.066ms | 0.1s |  |
| local_op_mrt/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.284ms | 0.0s |  |
| local_op_mrt/fp64/B=32/A1-opt-c | cuda_graph | OK | 94.1µs | 0.0s |  |
| local_op_mrt/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 39.815ms | 0.0s |  |
| local_op_mrt/fp64/B=262144/A1-opt-c | cuda_graph | OK | 41.152ms | 0.2s |  |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.425ms | 0.0s |  |
| local_op_mrt/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.152ms | 0.0s |  |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.192ms | 0.0s |  |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 37.212ms | 0.0s |  |
| local_op_mrt/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 39.649ms | 0.2s |  |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 60.470ms | 0.3s |  |
| local_op_mrt_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.247ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 57.7µs | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.300ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.527ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.474ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 96.0µs | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 6.105ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 6.776ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.396ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.112ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.430ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 1.275ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.254ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 77.4µs | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 2.139ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 2.798ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.447ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.140ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 42.522ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 43.733ms | 0.2s |  |
| local_op_mrt_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.498ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.154ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 4.277ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 6.059ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 29 条）：
  - cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda: compile(vmap(jacrev(feq))): TorchRuntimeError: RuntimeError when making fake tensor call
- `spectral_scan cpu/fp32 K=17x17(pts=3468) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cpu/fp32 K=17x17(pts=3468) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp64 K=17x17(pts=3468) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp64 K=17x17(pts=3468) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp32 K=17x17(pts=3468) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp32 K=17x17(pts=3468) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cpu/fp32 K=33x33(pts=13068) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cpu/fp32 K=33x33(pts=13068) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp64 K=33x33(pts=13068) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp64 K=33x33(pts=13068) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp32 K=33x33(pts=13068) A1-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only
- `spectral_scan cuda/fp32 K=33x33(pts=13068) A4-orig`: **UNSUPPORTED** — repo von_neumann.lambda_max_grid is NumPy CPU FP64-only

## 4. 一键复现命令
```bash
python scripts/run_c12.py --out results/C12 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144 --scan-grids 17 33
```

```text
TEST_RESULT:
  case: C12
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 802
  rows_ok: 750
  rows_negative: 12
  compile_failures: 29
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 5.410e-10
```
