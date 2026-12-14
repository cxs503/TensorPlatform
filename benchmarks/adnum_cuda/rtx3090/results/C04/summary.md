# C04 — J2 平面应力弹塑性回映映射一致切线 AD（TensorFEM） (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `7d401fb3b42e`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：728（OK=626, 异常/负面=62）
- FP64 全方法相对解析参考最大误差：`5.488e-07`

## 摘要 / Abstract
本目录记录 `C04` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C04` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c04.py`：`J2PlaneStressMaterial(E=210000, ν=0.3, σ_y=250, H=2000)`，局部算子考察塑性主导（`scale=0.008`）与纯弹性（`scale=0.0001`）两档；求解器为 10 步单轴加载-卸载（`peak=0.012`）并对照闭式解析解。
- `local_op` 与 `local_op_elastic`：单批次 `B` 个高斯点的 3D 径向回映映射 Voigt 6×6 一致切线（与原仓 `j2_ad_tangent` 微分同一算子；`eps_zz` 预收敛至平面应力状态，塑性档将极少数落在屈服面 `|σ_eq-σ_y|<30 MPa` 折点邻域的样本推离折点，避免中心差分跨折点误报）。`A0` 为 Voigt 3D 径向回映应力，`A1-orig` 为原仓 `_return_3d + _tangent_3d`（含 `torch.nonzero` 索引），`A1-opt` 为无分支 `torch.where` 融合 Voigt 6×6 闭式切线（无主机同步、无 3×3 拆装），`A3-orig` 为原仓 `j2_ad_tangent`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。
- `assembly` 与 `solver`：`size` 为 Q4 单元数 `E=n²`（自由度 `2(n+1)²`，高斯点 `4n²`），默认 5 档 `n ∈ {1, 2, 4, 8, 16}`（前 3 档与示例一致）。原仓 `gauss_response`/`solve_step` 本身纯 PyTorch 设备无关，仅 `solve_step` 默认 `fext=None` 漏传 `device=u.device`，薄适配器在 CUDA 显式传入设备端零 `fext`；设备端 `A1-opt/A2/A4/A5` 复现原仓完全相同的平面应力内层 Newton（`max_iter=40`）、Schur 凝聚、全局 Newton 判据（`max|r[free]|/scale ≤ tol`、`max_iter=40`、6 步减半线搜索），参考解取原仓 `analytic` CPU FP64 终态 `(u, α)`。
- FP32 组：平面应力内层容差与全局 Newton 容差放宽为 `1e-4`（不替代 FP64 主线）；原仓 `gauss_response` 内部 `plane_stress_return` 硬编码默认 `tol=1e-11*σ_y`，在 FP32 下不可达故会跑满 40 步内迭代；另 PyTorch 2.11 `jacfwd` 在 FP32 输入下会将 `torch.where` 切线提升为 FP64，设备端适配器将其显式转回目标 `dtype`。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | n=1(E=1,dof=8) | — | 38.339ms | 3.524ms (A1-opt) | — | 0.135s | 10.575ms (A4-rev) | — (—) | 3.00x | 3.00x | 12.8x | — |
| assembly | cpu/fp32 | n=2(E=4,dof=18) | — | 41.497ms | 3.766ms (A1-opt) | — | 0.142s | 11.220ms (A4-rev) | — (—) | 2.98x | 2.98x | 12.7x | — |
| assembly | cpu/fp32 | n=4(E=16,dof=50) | — | 42.636ms | 3.881ms (A1-opt) | — | 0.143s | 11.325ms (A4-rev) | — (—) | 2.92x | 2.92x | 12.7x | — |
| assembly | cpu/fp32 | n=8(E=64,dof=162) | — | 58.697ms | 5.517ms (A1-opt) | — | 0.828s | 64.992ms (A4-rev) | — (—) | 11.78x | 11.78x | 12.7x | — |
| assembly | cpu/fp64 | n=1(E=1,dof=8) | — | 4.995ms | 4.805ms (A1-opt) | 21.061ms | 16.729ms | 16.134ms (A4-rev) | — (—) | 3.36x | 3.36x | 1.0x | — |
| assembly | cpu/fp64 | n=2(E=4,dof=18) | — | 5.432ms | 5.066ms (A1-opt) | 21.794ms | 17.467ms | 16.981ms (A4-rev) | — (—) | 3.35x | 3.35x | 1.0x | — |
| assembly | cpu/fp64 | n=4(E=16,dof=50) | — | 5.618ms | 5.197ms (A1-opt) | 22.524ms | 18.215ms | 17.369ms (A4-rev) | — (—) | 3.34x | 3.34x | 1.0x | — |
| assembly | cpu/fp64 | n=8(E=64,dof=162) | — | 19.982ms | 77.987ms (A1-opt) | 0.404s | 0.119s | 86.019ms (A4-rev) | — (—) | 1.10x | 1.10x | 1.4x | — |
| assembly | cuda/fp32 | n=1(E=1,dof=8) | — | 76.476ms | 5.428ms (A1-opt-c) | — | 0.379s | 24.668ms (A4-rev) | 5.105ms (A5) | 0.94x | 0.68x | 15.4x | 4.83x |
| assembly | cuda/fp32 | n=2(E=4,dof=18) | — | 76.240ms | 5.539ms (A1-opt-c) | — | 0.407s | 25.007ms (A4-rev) | 5.128ms (A5) | 0.93x | 0.67x | 16.3x | 4.88x |
| assembly | cuda/fp32 | n=4(E=16,dof=50) | — | 74.770ms | 5.360ms (A1-opt-c) | — | 0.391s | 37.134ms (A4-rev) | 5.116ms (A5) | 0.95x | 0.71x | 10.5x | 7.26x |
| assembly | cuda/fp32 | n=8(E=64,dof=162) | — | 76.737ms | 5.487ms (A1-opt-c) | — | 0.495s | 37.750ms (A4-fwd) | 5.094ms (A5) | 0.93x | 0.68x | 13.1x | 7.41x |
| assembly | cuda/fp64 | n=1(E=1,dof=8) | — | 10.443ms | 8.127ms (A1-opt-c) | 52.633ms | 60.717ms | 59.569ms (A4-fwd) | 7.603ms (A5) | 0.94x | 0.51x | 1.0x | 7.83x |
| assembly | cuda/fp64 | n=2(E=4,dof=18) | — | 11.063ms | 8.346ms (A1-opt-c) | 53.308ms | 55.978ms | 48.893ms (A4-rev) | 7.571ms (A5) | 0.91x | 0.66x | 1.1x | 6.46x |
| assembly | cuda/fp64 | n=4(E=16,dof=50) | — | 10.663ms | 7.868ms (A1-opt-c) | 51.684ms | 63.041ms | 37.207ms (A4-rev) | 7.708ms (A5) | 0.98x | 0.70x | 1.7x | 4.83x |
| assembly | cuda/fp64 | n=8(E=64,dof=162) | — | 10.899ms | 7.881ms (A1-opt-c) | 54.475ms | 50.342ms | 57.097ms (A4-rev) | 7.380ms (A5) | 0.94x | 0.66x | 0.9x | 7.74x |
| local_op | cpu/fp32 | B=32 | 0.454ms | 1.156ms | 0.540ms (A1-opt) | 4.926ms | 63.987ms | 2.827ms (A4-rev) | — (—) | 5.24x | 5.24x | 22.6x | — |
| local_op | cpu/fp32 | B=256 | 6.006ms | 24.001ms | 6.004ms (A1-opt) | — | 0.561s | 6.008ms (A4-rev) | — (—) | 1.00x | 1.00x | 93.4x | — |
| local_op | cpu/fp32 | B=1024 | 5.995ms | 88.244ms | 17.997ms (A1-opt) | — | 2.125s | 25.077ms (A4-fwd) | — (—) | 1.39x | 1.39x | 84.8x | — |
| local_op | cpu/fp32 | B=4096 | 5.983ms | 0.276s | 35.839ms (A1-opt) | — | 8.331s | 6.426ms (A4-rev) | — (—) | 0.18x | 0.18x | 1296.5x | — |
| local_op | cpu/fp32 | B=16384 | 11.984ms | 0.158s | 3.240ms (A1-opt) | — | 34.094s | 0.611s (A4-rev) | — (—) | 188.70x | 188.70x | 55.8x | — |
| local_op | cpu/fp32 | B=65536 | 11.384ms | 0.508s | 0.540s (A1-opt) | — | 134.538s | 0.967s (A4-rev) | — (—) | 1.79x | 1.79x | 139.1x | — |
| local_op | cpu/fp32 | B=262144 | 0.392s | 0.835s | 0.501s (A1-opt) | — | 541.783s | 1.113s (A4-rev) | — (—) | 2.22x | 2.22x | 486.8x | — |
| local_op | cpu/fp64 | B=32 | 0.258ms | 0.980ms | 0.464ms (A1-opt) | 3.642ms | 60.965ms | 2.756ms (A4-rev) | — (—) | 5.94x | 5.94x | 22.1x | — |
| local_op | cpu/fp64 | B=256 | 6.003ms | 27.808ms | 6.986ms (A1-opt) | 73.016ms | 0.495s | 6.030ms (A4-rev) | — (—) | 0.86x | 0.86x | 82.2x | — |
| local_op | cpu/fp64 | B=1024 | 6.045ms | 90.008ms | 0.977ms (A1-opt) | — | 1.987s | 21.893ms (A4-fwd) | — (—) | 22.40x | 22.40x | 90.8x | — |
| local_op | cpu/fp64 | B=4096 | 5.995ms | 0.283s | 36.899ms (A1-opt) | — | 7.901s | 27.958ms (A4-fwd) | — (—) | 0.76x | 0.76x | 282.6x | — |
| local_op | cpu/fp64 | B=16384 | 11.994ms | 16.617ms | 4.864ms (A1-opt) | — | 32.012s | 0.622s (A4-fwd) | — (—) | 127.87x | 127.87x | 51.5x | — |
| local_op | cpu/fp64 | B=65536 | 3.943ms | 46.963ms | 16.719ms (A1-opt) | — | 127.512s | 47.486ms (A4-fwd) | — (—) | 2.84x | 2.84x | 2685.3x | — |
| local_op | cpu/fp64 | B=262144 | 13.944ms | 0.929s | 0.588s (A1-opt) | — | 506.544s | 1.050s (A4-fwd) | — (—) | 1.79x | 1.79x | 482.3x | — |
| local_op | cuda/fp32 | B=32 | 0.706ms | 1.982ms | 0.133ms (A1-opt-c) | 9.142ms | 0.261s | 6.402ms (A4-rev) | 0.222ms (A5) | 1.67x | 0.20x | 40.8x | 28.78x |
| local_op | cuda/fp32 | B=256 | 0.695ms | 1.969ms | 0.144ms (A1-opt-c) | — | 2.036s | 8.913ms (A4-rev) | 0.220ms (A5) | 1.52x | 0.20x | 228.4x | 40.48x |
| local_op | cuda/fp32 | B=1024 | 0.694ms | 1.971ms | 0.141ms (A1-opt-c) | — | 5.131s | 5.400ms (A4-rev) | 0.247ms (A5) | 1.75x | 0.23x | 950.1x | 21.84x |
| local_op | cuda/fp32 | B=4096 | 0.697ms | 1.971ms | 0.143ms (A1-opt-c) | — | 22.722s | 8.532ms (A4-rev) | 0.222ms (A5) | 1.55x | 0.20x | 2663.1x | 38.46x |
| local_op | cuda/fp32 | B=16384 | 0.701ms | 1.987ms | 0.156ms (A1-opt-c) | — | 81.605s | 6.178ms (A4-rev) | 0.226ms (A5) | 1.44x | 0.21x | 13209.8x | 27.35x |
| local_op | cuda/fp32 | B=65536 | 0.702ms | 2.044ms | 0.250ms (A1-opt-c) | — | 533.260s | 4.847ms (A4-rev) | 0.222ms (A5) | 0.89x | 0.19x | 110011.1x | 21.84x |
| local_op | cuda/fp32 | B=262144 | 0.716ms | 2.785ms | 0.591ms (A1-opt-c) | — | 2595.295s | 9.723ms (A4-rev) | 0.456ms (A5) | 0.77x | 0.35x | 266910.6x | 21.33x |
| local_op | cuda/fp64 | B=32 | 0.703ms | 1.946ms | 0.142ms (A1-opt-c) | 8.985ms | 0.162s | 9.267ms (A4-rev) | 0.227ms (A5) | 1.61x | 0.21x | 17.4x | 40.80x |
| local_op | cuda/fp64 | B=256 | 0.696ms | 1.960ms | 0.160ms (A1-opt-c) | 9.199ms | 2.064s | 8.713ms (A4-rev) | 0.228ms (A5) | 1.43x | 0.21x | 236.9x | 38.14x |
| local_op | cuda/fp64 | B=1024 | 0.695ms | 1.968ms | 0.173ms (A1-opt-c) | — | 10.085s | 5.245ms (A4-rev) | 0.217ms (A5) | 1.25x | 0.20x | 1922.8x | 24.22x |
| local_op | cuda/fp64 | B=4096 | 0.706ms | 1.974ms | 0.174ms (A1-opt-c) | — | 26.593s | 8.965ms (A4-rev) | 0.222ms (A5) | 1.28x | 0.20x | 2966.4x | 40.41x |
| local_op | cuda/fp64 | B=16384 | 0.697ms | 1.968ms | 0.208ms (A1-opt-c) | — | 114.512s | 8.795ms (A4-rev) | 0.239ms (A5) | 1.15x | 0.22x | 13020.8x | 36.76x |
| local_op | cuda/fp64 | B=65536 | 0.704ms | 2.140ms | 0.392ms (A1-opt-c) | — | 432.608s | 9.686ms (A4-rev) | 0.469ms (A5) | 1.19x | 0.32x | 44661.5x | 20.67x |
| local_op | cuda/fp64 | B=262144 | 0.759ms | 4.453ms | 1.183ms (A1-opt-c) | — | 2481.866s | 11.223ms (A4-fwd) | 1.272ms (A5) | 1.07x | 0.79x | 221149.3x | 8.82x |
| local_op_elastic | cpu/fp32 | B=32 | 0.314ms | 0.741ms | 0.546ms (A1-opt) | — | 65.360ms | 2.878ms (A4-rev) | — (—) | 5.27x | 5.27x | 22.7x | — |
| local_op_elastic | cpu/fp32 | B=256 | 5.995ms | 11.993ms | 5.997ms (A1-opt) | — | 0.535s | 6.845ms (A4-rev) | — (—) | 1.14x | 1.14x | 78.2x | — |
| local_op_elastic | cpu/fp32 | B=1024 | 0.474ms | 18.012ms | 18.068ms (A1-opt) | — | 2.083s | 28.014ms (A4-fwd) | — (—) | 1.55x | 1.55x | 74.4x | — |
| local_op_elastic | cpu/fp32 | B=4096 | 6.986ms | 0.145s | 30.983ms (A1-opt) | — | 8.620s | 31.080ms (A4-fwd) | — (—) | 1.00x | 1.00x | 277.3x | — |
| local_op_elastic | cpu/fp32 | B=16384 | 12.018ms | 0.194s | 3.081ms (A1-opt) | — | 33.370s | 22.806ms (A4-rev) | — (—) | 7.40x | 7.40x | 1463.2x | — |
| local_op_elastic | cpu/fp32 | B=65536 | 2.459ms | 8.629ms | 44.973ms (A1-opt) | — | 133.735s | 40.097ms (A4-fwd) | — (—) | 0.89x | 0.89x | 3335.3x | — |
| local_op_elastic | cpu/fp32 | B=262144 | 0.369s | 0.610s | 0.544s (A1-opt) | — | 536.433s | 0.443s (A4-rev) | — (—) | 0.81x | 0.81x | 1211.6x | — |
| local_op_elastic | cpu/fp64 | B=32 | 0.257ms | 0.871ms | 0.686ms (A1-opt) | 3.834ms | 61.907ms | 2.790ms (A4-rev) | — (—) | 4.06x | 4.06x | 22.2x | — |
| local_op_elastic | cpu/fp64 | B=256 | 6.001ms | 11.989ms | 6.692ms (A1-opt) | 78.045ms | 0.503s | 6.005ms (A4-rev) | — (—) | 0.90x | 0.90x | 83.7x | — |
| local_op_elastic | cpu/fp64 | B=1024 | 6.981ms | 19.990ms | 20.730ms (A1-opt) | 6.782ms | 1.984s | 4.336ms (A4-rev) | — (—) | 0.21x | 0.21x | 457.6x | — |
| local_op_elastic | cpu/fp64 | B=4096 | 4.159ms | 0.150s | 32.006ms (A1-opt) | 79.359ms | 8.131s | 7.879ms (A4-rev) | — (—) | 0.25x | 0.25x | 1032.0x | — |
| local_op_elastic | cpu/fp64 | B=16384 | 13.031ms | 0.199s | 36.887ms (A1-opt) | 0.353s | 31.702s | 0.602s (A4-fwd) | — (—) | 16.32x | 16.32x | 52.7x | — |
| local_op_elastic | cpu/fp64 | B=65536 | 3.916ms | 16.763ms | 12.966ms (A1-opt) | 66.488ms | 127.650s | 47.536ms (A4-fwd) | — (—) | 3.67x | 3.67x | 2685.3x | — |
| local_op_elastic | cpu/fp64 | B=262144 | 0.392s | 0.628s | 0.558s (A1-opt) | 0.254s | 509.684s | 0.778s (A4-fwd) | — (—) | 1.39x | 1.39x | 655.1x | — |
| local_op_elastic | cuda/fp32 | B=32 | 0.699ms | 1.317ms | 0.132ms (A1-opt-c) | — | 0.298s | 4.384ms (A4-rev) | 0.227ms (A5) | 1.71x | 0.21x | 68.1x | 19.35x |
| local_op_elastic | cuda/fp32 | B=256 | 0.696ms | 1.337ms | 0.143ms (A1-opt-c) | — | 2.097s | 9.205ms (A4-rev) | 0.222ms (A5) | 1.55x | 0.20x | 227.8x | 41.56x |
| local_op_elastic | cuda/fp32 | B=1024 | 0.705ms | 1.340ms | 0.143ms (A1-opt-c) | — | 9.518s | 7.642ms (A4-rev) | 0.224ms (A5) | 1.57x | 0.20x | 1245.5x | 34.18x |
| local_op_elastic | cuda/fp32 | B=4096 | 0.698ms | 1.333ms | 0.146ms (A1-opt-c) | — | 39.700s | 5.732ms (A4-rev) | 0.313ms (A5) | 2.15x | 0.28x | 6926.3x | 18.30x |
| local_op_elastic | cuda/fp32 | B=16384 | 0.953ms | 1.341ms | 0.160ms (A1-opt-c) | — | 162.815s | 8.951ms (A4-rev) | 0.229ms (A5) | 1.43x | 0.21x | 18190.2x | 39.01x |
| local_op_elastic | cuda/fp32 | B=65536 | 0.707ms | 1.345ms | 0.243ms (A1-opt-c) | — | 355.388s | 6.123ms (A4-rev) | 0.223ms (A5) | 0.92x | 0.20x | 58045.2x | 27.46x |
| local_op_elastic | cuda/fp32 | B=262144 | 0.712ms | 1.502ms | 0.600ms (A1-opt-c) | — | 1746.272s | 6.860ms (A4-rev) | 0.455ms (A5) | 0.76x | 0.35x | 254555.7x | 15.08x |
| local_op_elastic | cuda/fp64 | B=32 | 0.692ms | 1.313ms | 0.143ms (A1-opt-c) | 9.061ms | 0.273s | 8.915ms (A4-rev) | 0.234ms (A5) | 1.64x | 0.22x | 30.6x | 38.06x |
| local_op_elastic | cuda/fp64 | B=256 | 0.714ms | 1.329ms | 0.162ms (A1-opt-c) | 9.185ms | 1.903s | 5.440ms (A4-rev) | 0.222ms (A5) | 1.37x | 0.20x | 349.9x | 24.50x |
| local_op_elastic | cuda/fp64 | B=1024 | 0.699ms | 1.320ms | 0.178ms (A1-opt-c) | 9.185ms | 6.469s | 8.681ms (A4-rev) | 0.223ms (A5) | 1.25x | 0.21x | 745.2x | 38.91x |
| local_op_elastic | cuda/fp64 | B=4096 | 0.708ms | 1.323ms | 0.182ms (A1-opt-c) | 9.168ms | 30.816s | 9.165ms (A4-rev) | 0.218ms (A5) | 1.20x | 0.20x | 3362.4x | 41.95x |
| local_op_elastic | cuda/fp64 | B=16384 | 0.698ms | 1.330ms | 0.216ms (A1-opt-c) | 9.246ms | 108.490s | 8.809ms (A4-rev) | 0.261ms (A5) | 1.20x | 0.24x | 12315.4x | 33.81x |
| local_op_elastic | cuda/fp64 | B=65536 | 0.702ms | 1.351ms | 0.410ms (A1-opt-c) | 9.284ms | 650.400s | 9.388ms (A4-rev) | 0.504ms (A5) | 1.23x | 0.46x | 69278.5x | 18.63x |
| local_op_elastic | cuda/fp64 | B=262144 | 0.758ms | 2.520ms | 1.228ms (A1-opt-c) | 10.001ms | 1745.264s | 11.166ms (A4-fwd) | 1.400ms (A5) | 1.14x | 0.87x | 156302.4x | 7.97x |
| solver | cpu/fp32 | n=1(E=1,dof=8) | — | 1.501s | 0.174s (A1-opt) | 7.486s | 6.070s | 0.518s (A4-rev) | — (—) | 2.97x | 2.97x | 11.7x | — |
| solver | cpu/fp32 | n=2(E=4,dof=18) | — | 3.475s | 0.309s (A1-opt) | — | 12.341s | 0.932s (A4-rev) | — (—) | 3.02x | 3.02x | 13.2x | — |
| solver | cpu/fp32 | n=4(E=16,dof=50) | — | 4.554s | 0.459s (A1-opt) | — | — | 1.373s (A4-rev) | — (—) | 2.99x | 2.99x | — | — |
| solver | cpu/fp32 | n=8(E=64,dof=162) | — | — | 3.414s (A1-opt) | — | — | 7.066s (A4-rev) | — (—) | 2.07x | 2.07x | — | — |
| solver | cpu/fp64 | n=1(E=1,dof=8) | — | 0.359s | 0.356s (A1-opt) | 1.556s | 1.187s | 1.187s (A4-rev) | — (—) | 3.34x | 3.34x | 1.0x | — |
| solver | cpu/fp64 | n=2(E=4,dof=18) | — | 0.535s | 0.525s (A1-opt) | 2.546s | 1.796s | 1.777s (A4-rev) | — (—) | 3.39x | 3.39x | 1.0x | — |
| solver | cpu/fp64 | n=4(E=16,dof=50) | — | 0.686s | 0.629s (A1-opt) | 2.677s | 2.147s | 2.083s (A4-rev) | — (—) | 3.31x | 3.31x | 1.0x | — |
| solver | cpu/fp64 | n=8(E=64,dof=162) | — | — | 11.249s (A1-opt) | — | — | 12.500s (A4-rev) | — (—) | 1.11x | 1.11x | — | — |
| solver | cuda/fp32 | n=1(E=1,dof=8) | — | 3.246s | 0.266s (A1-opt-c) | — | — | 1.851s (A4-rev) | 0.258s (A5) | 0.97x | 0.70x | — | 7.17x |
| solver | cuda/fp32 | n=2(E=4,dof=18) | — | 6.503s | 0.471s (A1-opt-c) | — | — | 3.305s (A4-fwd) | 0.437s (A5) | 0.93x | 0.70x | — | 7.56x |
| solver | cuda/fp32 | n=4(E=16,dof=50) | — | 7.753s | 0.627s (A1-opt-c) | — | — | 4.308s (A4-rev) | 0.601s (A5) | 0.96x | 0.70x | — | 7.17x |
| solver | cuda/fp32 | n=8(E=64,dof=162) | — | 14.091s | 0.907s (A1-opt-c) | — | — | 6.529s (A4-fwd) | 0.871s (A5) | 0.96x | 0.71x | — | 7.50x |
| solver | cuda/fp64 | n=1(E=1,dof=8) | — | 0.786s | 0.602s (A1-opt-c) | 3.812s | 3.599s | 4.381s (A4-rev) | 0.566s (A5) | 0.94x | 0.69x | 0.8x | 7.74x |
| solver | cuda/fp64 | n=2(E=4,dof=18) | — | 1.159s | 0.832s (A1-opt-c) | 6.000s | 5.114s | 6.022s (A4-rev) | 0.800s (A5) | 0.96x | 0.66x | 0.8x | 7.53x |
| solver | cuda/fp64 | n=4(E=16,dof=50) | — | 1.340s | 1.012s (A1-opt-c) | 6.126s | 6.169s | 6.616s (A4-rev) | 0.927s (A5) | 0.92x | 0.68x | 0.9x | 7.14x |
| solver | cuda/fp64 | n=8(E=64,dof=162) | — | 2.020s | 1.513s (A1-opt-c) | 10.312s | 9.817s | 10.631s (A4-rev) | 1.490s (A5) | 0.99x | 0.64x | 0.9x | 7.13x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | n=1(E=1,dof=8) | 3.524ms | 5.428ms | 0.65x | 10.575ms | 5.105ms | 2.07x | 0.69x | YES(GPU更慢) |
| assembly | fp32 | n=2(E=4,dof=18) | 3.766ms | 5.539ms | 0.68x | 11.220ms | 5.128ms | 2.19x | 0.73x | YES(GPU更慢) |
| assembly | fp32 | n=4(E=16,dof=50) | 3.881ms | 5.360ms | 0.72x | 11.325ms | 5.116ms | 2.21x | 0.76x | YES(GPU更慢) |
| assembly | fp32 | n=8(E=64,dof=162) | 5.517ms | 5.487ms | 1.01x | 64.992ms | 5.094ms | 12.76x | 1.08x | no |
| assembly | fp64 | n=1(E=1,dof=8) | 4.805ms | 8.127ms | 0.59x | 16.134ms | 7.603ms | 2.12x | 0.63x | YES(GPU更慢) |
| assembly | fp64 | n=2(E=4,dof=18) | 5.066ms | 8.346ms | 0.61x | 16.981ms | 7.571ms | 2.24x | 0.67x | YES(GPU更慢) |
| assembly | fp64 | n=4(E=16,dof=50) | 5.197ms | 7.868ms | 0.66x | 17.369ms | 7.708ms | 2.25x | 0.67x | YES(GPU更慢) |
| assembly | fp64 | n=8(E=64,dof=162) | 77.987ms | 7.881ms | 9.90x | 86.019ms | 7.380ms | 11.66x | 10.57x | no |
| local_op | fp32 | B=32 | 0.540ms | 0.133ms | 4.06x | 2.827ms | 0.222ms | 12.71x | 2.43x | no |
| local_op | fp32 | B=256 | 6.004ms | 0.144ms | 41.55x | 6.008ms | 0.220ms | 27.28x | 27.27x | no |
| local_op | fp32 | B=1024 | 17.997ms | 0.141ms | 127.64x | 25.077ms | 0.247ms | 101.39x | 72.77x | no |
| local_op | fp32 | B=4096 | 35.839ms | 0.143ms | 249.79x | 6.426ms | 0.222ms | 28.96x | 161.55x | no |
| local_op | fp32 | B=16384 | 3.240ms | 0.156ms | 20.72x | 0.611s | 0.226ms | 2706.77x | 14.34x | no |
| local_op | fp32 | B=65536 | 0.540s | 0.250ms | 2163.06x | 0.967s | 0.222ms | 4357.08x | 2433.07x | no |
| local_op | fp32 | B=262144 | 0.501s | 0.591ms | 847.67x | 1.113s | 0.456ms | 2441.22x | 1098.94x | no |
| local_op | fp64 | B=32 | 0.464ms | 0.142ms | 3.28x | 2.756ms | 0.227ms | 12.13x | 2.04x | no |
| local_op | fp64 | B=256 | 6.986ms | 0.160ms | 43.77x | 6.030ms | 0.228ms | 26.40x | 30.58x | no |
| local_op | fp64 | B=1024 | 0.977ms | 0.173ms | 5.64x | 21.893ms | 0.217ms | 101.08x | 4.51x | no |
| local_op | fp64 | B=4096 | 36.899ms | 0.174ms | 212.59x | 27.958ms | 0.222ms | 126.02x | 166.33x | no |
| local_op | fp64 | B=16384 | 4.864ms | 0.208ms | 23.39x | 0.622s | 0.239ms | 2599.42x | 20.33x | no |
| local_op | fp64 | B=65536 | 16.719ms | 0.392ms | 42.62x | 47.486ms | 0.469ms | 101.35x | 35.68x | no |
| local_op | fp64 | B=262144 | 0.588s | 1.183ms | 496.94x | 1.050s | 1.272ms | 825.62x | 462.30x | no |
| local_op_elastic | fp32 | B=32 | 0.546ms | 0.132ms | 4.13x | 2.878ms | 0.227ms | 12.70x | 2.41x | no |
| local_op_elastic | fp32 | B=256 | 5.997ms | 0.143ms | 41.95x | 6.845ms | 0.222ms | 30.90x | 27.07x | no |
| local_op_elastic | fp32 | B=1024 | 18.068ms | 0.143ms | 126.79x | 28.014ms | 0.224ms | 125.30x | 80.82x | no |
| local_op_elastic | fp32 | B=4096 | 30.983ms | 0.146ms | 212.79x | 31.080ms | 0.313ms | 99.21x | 98.90x | no |
| local_op_elastic | fp32 | B=16384 | 3.081ms | 0.160ms | 19.27x | 22.806ms | 0.229ms | 99.40x | 13.43x | no |
| local_op_elastic | fp32 | B=65536 | 44.973ms | 0.243ms | 185.33x | 40.097ms | 0.223ms | 179.85x | 201.72x | no |
| local_op_elastic | fp32 | B=262144 | 0.544s | 0.600ms | 906.10x | 0.443s | 0.455ms | 973.53x | 1196.14x | no |
| local_op_elastic | fp64 | B=32 | 0.686ms | 0.143ms | 4.80x | 2.790ms | 0.234ms | 11.91x | 2.93x | no |
| local_op_elastic | fp64 | B=256 | 6.692ms | 0.162ms | 41.37x | 6.005ms | 0.222ms | 27.05x | 30.14x | no |
| local_op_elastic | fp64 | B=1024 | 20.730ms | 0.178ms | 116.49x | 4.336ms | 0.223ms | 19.44x | 92.92x | no |
| local_op_elastic | fp64 | B=4096 | 32.006ms | 0.182ms | 176.21x | 7.879ms | 0.218ms | 36.06x | 146.49x | no |
| local_op_elastic | fp64 | B=16384 | 36.887ms | 0.216ms | 170.45x | 0.602s | 0.261ms | 2310.54x | 141.57x | no |
| local_op_elastic | fp64 | B=65536 | 12.966ms | 0.410ms | 31.60x | 47.536ms | 0.504ms | 94.34x | 25.73x | no |
| local_op_elastic | fp64 | B=262144 | 0.558s | 1.228ms | 454.35x | 0.778s | 1.400ms | 555.55x | 398.42x | no |
| solver | fp32 | n=1(E=1,dof=8) | 0.174s | 0.266s | 0.66x | 0.518s | 0.258s | 2.01x | 0.68x | YES(GPU更慢) |
| solver | fp32 | n=2(E=4,dof=18) | 0.309s | 0.471s | 0.66x | 0.932s | 0.437s | 2.13x | 0.71x | YES(GPU更慢) |
| solver | fp32 | n=4(E=16,dof=50) | 0.459s | 0.627s | 0.73x | 1.373s | 0.601s | 2.29x | 0.76x | YES(GPU更慢) |
| solver | fp32 | n=8(E=64,dof=162) | 3.414s | 0.907s | 3.77x | 7.066s | 0.871s | 8.12x | 3.92x | no |
| solver | fp64 | n=1(E=1,dof=8) | 0.356s | 0.602s | 0.59x | 1.187s | 0.566s | 2.10x | 0.63x | YES(GPU更慢) |
| solver | fp64 | n=2(E=4,dof=18) | 0.525s | 0.832s | 0.63x | 1.777s | 0.800s | 2.22x | 0.66x | YES(GPU更慢) |
| solver | fp64 | n=4(E=16,dof=50) | 0.629s | 1.012s | 0.62x | 2.083s | 0.927s | 2.25x | 0.68x | YES(GPU更慢) |
| solver | fp64 | n=8(E=64,dof=162) | 11.249s | 1.513s | 7.44x | 12.500s | 1.490s | 8.39x | 7.55x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：14 组，不合格 0 组
- 加速卡候选择优实测记录（共 56 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.238ms | 0.2s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.131ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.589ms | 0.2s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.920ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.203ms | 0.5s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.240ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.321ms | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.450ms | 0.5s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 4.407ms | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 5.036ms | 0.1s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.298ms | 2.8s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.140ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 1.182ms | 0.2s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.599ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.212ms | 0.6s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.268ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.259ms | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.377ms | 0.5s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 8.199ms | 0.1s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 5.258ms | 0.1s |  |
| local_op_elastic/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.215ms | 0.0s |  |
| local_op_elastic/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.130ms | 0.0s |  |
| local_op_elastic/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.593ms | 0.0s |  |
| local_op_elastic/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.927ms | 0.0s |  |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.211ms | 0.0s |  |
| local_op_elastic/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.238ms | 0.0s |  |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.321ms | 0.0s |  |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.482ms | 0.0s |  |
| local_op_elastic/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 4.411ms | 0.0s |  |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 5.041ms | 0.1s |  |
| local_op_elastic/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.215ms | 0.0s |  |
| local_op_elastic/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.143ms | 0.0s |  |
| local_op_elastic/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 1.222ms | 0.0s |  |
| local_op_elastic/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.630ms | 0.0s |  |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.216ms | 0.0s |  |
| local_op_elastic/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.270ms | 0.0s |  |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.270ms | 0.0s |  |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.526ms | 0.0s |  |
| local_op_elastic/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 8.250ms | 0.1s |  |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 5.284ms | 0.1s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 29 条）：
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
  - cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.184e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.184e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=1024 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cpu/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=3.167e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=1024 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=3.167e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=4096 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cpu/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=3.168e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=4096 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=3.168e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=16384 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cpu/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=3.168e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=16384 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=3.168e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=65536 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cpu/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=3.169e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.025s)
