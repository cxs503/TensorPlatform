# C19 — 一维热力耦合非线性单元与全耦合求解 AD（TensorFEM） (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `67245e91722d`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：658（OK=578, 异常/负面=60）
- FP64 全方法相对解析参考最大误差：`2.049e-12`

## 摘要 / Abstract
本目录记录 `C19` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C19` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c19.py`：`Material(E=1000, α=0.02, c=2, T_ref=10, k=0.1, nonlin=4)`，局部算子 `dt=0.01, h=1/64, q~0.02N(0,1) (seed=42), old=0.9q`；求解器为 8 步制造解全耦合隐式步进（`final=0.1, dt=0.0125`），附制造解误差与离散能量平衡核验。
- `local_op`：单批次 `B` 个 4-DOF 单元 `[u0,u1,θ0,θ1]` 的 4×4 非对称雅可比。`A0` 为原仓 `element_residual`，`A1-orig` 为原仓 `element_jacobian(backend='analytic')`，`A1-opt` 为消除 `_basis` 重复分配与矩阵拼接开销的闭式解析基线，`A2` 为中心差分，`A3-orig` 为原仓 `element_jacobian(backend='ad')`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。
- `local_op_scalar`：因热力耦合完整残差非变分（`K_ut ≠ K_tu^T` 且导热非线性），标量目标取热弹性力学势能 `W_mech(u,θ) = h(½Eε² − βθ̄ε)`（一阶梯度与力学残差及耦合项解析一致）。
- `assembly` 与 `solver`：`size` 为单元数 `nc`（总自由度 `2(nc+1)`，自由自由度 `2(nc-1)`），默认 5 档 `16/32/64/128/256`。原仓 `ThermoelasticLine` 强校验 CPU FP64 与 scipy `spsolve`（CUDA/FP32 如实记 UNSUPPORTED）；设备端求解器复现原仓全耦合 Newton（`max|r[free]| ≤ tol`、`max_iterations=30`、12 步减半线搜索且保持 `T_ref+θ>0`），参考解取原仓 `analytic` 全耦合 CPU FP64 终态。
- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 验收主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | nc=16(dof=34) | — | — | 0.695ms (A1-opt) | 3.317ms | — | 3.217ms (A4-rev) | — (—) | 4.63x | 4.63x | — | — |
| assembly | cpu/fp32 | nc=32(dof=66) | — | — | 0.923ms (A1-opt) | 4.380ms | — | 3.429ms (A4-rev) | — (—) | 3.71x | 3.71x | — | — |
| assembly | cpu/fp32 | nc=64(dof=130) | — | — | 0.966ms (A1-opt) | 4.412ms | — | 3.665ms (A4-rev) | — (—) | 3.79x | 3.79x | — | — |
| assembly | cpu/fp32 | nc=128(dof=258) | — | — | 5.996ms (A1-opt) | 7.929ms | — | 6.998ms (A4-rev) | — (—) | 1.17x | 1.17x | — | — |
| assembly | cpu/fp32 | nc=256(dof=514) | — | — | 5.995ms (A1-opt) | 9.005ms | — | 6.368ms (A4-rev) | — (—) | 1.06x | 1.06x | — | — |
| assembly | cpu/fp64 | nc=16(dof=34) | — | 0.875ms | 0.626ms (A1-opt) | 3.132ms | 3.386ms | 3.296ms (A4-rev) | — (—) | 5.27x | 5.27x | 1.0x | — |
| assembly | cpu/fp64 | nc=32(dof=66) | — | 1.177ms | 0.822ms (A1-opt) | 4.008ms | 3.587ms | 3.456ms (A4-rev) | — (—) | 4.21x | 4.21x | 1.0x | — |
| assembly | cpu/fp64 | nc=64(dof=130) | — | 1.308ms | 0.916ms (A1-opt) | 4.192ms | 3.852ms | 3.612ms (A4-rev) | — (—) | 3.94x | 3.94x | 1.1x | — |
| assembly | cpu/fp64 | nc=128(dof=258) | — | 1.446ms | 6.002ms (A1-opt) | 7.999ms | 3.994ms | 6.562ms (A4-rev) | — (—) | 1.09x | 1.09x | 0.6x | — |
| assembly | cpu/fp64 | nc=256(dof=514) | — | 1.670ms | 5.991ms (A1-opt) | 8.993ms | 4.383ms | 5.999ms (A4-rev) | — (—) | 1.00x | 1.00x | 0.7x | — |
| assembly | cuda/fp32 | nc=16(dof=34) | — | — | 1.235ms (A1-opt-c) | 6.597ms | — | 6.552ms (A4-rev) | 1.342ms (A5) | 1.09x | 0.91x | — | 4.88x |
| assembly | cuda/fp32 | nc=32(dof=66) | — | — | 1.221ms (A1-opt-c) | 6.609ms | — | 4.206ms (A4-rev) | 1.324ms (A5) | 1.08x | 0.92x | — | 3.18x |
| assembly | cuda/fp32 | nc=64(dof=130) | — | — | 1.197ms (A1-opt-c) | 6.515ms | — | 6.580ms (A4-rev) | 1.352ms (A5) | 1.13x | 0.94x | — | 4.87x |
| assembly | cuda/fp32 | nc=128(dof=258) | — | — | 1.225ms (A1-opt-c) | 6.639ms | — | 6.331ms (A4-rev) | 1.333ms (A5) | 1.09x | 0.90x | — | 4.75x |
| assembly | cuda/fp32 | nc=256(dof=514) | — | — | 1.203ms (A1-opt-c) | 6.583ms | — | 7.153ms (A4-rev) | 1.335ms (A5) | 1.11x | 0.90x | — | 5.36x |
| assembly | cuda/fp64 | nc=16(dof=34) | — | — | 1.224ms (A1-opt-c) | 6.588ms | — | 6.624ms (A4-rev) | 1.353ms (A5) | 1.11x | 0.94x | — | 4.89x |
| assembly | cuda/fp64 | nc=32(dof=66) | — | — | 1.203ms (A1-opt-c) | 6.574ms | — | 4.443ms (A4-rev) | 1.332ms (A5) | 1.11x | 0.91x | — | 3.34x |
| assembly | cuda/fp64 | nc=64(dof=130) | — | — | 1.295ms (A1-opt-c) | 6.657ms | — | 6.553ms (A4-rev) | 1.344ms (A5) | 1.04x | 0.92x | — | 4.88x |
| assembly | cuda/fp64 | nc=128(dof=258) | — | — | 1.209ms (A1-opt-c) | 6.559ms | — | 5.302ms (A4-rev) | 1.343ms (A5) | 1.11x | 0.92x | — | 3.95x |
| assembly | cuda/fp64 | nc=256(dof=514) | — | — | 1.230ms (A1-opt-c) | 6.674ms | — | 6.809ms (A4-rev) | 1.770ms (A5) | 1.44x | 1.20x | — | 3.85x |
| local_op | cpu/fp32 | B=32 | 0.368ms | 0.482ms | 0.247ms (A1-opt) | 3.636ms | 60.045ms | 2.758ms (A4-rev) | — (—) | 11.16x | 11.16x | 21.8x | — |
| local_op | cpu/fp32 | B=256 | 0.421ms | 0.547ms | 0.282ms (A1-opt) | 4.129ms | 0.481s | 3.080ms (A4-rev) | — (—) | 10.92x | 10.92x | 156.0x | — |
| local_op | cpu/fp32 | B=1024 | 0.540ms | 0.848ms | 0.357ms (A1-opt) | 5.174ms | 1.957s | 3.965ms (A4-rev) | — (—) | 11.11x | 11.11x | 493.6x | — |
| local_op | cpu/fp32 | B=4096 | 1.004ms | 1.773ms | 0.686ms (A1-opt) | 9.078ms | 7.750s | 63.826ms (A4-fwd) | — (—) | 93.11x | 93.11x | 121.4x | — |
| local_op | cpu/fp32 | B=16384 | 3.003ms | 33.771ms | 1.332ms (A1-opt) | 0.447s | 31.106s | 23.818ms (A4-fwd) | — (—) | 17.88x | 17.88x | 1306.0x | — |
| local_op | cpu/fp32 | B=65536 | 14.322ms | 0.228s | 0.424s (A1-opt) | 43.335ms | 124.991s | 0.547s (A4-rev) | — (—) | 1.29x | 1.29x | 228.3x | — |
| local_op | cpu/fp32 | B=262144 | 7.069ms | 13.350ms | 8.831ms (A1-opt) | 2.471s | 498.255s | 0.423s (A4-rev) | — (—) | 47.88x | 47.88x | 1178.3x | — |
| local_op | cpu/fp64 | B=32 | 0.349ms | 0.437ms | 0.216ms (A1-opt) | 3.604ms | 59.337ms | 2.764ms (A4-rev) | — (—) | 12.79x | 12.79x | 21.5x | — |
| local_op | cpu/fp64 | B=256 | 0.434ms | 0.536ms | 0.238ms (A1-opt) | 4.375ms | 0.469s | 3.262ms (A4-rev) | — (—) | 13.73x | 13.73x | 143.7x | — |
| local_op | cpu/fp64 | B=1024 | 0.706ms | 0.916ms | 0.323ms (A1-opt) | 6.468ms | 1.843s | 4.382ms (A4-rev) | — (—) | 13.58x | 13.58x | 420.7x | — |
| local_op | cpu/fp64 | B=4096 | 1.761ms | 2.162ms | 0.720ms (A1-opt) | 15.048ms | 7.460s | 66.153ms (A4-fwd) | — (—) | 91.82x | 91.82x | 112.8x | — |
| local_op | cpu/fp64 | B=16384 | 41.989ms | 91.001ms | 23.653ms (A1-opt) | 0.434s | 30.386s | 25.950ms (A4-fwd) | — (—) | 1.10x | 1.10x | 1170.9x | — |
| local_op | cpu/fp64 | B=65536 | 0.266s | 0.224s | 13.082ms (A1-opt) | 43.761ms | 120.190s | 0.598s (A4-rev) | — (—) | 45.68x | 45.68x | 201.1x | — |
| local_op | cpu/fp64 | B=262144 | 0.270s | 0.266s | 27.874ms (A1-opt) | 2.122s | 473.572s | 0.567s (A4-rev) | — (—) | 20.32x | 20.32x | 835.9x | — |
| local_op | cuda/fp32 | B=32 | 1.789ms | 1.023ms | 96.0µs (A1-opt-c) | 5.668ms | 0.215s | 5.722ms (A4-rev) | 0.414ms (A5) | 4.31x | 0.71x | 37.6x | 13.84x |
| local_op | cuda/fp32 | B=256 | 0.638ms | 0.675ms | 0.102ms (A1-opt-c) | 5.727ms | 1.578s | 5.560ms (A4-rev) | 0.399ms (A5) | 3.90x | 0.69x | 283.9x | 13.93x |
| local_op | cuda/fp32 | B=1024 | 0.641ms | 0.688ms | 0.104ms (A1-opt-c) | 5.776ms | 5.525s | 6.127ms (A4-rev) | 0.402ms (A5) | 3.87x | 0.67x | 901.7x | 15.23x |
| local_op | cuda/fp32 | B=4096 | 0.644ms | 0.683ms | 0.104ms (A1-opt-c) | 5.875ms | 20.841s | 3.544ms (A4-rev) | 0.400ms (A5) | 3.85x | 0.66x | 5881.0x | 8.86x |
| local_op | cuda/fp32 | B=16384 | 0.647ms | 0.692ms | 0.112ms (A1-opt-c) | 5.779ms | 79.185s | 3.295ms (A4-rev) | 0.412ms (A5) | 3.67x | 0.71x | 24031.1x | 8.01x |
| local_op | cuda/fp32 | B=65536 | 0.653ms | 0.690ms | 0.132ms (A1-opt-c) | 6.010ms | 253.785s | 5.752ms (A4-rev) | 0.425ms (A5) | 3.23x | 0.72x | 44121.2x | 13.54x |
| local_op | cuda/fp32 | B=262144 | 0.647ms | 0.766ms | 0.134ms (A1-opt-c) | 5.916ms | 1978.037s | 5.838ms (A4-rev) | 1.061ms (A5) | 7.94x | 1.62x | 338835.6x | 5.50x |
| local_op | cuda/fp64 | B=32 | 0.844ms | 0.662ms | 0.103ms (A1-opt-c) | 5.800ms | 0.182s | 5.841ms (A4-rev) | 0.402ms (A5) | 3.92x | 0.53x | 31.2x | 14.53x |
| local_op | cuda/fp64 | B=256 | 0.642ms | 0.674ms | 0.113ms (A1-opt-c) | 5.798ms | 1.397s | 5.052ms (A4-rev) | 0.406ms (A5) | 3.58x | 0.69x | 276.6x | 12.43x |
| local_op | cuda/fp64 | B=1024 | 0.647ms | 0.681ms | 0.127ms (A1-opt-c) | 5.717ms | 5.120s | 6.052ms (A4-rev) | 0.429ms (A5) | 3.37x | 0.74x | 846.0x | 14.10x |
| local_op | cuda/fp64 | B=4096 | 0.646ms | 0.684ms | 0.130ms (A1-opt-c) | 5.993ms | 26.773s | 3.604ms (A4-rev) | 0.413ms (A5) | 3.18x | 0.71x | 7427.7x | 8.74x |
| local_op | cuda/fp64 | B=16384 | 0.655ms | 0.714ms | 0.134ms (A1-opt-c) | 5.797ms | 65.081s | 5.958ms (A4-rev) | 0.899ms (A5) | 6.69x | 1.53x | 10924.0x | 6.63x |
| local_op | cuda/fp64 | B=65536 | 0.829ms | 0.823ms | 0.211ms (A1-opt-c) | 6.762ms | 351.937s | 6.112ms (A4-rev) | 2.413ms (A5) | 11.43x | 4.10x | 57585.8x | 2.53x |
| local_op | cuda/fp64 | B=262144 | 2.455ms | 2.036ms | 0.504ms (A1-opt-c) | 20.468ms | 1563.069s | 12.211ms (A4-rev) | 10.179ms (A5) | 20.19x | 12.29x | 128004.5x | 1.20x |
| local_op_scalar | cpu/fp32 | B=32 | 61.3µs | — | 71.8µs (A1g-opt) | — | — | 0.277ms (A4g-rev) | — (—) | 3.86x | 3.86x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 67.8µs | — | 88.1µs (A1g-opt) | — | — | 0.322ms (A4g-rev) | — (—) | 3.65x | 3.65x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 68.6µs | — | 0.102ms (A1g-opt) | — | — | 0.337ms (A4g-rev) | — (—) | 3.32x | 3.32x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 78.1µs | — | 0.153ms (A1g-opt) | — | — | 0.388ms (A4g-rev) | — (—) | 2.53x | 2.53x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.119ms | — | 0.206ms (A1g-opt) | — | — | 0.724ms (A4g-rev) | — (—) | 3.52x | 3.52x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 67.986ms | — | 100.000ms (A1g-opt) | — | — | 0.216s (A4g-rev) | — (—) | 2.16x | 2.16x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 70.992ms | — | 98.953ms (A1g-opt) | — | — | 0.222s (A4g-rev) | — (—) | 2.24x | 2.24x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 50.0µs | — | 57.4µs (A1g-opt) | — | — | 0.284ms (A4g-rev) | — (—) | 4.96x | 4.96x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 59.7µs | — | 76.0µs (A1g-opt) | — | — | 0.299ms (A4g-rev) | — (—) | 3.94x | 3.94x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 61.7µs | — | 0.141ms (A1g-opt) | — | — | 0.328ms (A4g-rev) | — (—) | 2.33x | 2.33x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 75.6µs | — | 0.157ms (A1g-opt) | — | — | 0.431ms (A4g-rev) | — (—) | 2.75x | 2.75x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.176ms | — | 0.291ms (A1g-opt) | — | — | 0.950ms (A4g-rev) | — (—) | 3.26x | 3.26x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 67.988ms | — | 0.101s (A1g-opt) | — | — | 0.216s (A4g-rev) | — (—) | 2.15x | 2.15x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 75.987ms | — | 90.009ms (A1g-opt) | — | — | 7.437ms (A4g-rev) | — (—) | 0.08x | 0.08x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.159ms | — | 61.0µs (A1g-opt-c) | — | — | 1.259ms (A4g-rev) | 79.4µs (A5g-rev) | 1.30x | 0.44x | — | 15.86x |
| local_op_scalar | cuda/fp32 | B=256 | 0.162ms | — | 61.7µs (A1g-opt-c) | — | — | 1.252ms (A4g-rev) | 83.5µs (A5g-rev) | 1.35x | 0.34x | — | 14.99x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.158ms | — | 61.7µs (A1g-opt-c) | — | — | 1.000ms (A4g-rev) | 81.9µs (A5g-rev) | 1.33x | 0.45x | — | 12.21x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.159ms | — | 61.9µs (A1g-opt-c) | — | — | 1.415ms (A4g-rev) | 83.0µs (A5g-rev) | 1.34x | 0.43x | — | 17.05x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.159ms | — | 61.9µs (A1g-opt-c) | — | — | 1.250ms (A4g-rev) | 85.8µs (A5g-rev) | 1.39x | 0.47x | — | 14.57x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.160ms | — | 62.4µs (A1g-opt-c) | — | — | 1.254ms (A4g-rev) | 0.111ms (A5g-rev) | 1.77x | 0.61x | — | 11.34x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.165ms | — | 0.119ms (A1g-opt-c) | — | — | 0.834ms (A4g-rev) | 0.202ms (A5g-rev) | 1.70x | 1.10x | — | 4.12x |
| local_op_scalar | cuda/fp64 | B=32 | 0.163ms | — | 61.0µs (A1g-opt-c) | — | — | 0.881ms (A4g-rev) | 84.9µs (A5g-rev) | 1.39x | 0.47x | — | 10.39x |
| local_op_scalar | cuda/fp64 | B=256 | 0.163ms | — | 61.5µs (A1g-opt-c) | — | — | 1.263ms (A4g-rev) | 91.6µs (A5g-rev) | 1.49x | 0.51x | — | 13.79x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.157ms | — | 60.8µs (A1g-opt-c) | — | — | 1.236ms (A4g-rev) | 96.9µs (A5g-rev) | 1.59x | 0.55x | — | 12.76x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.158ms | — | 61.1µs (A1g-opt-c) | — | — | 1.278ms (A4g-rev) | 99.7µs (A5g-rev) | 1.63x | 0.56x | — | 12.81x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.158ms | — | 61.1µs (A1g-opt-c) | — | — | 1.267ms (A4g-rev) | 0.108ms (A5g-rev) | 1.77x | 0.59x | — | 11.72x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.187ms | — | 91.6µs (A1g-opt-c) | — | — | 1.333ms (A4g-rev) | 0.150ms (A5g-rev) | 1.63x | 0.81x | — | 8.91x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.168ms | — | 0.220ms (A1g-opt-c) | — | — | 1.021ms (A4g-rev) | 0.449ms (A5g-rev) | 2.04x | 1.69x | — | 2.27x |
| solver | cpu/fp32 | nc=16(dof=34) | — | — | 14.983ms (A1-opt) | 36.364ms | — | 34.811ms (A4-rev) | — (—) | 2.32x | 2.32x | — | — |
| solver | cpu/fp32 | nc=32(dof=66) | — | — | 0.102s (A1-opt) | 0.151s | — | 82.583ms (A4-rev) | — (—) | 0.81x | 0.81x | — | — |
| solver | cpu/fp32 | nc=64(dof=130) | — | — | 0.104s (A1-opt) | 0.161s | — | 0.120s (A4-fwd) | — (—) | 1.15x | 1.15x | — | — |
| solver | cpu/fp32 | nc=128(dof=258) | — | — | 63.331ms (A1-opt) | 82.991ms | — | 0.111s (A4-rev) | — (—) | 1.76x | 1.76x | — | — |
| solver | cpu/fp32 | nc=256(dof=514) | — | — | 0.787s (A1-opt) | 0.718s | — | 0.730s (A4-rev) | — (—) | 0.93x | 0.93x | — | — |
| solver | cpu/fp64 | nc=16(dof=34) | — | 44.974ms | 25.301ms (A1-opt) | 66.200ms | 76.778ms | 64.146ms (A4-rev) | — (—) | 2.54x | 2.54x | 1.2x | — |
| solver | cpu/fp64 | nc=32(dof=66) | — | 47.478ms | 0.215s (A1-opt) | 0.299s | 86.434ms | 95.286ms (A4-rev) | — (—) | 0.44x | 0.44x | 0.9x | — |
| solver | cpu/fp64 | nc=64(dof=130) | — | 50.987ms | 0.206s (A1-opt) | 0.320s | 92.256ms | 98.861ms (A4-rev) | — (—) | 0.48x | 0.48x | 0.9x | — |
| solver | cpu/fp64 | nc=128(dof=258) | — | 58.455ms | 0.636s (A1-opt) | 0.798s | 0.102s | 0.529s (A4-rev) | — (—) | 0.83x | 0.83x | 0.2x | — |
| solver | cpu/fp64 | nc=256(dof=514) | — | 63.232ms | 0.848s (A1-opt) | 1.023s | 0.106s | 1.139s (A4-rev) | — (—) | 1.34x | 1.34x | 0.1x | — |
| solver | cuda/fp32 | nc=16(dof=34) | — | — | 25.759ms (A1-opt-c) | 71.949ms | — | 85.721ms (A4-rev) | 26.908ms (A5) | 1.04x | 0.95x | — | 3.19x |
| solver | cuda/fp32 | nc=32(dof=66) | — | — | 26.572ms (A1-opt-c) | 71.116ms | — | 83.353ms (A4-rev) | 28.195ms (A5) | 1.06x | 0.99x | — | 2.96x |
| solver | cuda/fp32 | nc=64(dof=130) | — | — | 27.142ms (A1-opt-c) | 69.330ms | — | 86.822ms (A4-rev) | 28.037ms (A5) | 1.03x | 0.97x | — | 3.10x |
| solver | cuda/fp32 | nc=128(dof=258) | — | — | 29.149ms (A1-opt-c) | 73.852ms | — | 81.792ms (A4-rev) | 29.957ms (A5) | 1.03x | 0.97x | — | 2.73x |
| solver | cuda/fp32 | nc=256(dof=514) | — | — | 36.021ms (A1-opt-c) | 78.136ms | — | 90.041ms (A4-rev) | 36.770ms (A5) | 1.02x | 0.96x | — | 2.45x |
| solver | cuda/fp64 | nc=16(dof=34) | — | — | 45.386ms (A1-opt-c) | 0.129s | — | 0.154s (A4-rev) | 48.969ms (A5) | 1.08x | 0.98x | — | 3.14x |
| solver | cuda/fp64 | nc=32(dof=66) | — | — | 45.654ms (A1-opt-c) | 0.132s | — | 96.465ms (A4-rev) | 49.214ms (A5) | 1.08x | 0.99x | — | 1.96x |
| solver | cuda/fp64 | nc=64(dof=130) | — | — | 49.170ms (A1-opt-c) | 0.137s | — | 0.120s (A4-rev) | 51.815ms (A5) | 1.05x | 0.94x | — | 2.32x |
| solver | cuda/fp64 | nc=128(dof=258) | — | — | 61.614ms (A1-opt-c) | 0.148s | — | 0.168s (A4-rev) | 60.203ms (A5) | 0.98x | 0.95x | — | 2.79x |
| solver | cuda/fp64 | nc=256(dof=514) | — | — | 88.517ms (A1-opt) | 0.183s | — | 0.146s (A4-rev) | 86.080ms (A5) | 0.97x | 0.97x | — | 1.69x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 61.3µs | 0.277ms | 4.52x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 67.8µs | 0.322ms | 4.74x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 68.6µs | 0.337ms | 4.91x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 78.1µs | 0.388ms | 4.96x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.119ms | 0.724ms | 6.07x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 67.986ms | 0.216s | 3.18x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 70.992ms | 0.222s | 3.13x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 50.0µs | 0.284ms | 5.69x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 59.7µs | 0.299ms | 5.02x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 61.7µs | 0.328ms | 5.31x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 75.6µs | 0.431ms | 5.70x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.176ms | 0.950ms | 5.38x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 67.988ms | 0.216s | 3.18x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 75.987ms | 7.437ms | 0.10x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.159ms | 1.259ms | 7.94x | 61.1µs | 79.4µs | 1.30x |
| local_op_scalar | cuda/fp32 | B=256 | 0.162ms | 1.252ms | 7.72x | 62.7µs | 83.5µs | 1.33x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.158ms | 1.000ms | 6.31x | 61.0µs | 81.9µs | 1.34x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.159ms | 1.415ms | 8.93x | 60.6µs | 83.0µs | 1.37x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.159ms | 1.250ms | 7.87x | 66.5µs | 85.8µs | 1.29x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.160ms | 1.254ms | 7.86x | 61.0µs | 0.111ms | 1.81x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.165ms | 0.834ms | 5.06x | 85.1µs | 0.202ms | 2.38x |
| local_op_scalar | cuda/fp64 | B=32 | 0.163ms | 0.881ms | 5.42x | 62.1µs | 84.9µs | 1.37x |
| local_op_scalar | cuda/fp64 | B=256 | 0.163ms | 1.263ms | 7.73x | 60.8µs | 91.6µs | 1.51x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.157ms | 1.236ms | 7.89x | 61.2µs | 96.9µs | 1.58x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.158ms | 1.278ms | 8.06x | 61.4µs | 99.7µs | 1.62x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.158ms | 1.267ms | 8.01x | 66.6µs | 0.108ms | 1.62x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.187ms | 1.333ms | 7.13x | 91.2µs | 0.150ms | 1.64x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.168ms | 1.021ms | 6.06x | 0.131ms | 0.449ms | 3.42x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | nc=16(dof=34) | 0.695ms | 1.235ms | 0.56x | 3.217ms | 1.342ms | 2.40x | 0.52x | YES(GPU更慢) |
| assembly | fp32 | nc=32(dof=66) | 0.923ms | 1.221ms | 0.76x | 3.429ms | 1.324ms | 2.59x | 0.70x | YES(GPU更慢) |
| assembly | fp32 | nc=64(dof=130) | 0.966ms | 1.197ms | 0.81x | 3.665ms | 1.352ms | 2.71x | 0.71x | YES(GPU更慢) |
| assembly | fp32 | nc=128(dof=258) | 5.996ms | 1.225ms | 4.89x | 6.998ms | 1.333ms | 5.25x | 4.50x | no |
| assembly | fp32 | nc=256(dof=514) | 5.995ms | 1.203ms | 4.98x | 6.368ms | 1.335ms | 4.77x | 4.49x | no |
| assembly | fp64 | nc=16(dof=34) | 0.626ms | 1.224ms | 0.51x | 3.296ms | 1.353ms | 2.44x | 0.46x | YES(GPU更慢) |
| assembly | fp64 | nc=32(dof=66) | 0.822ms | 1.203ms | 0.68x | 3.456ms | 1.332ms | 2.59x | 0.62x | YES(GPU更慢) |
| assembly | fp64 | nc=64(dof=130) | 0.916ms | 1.295ms | 0.71x | 3.612ms | 1.344ms | 2.69x | 0.68x | YES(GPU更慢) |
| assembly | fp64 | nc=128(dof=258) | 6.002ms | 1.209ms | 4.97x | 6.562ms | 1.343ms | 4.89x | 4.47x | no |
| assembly | fp64 | nc=256(dof=514) | 5.991ms | 1.230ms | 4.87x | 5.999ms | 1.770ms | 3.39x | 3.39x | no |
| local_op | fp32 | B=32 | 0.247ms | 96.0µs | 2.58x | 2.758ms | 0.414ms | 6.67x | 0.60x | YES(GPU更慢) |
| local_op | fp32 | B=256 | 0.282ms | 0.102ms | 2.76x | 3.080ms | 0.399ms | 7.72x | 0.71x | YES(GPU更慢) |
| local_op | fp32 | B=1024 | 0.357ms | 0.104ms | 3.43x | 3.965ms | 0.402ms | 9.86x | 0.89x | YES(GPU更慢) |
| local_op | fp32 | B=4096 | 0.686ms | 0.104ms | 6.61x | 63.826ms | 0.400ms | 159.61x | 1.71x | no |
| local_op | fp32 | B=16384 | 1.332ms | 0.112ms | 11.87x | 23.818ms | 0.412ms | 57.87x | 3.24x | no |
| local_op | fp32 | B=65536 | 0.424s | 0.132ms | 3221.65x | 0.547s | 0.425ms | 1288.52x | 997.78x | no |
| local_op | fp32 | B=262144 | 8.831ms | 0.134ms | 66.14x | 0.423s | 1.061ms | 398.71x | 8.33x | no |
| local_op | fp64 | B=32 | 0.216ms | 0.103ms | 2.11x | 2.764ms | 0.402ms | 6.87x | 0.54x | YES(GPU更慢) |
| local_op | fp64 | B=256 | 0.238ms | 0.113ms | 2.09x | 3.262ms | 0.406ms | 8.03x | 0.58x | YES(GPU更慢) |
| local_op | fp64 | B=1024 | 0.323ms | 0.127ms | 2.54x | 4.382ms | 0.429ms | 10.21x | 0.75x | YES(GPU更慢) |
| local_op | fp64 | B=4096 | 0.720ms | 0.130ms | 5.55x | 66.153ms | 0.413ms | 160.33x | 1.75x | no |
| local_op | fp64 | B=16384 | 23.653ms | 0.134ms | 176.12x | 25.950ms | 0.899ms | 28.87x | 26.32x | no |
| local_op | fp64 | B=65536 | 13.082ms | 0.211ms | 61.95x | 0.598s | 2.413ms | 247.63x | 5.42x | no |
| local_op | fp64 | B=262144 | 27.874ms | 0.504ms | 55.29x | 0.567s | 10.179ms | 55.65x | 2.74x | no |
| local_op_scalar | fp32 | B=32 | 71.8µs | 61.0µs | 1.18x | 0.277ms | 79.4µs | 3.49x | 0.90x | YES(GPU更慢) |
| local_op_scalar | fp32 | B=256 | 88.1µs | 61.7µs | 1.43x | 0.322ms | 83.5µs | 3.85x | 1.06x | no |
| local_op_scalar | fp32 | B=1024 | 0.102ms | 61.7µs | 1.65x | 0.337ms | 81.9µs | 4.12x | 1.24x | no |
| local_op_scalar | fp32 | B=4096 | 0.153ms | 61.9µs | 2.48x | 0.388ms | 83.0µs | 4.67x | 1.84x | no |
| local_op_scalar | fp32 | B=16384 | 0.206ms | 61.9µs | 3.32x | 0.724ms | 85.8µs | 8.44x | 2.40x | no |
| local_op_scalar | fp32 | B=65536 | 100.000ms | 62.4µs | 1602.08x | 0.216s | 0.111ms | 1952.48x | 904.20x | no |
| local_op_scalar | fp32 | B=262144 | 98.953ms | 0.119ms | 831.01x | 0.222s | 0.202ms | 1096.42x | 488.70x | no |
| local_op_scalar | fp64 | B=32 | 57.4µs | 61.0µs | 0.94x | 0.284ms | 84.9µs | 3.35x | 0.68x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=256 | 76.0µs | 61.5µs | 1.24x | 0.299ms | 91.6µs | 3.27x | 0.83x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=1024 | 0.141ms | 60.8µs | 2.32x | 0.328ms | 96.9µs | 3.38x | 1.45x | no |
| local_op_scalar | fp64 | B=4096 | 0.157ms | 61.1µs | 2.57x | 0.431ms | 99.7µs | 4.33x | 1.57x | no |
| local_op_scalar | fp64 | B=16384 | 0.291ms | 61.1µs | 4.76x | 0.950ms | 0.108ms | 8.78x | 2.69x | no |
| local_op_scalar | fp64 | B=65536 | 0.101s | 91.6µs | 1098.63x | 0.216s | 0.150ms | 1443.74x | 672.57x | no |
| local_op_scalar | fp64 | B=262144 | 90.009ms | 0.220ms | 409.06x | 7.437ms | 0.449ms | 16.57x | 200.59x | no |
| solver | fp32 | nc=16(dof=34) | 14.983ms | 25.759ms | 0.58x | 34.811ms | 26.908ms | 1.29x | 0.56x | YES(GPU更慢) |
| solver | fp32 | nc=32(dof=66) | 0.102s | 26.572ms | 3.84x | 82.583ms | 28.195ms | 2.93x | 3.62x | no |
| solver | fp32 | nc=64(dof=130) | 0.104s | 27.142ms | 3.84x | 0.120s | 28.037ms | 4.28x | 3.71x | no |
| solver | fp32 | nc=128(dof=258) | 63.331ms | 29.149ms | 2.17x | 0.111s | 29.957ms | 3.72x | 2.11x | no |
| solver | fp32 | nc=256(dof=514) | 0.787s | 36.021ms | 21.86x | 0.730s | 36.770ms | 19.85x | 21.41x | no |
| solver | fp64 | nc=16(dof=34) | 25.301ms | 45.386ms | 0.56x | 64.146ms | 48.969ms | 1.31x | 0.52x | YES(GPU更慢) |
| solver | fp64 | nc=32(dof=66) | 0.215s | 45.654ms | 4.72x | 95.286ms | 49.214ms | 1.94x | 4.38x | no |
| solver | fp64 | nc=64(dof=130) | 0.206s | 49.170ms | 4.19x | 98.861ms | 51.815ms | 1.91x | 3.98x | no |
| solver | fp64 | nc=128(dof=258) | 0.636s | 61.614ms | 10.33x | 0.529s | 60.203ms | 8.78x | 10.57x | no |
| solver | fp64 | nc=256(dof=514) | 0.848s | 88.517ms | 9.58x | 1.139s | 86.080ms | 13.23x | 9.85x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.113ms | 1.4s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 93.9µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.121ms | 1.6s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.422ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.522ms | 1.0s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.023ms | 2.7s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.106ms | 8.5s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.102ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.566ms | 1.9s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.800ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.371ms | 1.1s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 8.996ms | 2.7s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 83.5µs | 0.3s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 53.0µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.117ms | 1.3s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 83.8µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.117ms | 0.4s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 53.4µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.108ms | 0.6s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.114ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.896ms | 0.7s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 77.9µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.955ms | 0.8s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.203ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 81.6µs | 0.5s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 55.6µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.118ms | 1.5s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.158ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.100ms | 0.4s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 57.9µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.298ms | 0.6s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.219ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.504ms | 0.7s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 83.5µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.960ms | 0.9s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.448ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 43 条）：
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
- `assembly cpu/fp32 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cpu/fp32 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cpu/fp32 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cpu/fp32 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp64 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp64 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp64 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp64 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp32 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp32 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp32 nc=16(dof=34) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp32 nc=16(dof=34) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cpu/fp32 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cpu/fp32 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cpu/fp32 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cpu/fp32 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp64 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp64 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp64 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp64 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp32 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp32 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp32 nc=32(dof=66) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp32 nc=32(dof=66) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cpu/fp32 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cpu/fp32 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cpu/fp32 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cpu/fp32 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp64 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp64 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp64 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp64 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cuda/fp32 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cuda/fp32 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cuda/fp32 nc=64(dof=130) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cuda/fp32 nc=64(dof=130) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- `assembly cpu/fp32 nc=128(dof=258) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64
- `assembly cpu/fp32 nc=128(dof=258) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64
- `solver cpu/fp32 nc=128(dof=258) A1-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64
- `solver cpu/fp32 nc=128(dof=258) A3-orig`: **UNSUPPORTED** — ValueError: repo ThermoelasticLine.step(ad) requires CPU float64
- （其余 20 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c19.py --out results/C19 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C19
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 658
  rows_ok: 578
  rows_negative: 60
  compile_failures: 43
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.049e-12
```