- `local_op cuda/fp64 B=65536 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=3.169e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=262144 A2`: **FAIL_ACC** — rel_err=2.918e-06 > tol=1.0e-06
- `local_op cpu/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=3.169e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.424s)
- `local_op cuda/fp64 B=262144 A2`: **FAIL_ACC** — rel_err=2.918e-06 > tol=1.0e-06
- `local_op cuda/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=3.169e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=32 A2`: **FAIL_ACC** — rel_err=3.163e-01 > tol=1.0e-01
- `local_op_elastic cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=3.163e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=256 A2`: **FAIL_ACC** — rel_err=3.163e-01 > tol=1.0e-01
- `local_op_elastic cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=3.163e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01; reps reduced 5->3 (single=4.283s)
- `local_op_elastic cuda/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `local_op_elastic cpu/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.011s)
- `local_op_elastic cuda/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=3.164e-01 > tol=1.0e-01
- `assembly cpu/fp32 n=1(E=1,dof=8) A2`: **FAIL_ACC** — rel_err=5.473e-01 > tol=1.0e-01
- `assembly cuda/fp32 n=1(E=1,dof=8) A2`: **FAIL_ACC** — rel_err=5.473e-01 > tol=1.0e-01
- `solver cuda/fp32 n=1(E=1,dof=8) A2`: **TIMEOUT** — single probe 16.27s > max_single=15s
- `solver cuda/fp32 n=1(E=1,dof=8) A3-orig`: **TIMEOUT** — thin-adapter: explicit device fext=zeros passed to repo solve_step
- （其余 22 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c04.py --out results/C04 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C04
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 728
  rows_ok: 626
  rows_negative: 62
  compile_failures: 29
  ref_check_failed: 0
  fp64_fail_acc_rows: 10
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 5.488e-07
```
