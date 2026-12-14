# C02 — 协程大变形梁单元能量二阶 AD（TensorFEM） (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `57ced3682405`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：714（OK=563, 异常/负面=131）
- FP64 全方法相对解析参考最大误差：`2.684e-07`

## 摘要 / Abstract
本目录记录 `C02` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C02` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_element_energy_benchmark.py`：协程大变形悬臂梁 `L=1, EA=1e4, EI=1, F_tip=1, load_steps=6`，并与 scipy `solve_bvp` 弹性线解析解对照。
- `local_op`：单批次 `B` 个独立 6-DOF 梁单元的二阶切线刚度 `K=∂²W/∂q² (B,6,6)`（`seed=12`）。`A0` 为无 AD 解析内力，`A1-orig` 为原仓 numpy `analytic_element_response`（仅 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为展开 `T^T H T` 后的纯张量闭式解析基线，`A2` 为对内力的向量化中心差分，`A3-orig` 为原仓 legacy `vmap(jacrev(jacrev(W)))`，`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd(grad(W)))`，`A4-repo-rev`/`A4-repo-fwd` 为原仓 `element_energy_response(mode=reverse/forward)`（单次 `has_aux` 同时取能量/力/刚度），`A5` 为 CUDA 上按候选回退的 `torch.compile` 编译二阶 AD 核。
- `local_op_scalar`：标量应变能 `W(q)` 一阶正反向（`A0g`/`A1g-opt`/`A4g-rev`/`A5g-rev`）。
- `assembly` 与 `solver`：`size` 为单元数 `ne`（自由自由度 `3*ne`，总自由度 `3*(ne+1)`），默认 5 档 `4/8/16/32/64`。原仓 `_assemble`/`solve_corotational_beam` 内部使用 numpy 组装与求解（仅 CPU FP64）；设备端求解器复现原仓 6 步加载与 `newton_converged(ftol=tol*scale, xtol, rfloor)` 双分支判据及 `max_iterations=40`，参考解取原仓 `analytic` 后端 CPU FP64 位移。
- FP32 组：局部算子按框架 `TOL[fp32]` 验收；求解器因条件数与单精度舍入将容差放宽为 `tol=1e-4, rfloor=1e-3, xtol=1e-5`（仅作单精度对照，不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | ne=4(dof=12) | — | — | 0.646ms (A1-opt) | 3.595ms | — | 3.797ms (A4-rev) | — (—) | 5.88x | 5.88x | — | — |
| assembly | cpu/fp32 | ne=8(dof=24) | — | — | 0.673ms (A1-opt) | 3.663ms | — | 3.844ms (A4-rev) | — (—) | 5.71x | 5.71x | — | — |
| assembly | cpu/fp32 | ne=16(dof=48) | — | — | 0.688ms (A1-opt) | 3.709ms | — | 3.892ms (A4-rev) | — (—) | 5.65x | 5.65x | — | — |
| assembly | cpu/fp32 | ne=32(dof=96) | — | — | 0.702ms (A1-opt) | 3.738ms | — | 3.925ms (A4-rev) | — (—) | 5.59x | 5.59x | — | — |
| assembly | cpu/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cpu/fp64 | ne=4(dof=12) | — | 0.310ms | 1.662ms (A1-opt) | 3.318ms | 6.154ms | 3.770ms (A4-rev) | — (—) | 2.27x | 2.27x | 1.6x | — |
| assembly | cpu/fp64 | ne=8(dof=24) | — | 0.399ms | 0.618ms (A1-opt) | 3.305ms | 6.675ms | 4.156ms (A4-rev) | — (—) | 6.72x | 6.72x | 1.6x | — |
| assembly | cpu/fp64 | ne=16(dof=48) | — | 0.621ms | 0.635ms (A1-opt) | 3.598ms | 6.519ms | 3.847ms (A4-rev) | — (—) | 6.06x | 6.06x | 1.7x | — |
| assembly | cpu/fp64 | ne=32(dof=96) | — | 1.150ms | 0.657ms (A1-opt) | 3.720ms | 7.151ms | 3.955ms (A4-rev) | — (—) | 6.02x | 6.02x | 1.8x | — |
| assembly | cpu/fp64 | ne=64(dof=192) | — | 2.175ms | 5.998ms (A1-opt) | 5.998ms | 8.088ms | 7.978ms (A4-rev) | — (—) | 1.33x | 1.33x | 1.0x | — |
| assembly | cuda/fp32 | ne=4(dof=12) | — | — | 0.587ms (A1-opt-c) | 8.005ms | — | 12.172ms (A4-rev) | 0.517ms (A5) | 0.88x | 0.38x | — | 23.53x |
| assembly | cuda/fp32 | ne=8(dof=24) | — | — | 0.604ms (A1-opt-c) | 8.036ms | — | 14.224ms (A4-rev) | 0.532ms (A5) | 0.88x | 0.38x | — | 26.75x |
| assembly | cuda/fp32 | ne=16(dof=48) | — | — | 0.598ms (A1-opt-c) | 7.943ms | — | 13.731ms (A4-rev) | 0.705ms (A5) | 1.18x | 0.51x | — | 19.49x |
| assembly | cuda/fp32 | ne=32(dof=96) | — | — | 0.598ms (A1-opt-c) | 8.011ms | — | 13.946ms (A4-rev) | 0.526ms (A5) | 0.88x | 0.38x | — | 26.50x |
| assembly | cuda/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=4(dof=12) | — | — | 0.590ms (A1-opt-c) | 8.011ms | — | 10.643ms (A4-rev) | 0.522ms (A5) | 0.88x | 0.25x | — | 20.39x |
| assembly | cuda/fp64 | ne=8(dof=24) | — | — | 0.600ms (A1-opt-c) | 7.950ms | — | 7.053ms (A4-rev) | 0.531ms (A5) | 0.89x | 0.39x | — | 13.28x |
| assembly | cuda/fp64 | ne=16(dof=48) | — | — | 0.608ms (A1-opt-c) | 8.002ms | — | 14.704ms (A4-rev) | 0.522ms (A5) | 0.86x | 0.37x | — | 28.16x |
| assembly | cuda/fp64 | ne=32(dof=96) | — | — | 0.625ms (A1-opt-c) | 8.014ms | — | 14.153ms (A4-rev) | 0.535ms (A5) | 0.86x | 0.38x | — | 26.46x |
| assembly | cuda/fp64 | ne=64(dof=192) | — | — | 0.624ms (A1-opt-c) | 7.973ms | — | 14.125ms (A4-rev) | 0.524ms (A5) | 0.84x | 0.38x | — | 26.97x |
| local_op | cpu/fp32 | B=32 | 0.219ms | — | 0.575ms (A1-opt) | 3.288ms | 86.998ms | 3.658ms (A4-rev) | — (—) | 6.36x | 6.36x | 23.8x | — |
| local_op | cpu/fp32 | B=256 | 5.998ms | — | 5.982ms (A1-opt) | 65.986ms | 0.709s | 6.722ms (A4-repo-rev) | — (—) | 1.12x | 1.12x | 105.5x | — |
| local_op | cpu/fp32 | B=1024 | 7.878ms | — | 1.413ms (A1-opt) | 71.990ms | 2.859s | 78.021ms (A4-rev) | — (—) | 55.23x | 55.23x | 36.6x | — |
| local_op | cpu/fp32 | B=4096 | 5.995ms | — | 66.985ms (A1-opt) | 70.543ms | 11.677s | 82.983ms (A4-rev) | — (—) | 1.24x | 1.24x | 140.7x | — |
| local_op | cpu/fp32 | B=16384 | 0.773ms | — | 4.692ms (A1-opt) | 0.258s | 45.354s | 12.497ms (A4-rev) | — (—) | 2.66x | 2.66x | 3629.3x | — |
| local_op | cpu/fp32 | B=65536 | 0.330s | — | 15.706ms (A1-opt) | 34.089ms | 180.152s | 33.611ms (A4-repo-rev) | — (—) | 2.14x | 2.14x | 5359.8x | — |
| local_op | cpu/fp32 | B=262144 | 13.475ms | — | 0.755s (A1-opt) | 0.118s | 723.123s | 0.726s (A4-fwd) | — (—) | 0.96x | 0.96x | 995.8x | — |
| local_op | cpu/fp64 | B=32 | 0.197ms | 0.322ms | 0.530ms (A1-opt) | 3.429ms | 86.558ms | 3.697ms (A4-rev) | — (—) | 6.97x | 6.97x | 23.4x | — |
| local_op | cpu/fp64 | B=256 | 7.950ms | 1.426ms | 4.125ms (A1-opt) | 73.018ms | 0.698s | 5.993ms (A4-repo-rev) | — (—) | 1.45x | 1.45x | 116.4x | — |
| local_op | cpu/fp64 | B=1024 | 5.997ms | 4.458ms | 43.002ms (A1-opt) | 78.750ms | 2.815s | 82.976ms (A4-repo-rev) | — (—) | 1.93x | 1.93x | 33.9x | — |
| local_op | cpu/fp64 | B=4096 | 6.005ms | 17.014ms | 65.876ms (A1-opt) | 73.002ms | 11.272s | 17.720ms (A4-repo-fwd) | — (—) | 0.27x | 0.27x | 636.1x | — |
| local_op | cpu/fp64 | B=16384 | 6.992ms | 71.078ms | 0.136s (A1-opt) | 0.266s | 44.618s | 30.766ms (A4-repo-fwd) | — (—) | 0.23x | 0.23x | 1450.2x | — |
| local_op | cpu/fp64 | B=65536 | 0.306s | 0.271s | 37.196ms (A1-opt) | 4.405s | 182.094s | 66.423ms (A4-rev) | — (—) | 1.79x | 1.79x | 2741.4x | — |
| local_op | cpu/fp64 | B=262144 | 12.402ms | 1.757s | 0.833s (A1-opt) | 4.216s | 720.701s | 1.464s (A4-rev) | — (—) | 1.76x | 1.76x | 492.2x | — |
| local_op | cuda/fp32 | B=32 | 0.526ms | — | 0.150ms (A1-opt-c) | 7.211ms | 0.412s | 13.938ms (A4-repo-rev) | 0.234ms (A5) | 1.56x | 0.20x | 29.6x | 59.54x |
| local_op | cuda/fp32 | B=256 | 0.528ms | — | 0.161ms (A1-opt-c) | 7.277ms | 2.515s | 13.625ms (A4-repo-rev) | 0.235ms (A5) | 1.46x | 0.20x | 184.6x | 58.07x |
| local_op | cuda/fp32 | B=1024 | 0.531ms | — | 0.162ms (A1-opt-c) | 7.258ms | 10.077s | 13.587ms (A4-repo-rev) | 0.257ms (A5) | 1.59x | 0.22x | 741.7x | 52.79x |
| local_op | cuda/fp32 | B=4096 | 0.733ms | — | 0.170ms (A1-opt-c) | 7.318ms | 50.977s | 13.977ms (A4-rev) | 0.243ms (A5) | 1.43x | 0.20x | 3647.3x | 57.48x |
| local_op | cuda/fp32 | B=16384 | 0.549ms | — | 0.226ms (A1-opt-c) | 7.340ms | 158.079s | 12.040ms (A4-fwd) | 0.247ms (A5) | 1.09x | 0.20x | 13129.0x | 48.77x |
| local_op | cuda/fp32 | B=65536 | 0.526ms | — | 0.269ms (A1-opt-c) | 7.304ms | 649.725s | 13.739ms (A4-repo-rev) | 0.240ms (A5) | 0.89x | 0.20x | 47290.4x | 57.27x |
| local_op | cuda/fp32 | B=262144 | 1.547ms | — | 0.666ms (A1-opt-c) | 7.580ms | 2809.114s | 13.670ms (A4-repo-rev) | 0.447ms (A5) | 0.67x | 0.20x | 205492.0x | 30.59x |
| local_op | cuda/fp64 | B=32 | 0.522ms | — | 0.164ms (A1-opt-c) | 7.193ms | 0.382s | 8.150ms (A4-repo-rev) | 0.236ms (A5) | 1.44x | 0.19x | 46.8x | 34.56x |
| local_op | cuda/fp64 | B=256 | 0.566ms | — | 0.184ms (A1-opt-c) | 7.287ms | 2.534s | 9.749ms (A4-repo-rev) | 0.237ms (A5) | 1.29x | 0.20x | 259.9x | 41.07x |
| local_op | cuda/fp64 | B=1024 | 0.527ms | — | 0.204ms (A1-opt-c) | 7.204ms | 10.071s | 9.040ms (A4-rev) | 0.236ms (A5) | 1.16x | 0.20x | 1114.0x | 38.25x |
| local_op | cuda/fp64 | B=4096 | 0.527ms | — | 0.231ms (A1-opt-c) | 7.327ms | 28.305s | 5.785ms (A4-rev) | 0.240ms (A5) | 1.04x | 0.20x | 4892.5x | 24.14x |
| local_op | cuda/fp64 | B=16384 | 0.532ms | — | 0.282ms (A1-opt-c) | 7.390ms | 132.772s | 11.362ms (A4-repo-rev) | 0.309ms (A5) | 1.09x | 0.26x | 11685.9x | 36.79x |
| local_op | cuda/fp64 | B=65536 | 0.527ms | — | 0.649ms (A1-opt-c) | 7.322ms | 380.281s | 7.998ms (A4-repo-rev) | 0.625ms (A5) | 0.96x | 0.44x | 47545.4x | 12.80x |
| local_op | cuda/fp64 | B=262144 | 0.598ms | — | 2.212ms (A1-opt-c) | 8.663ms | 2269.770s | 10.930ms (A4-rev) | 2.046ms (A5) | 0.92x | 0.56x | 207670.7x | 5.34x |
| local_op_scalar | cpu/fp32 | B=32 | 0.146ms | — | 0.217ms (A1g-opt) | — | — | 0.589ms (A4g-rev) | — (—) | 2.71x | 2.71x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 5.998ms | — | 0.298ms (A1g-opt) | — | — | 5.988ms (A4g-rev) | — (—) | 20.10x | 20.10x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 5.999ms | — | 6.002ms (A1g-opt) | — | — | 6.023ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 6.994ms | — | 4.201ms (A1g-opt) | — | — | 1.157ms (A4g-rev) | — (—) | 0.28x | 0.28x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.653ms | — | 5.937ms (A1g-opt) | — | — | 4.089ms (A4g-rev) | — (—) | 0.69x | 0.69x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 1.196ms | — | 33.560ms (A1g-opt) | — | — | 0.412s (A4g-rev) | — (—) | 12.29x | 12.29x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 2.369ms | — | 6.233ms (A1g-opt) | — | — | 18.487ms (A4g-rev) | — (—) | 2.97x | 2.97x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.172ms | — | 0.198ms (A1g-opt) | — | — | 0.586ms (A4g-rev) | — (—) | 2.96x | 2.96x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.195ms | — | 0.282ms (A1g-opt) | — | — | 0.767ms (A4g-rev) | — (—) | 2.71x | 2.71x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 5.999ms | — | 5.998ms (A1g-opt) | — | — | 5.998ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 0.422ms | — | 0.617ms (A1g-opt) | — | — | 5.994ms (A4g-rev) | — (—) | 9.72x | 9.72x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 1.011ms | — | 1.182ms (A1g-opt) | — | — | 2.635ms (A4g-rev) | — (—) | 2.23x | 2.23x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 2.410ms | — | 5.476ms (A1g-opt) | — | — | 0.560s (A4g-rev) | — (—) | 102.27x | 102.27x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 12.639ms | — | 12.515ms (A1g-opt) | — | — | 29.292ms (A4g-rev) | — (—) | 2.34x | 2.34x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.362ms | — | 0.104ms (A1g-opt-c) | — | — | 2.785ms (A4g-rev) | 0.138ms (A5g-rev) | 1.33x | 0.26x | — | 20.17x |
| local_op_scalar | cuda/fp32 | B=256 | 0.367ms | — | 95.7µs (A1g-opt-c) | — | — | 2.597ms (A4g-rev) | 0.148ms (A5g-rev) | 1.55x | 0.28x | — | 17.49x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.504ms | — | 95.4µs (A1g-opt-c) | — | — | 1.624ms (A4g-rev) | 0.147ms (A5g-rev) | 1.54x | 0.28x | — | 11.08x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.375ms | — | 95.9µs (A1g-opt-c) | — | — | 2.680ms (A4g-rev) | 0.148ms (A5g-rev) | 1.54x | 0.27x | — | 18.16x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.367ms | — | 0.115ms (A1g-opt-c) | — | — | 1.810ms (A4g-rev) | 0.155ms (A5g-rev) | 1.35x | 0.29x | — | 11.67x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.370ms | — | 0.119ms (A1g-opt-c) | — | — | 2.642ms (A4g-rev) | 0.193ms (A5g-rev) | 1.62x | 0.36x | — | 13.68x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.375ms | — | 0.129ms (A1g-opt-c) | — | — | 2.574ms (A4g-rev) | 0.535ms (A5g-rev) | 4.16x | 0.98x | — | 4.82x |
| local_op_scalar | cuda/fp64 | B=32 | 0.367ms | — | 98.6µs (A1g-opt-c) | — | — | 2.556ms (A4g-rev) | 0.155ms (A5g-rev) | 1.57x | 0.30x | — | 16.49x |
| local_op_scalar | cuda/fp64 | B=256 | 0.373ms | — | 0.109ms (A1g-opt-c) | — | — | 2.618ms (A4g-rev) | 0.173ms (A5g-rev) | 1.58x | 0.32x | — | 15.14x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.382ms | — | 0.123ms (A1g-opt-c) | — | — | 2.563ms (A4g-rev) | 0.194ms (A5g-rev) | 1.57x | 0.37x | — | 13.23x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.367ms | — | 0.125ms (A1g-opt-c) | — | — | 2.593ms (A4g-rev) | 0.197ms (A5g-rev) | 1.57x | 0.37x | — | 13.17x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.370ms | — | 0.127ms (A1g-opt-c) | — | — | 1.972ms (A4g-rev) | 0.212ms (A5g-rev) | 1.67x | 0.38x | — | 9.31x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.373ms | — | 0.175ms (A1g-opt-c) | — | — | 1.821ms (A4g-rev) | 0.320ms (A5g-rev) | 1.83x | 0.59x | — | 5.68x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.380ms | — | 0.372ms (A1g-opt-c) | — | — | 1.809ms (A4g-rev) | 0.556ms (A5g-rev) | 1.49x | 0.94x | — | 3.25x |
| solver | cpu/fp32 | ne=4(dof=12) | — | — | 38.953ms (A1-opt) | 0.388s | — | 0.178s (A4-rev) | — (—) | 4.57x | 4.57x | — | — |
| solver | cpu/fp32 | ne=8(dof=24) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | ne=16(dof=48) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | ne=32(dof=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | ne=4(dof=12) | — | 11.025ms | 21.965ms (A1-opt) | 0.103s | 0.193s | 0.121s (A4-rev) | — (—) | 5.52x | 5.52x | 1.6x | — |
| solver | cpu/fp64 | ne=8(dof=24) | — | 17.650ms | 25.841ms (A1-opt) | 0.111s | 0.205s | 0.129s (A4-rev) | — (—) | 4.98x | 4.98x | 1.6x | — |
| solver | cpu/fp64 | ne=16(dof=48) | — | 25.786ms | 29.957ms (A1-opt) | 0.117s | 0.215s | 0.130s (A4-rev) | — (—) | 4.35x | 4.35x | 1.6x | — |
| solver | cpu/fp64 | ne=32(dof=96) | — | 39.922ms | 0.292s (A1-opt) | 0.421s | 0.223s | 0.399s (A4-rev) | — (—) | 1.37x | 1.37x | 0.6x | — |
| solver | cpu/fp64 | ne=64(dof=192) | — | 0.356s | 1.422s (A1-opt) | 1.047s | 9.417s | 1.293s (A4-fwd) | — (—) | 0.91x | 0.91x | 7.3x | — |
| solver | cuda/fp32 | ne=4(dof=12) | — | — | 35.701ms (A1-opt-c) | 1.032s | — | 0.564s (A4-rev) | 33.718ms (A5) | 0.94x | 0.36x | — | 16.72x |
| solver | cuda/fp32 | ne=8(dof=24) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=16(dof=48) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=32(dof=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=4(dof=12) | — | — | 27.630ms (A1-opt-c) | 0.248s | — | 0.531s (A4-rev) | 25.541ms (A5) | 0.92x | 0.50x | — | 20.77x |
| solver | cuda/fp64 | ne=8(dof=24) | — | — | 27.659ms (A1-opt-c) | 0.246s | — | 0.408s (A4-rev) | 26.350ms (A5) | 0.95x | 0.51x | — | 15.48x |
| solver | cuda/fp64 | ne=16(dof=48) | — | — | 28.599ms (A1-opt-c) | 0.247s | — | 0.479s (A4-rev) | 26.328ms (A5) | 0.92x | 0.51x | — | 18.21x |
| solver | cuda/fp64 | ne=32(dof=96) | — | — | 31.629ms (A1-opt-c) | 0.250s | — | 0.522s (A4-rev) | 29.855ms (A5) | 0.94x | 0.54x | — | 17.49x |
| solver | cuda/fp64 | ne=64(dof=192) | — | — | 48.907ms (A1-opt-c) | 0.318s | — | 0.491s (A4-rev) | 45.619ms (A5) | 0.93x | 0.58x | — | 10.76x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 0.146ms | 0.589ms | 4.03x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 5.998ms | 5.988ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 5.999ms | 6.023ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 6.994ms | 1.157ms | 0.17x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.653ms | 4.089ms | 6.26x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 1.196ms | 0.412s | 344.90x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 2.369ms | 18.487ms | 7.81x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.172ms | 0.586ms | 3.42x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.195ms | 0.767ms | 3.94x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 5.999ms | 5.998ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 0.422ms | 5.994ms | 14.22x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 1.011ms | 2.635ms | 2.61x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 2.410ms | 0.560s | 232.44x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 12.639ms | 29.292ms | 2.32x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.362ms | 2.785ms | 7.69x | 73.8µs | 0.138ms | 1.87x |
| local_op_scalar | cuda/fp32 | B=256 | 0.367ms | 2.597ms | 7.07x | 76.4µs | 0.148ms | 1.94x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.504ms | 1.624ms | 3.22x | 76.7µs | 0.147ms | 1.91x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.375ms | 2.680ms | 7.15x | 76.5µs | 0.148ms | 1.93x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.367ms | 1.810ms | 4.93x | 79.3µs | 0.155ms | 1.96x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.370ms | 2.642ms | 7.13x | 91.9µs | 0.193ms | 2.10x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.375ms | 2.574ms | 6.86x | 0.114ms | 0.535ms | 4.67x |
| local_op_scalar | cuda/fp64 | B=32 | 0.367ms | 2.556ms | 6.97x | 78.2µs | 0.155ms | 1.98x |
| local_op_scalar | cuda/fp64 | B=256 | 0.373ms | 2.618ms | 7.02x | 87.0µs | 0.173ms | 1.99x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.382ms | 2.563ms | 6.70x | 0.102ms | 0.194ms | 1.90x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.367ms | 2.593ms | 7.07x | 96.6µs | 0.197ms | 2.04x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.370ms | 1.972ms | 5.33x | 0.112ms | 0.212ms | 1.89x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.373ms | 1.821ms | 4.88x | 0.153ms | 0.320ms | 2.10x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.380ms | 1.809ms | 4.76x | 0.307ms | 0.556ms | 1.81x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | ne=4(dof=12) | 0.646ms | 0.587ms | 1.10x | 3.797ms | 0.517ms | 7.34x | 1.25x | no |
| assembly | fp32 | ne=8(dof=24) | 0.673ms | 0.604ms | 1.11x | 3.844ms | 0.532ms | 7.23x | 1.27x | no |
| assembly | fp32 | ne=16(dof=48) | 0.688ms | 0.598ms | 1.15x | 3.892ms | 0.705ms | 5.52x | 0.98x | YES(GPU更慢) |
| assembly | fp32 | ne=32(dof=96) | 0.702ms | 0.598ms | 1.17x | 3.925ms | 0.526ms | 7.46x | 1.33x | no |
| assembly | fp32 | ne=64(dof=192) | — | — | — | — | — | — | — | no |
| assembly | fp64 | ne=4(dof=12) | 1.662ms | 0.590ms | 2.82x | 3.770ms | 0.522ms | 7.22x | 3.18x | no |
| assembly | fp64 | ne=8(dof=24) | 0.618ms | 0.600ms | 1.03x | 4.156ms | 0.531ms | 7.83x | 1.16x | no |
| assembly | fp64 | ne=16(dof=48) | 0.635ms | 0.608ms | 1.04x | 3.847ms | 0.522ms | 7.37x | 1.22x | no |
| assembly | fp64 | ne=32(dof=96) | 0.657ms | 0.625ms | 1.05x | 3.955ms | 0.535ms | 7.40x | 1.23x | no |
| assembly | fp64 | ne=64(dof=192) | 5.998ms | 0.624ms | 9.62x | 7.978ms | 0.524ms | 15.23x | 11.45x | no |
| local_op | fp32 | B=32 | 0.575ms | 0.150ms | 3.83x | 3.658ms | 0.234ms | 15.62x | 2.46x | no |
| local_op | fp32 | B=256 | 5.982ms | 0.161ms | 37.13x | 6.722ms | 0.235ms | 28.65x | 25.49x | no |
| local_op | fp32 | B=1024 | 1.413ms | 0.162ms | 8.71x | 78.021ms | 0.257ms | 303.13x | 5.49x | no |
| local_op | fp32 | B=4096 | 66.985ms | 0.170ms | 394.32x | 82.983ms | 0.243ms | 341.28x | 275.48x | no |
| local_op | fp32 | B=16384 | 4.692ms | 0.226ms | 20.75x | 12.497ms | 0.247ms | 50.61x | 19.00x | no |
| local_op | fp32 | B=65536 | 15.706ms | 0.269ms | 58.39x | 33.611ms | 0.240ms | 140.10x | 65.47x | no |
| local_op | fp32 | B=262144 | 0.755s | 0.666ms | 1133.59x | 0.726s | 0.447ms | 1624.77x | 1689.19x | no |
| local_op | fp64 | B=32 | 0.530ms | 0.164ms | 3.23x | 3.697ms | 0.236ms | 15.68x | 2.25x | no |
| local_op | fp64 | B=256 | 4.125ms | 0.184ms | 22.39x | 5.993ms | 0.237ms | 25.25x | 17.37x | no |
| local_op | fp64 | B=1024 | 43.002ms | 0.204ms | 211.11x | 82.976ms | 0.236ms | 351.08x | 181.95x | no |
| local_op | fp64 | B=4096 | 65.876ms | 0.231ms | 285.06x | 17.720ms | 0.240ms | 73.93x | 274.84x | no |
| local_op | fp64 | B=16384 | 0.136s | 0.282ms | 481.73x | 30.766ms | 0.309ms | 99.63x | 440.49x | no |
| local_op | fp64 | B=65536 | 37.196ms | 0.649ms | 57.27x | 66.423ms | 0.625ms | 106.32x | 59.54x | no |
| local_op | fp64 | B=262144 | 0.833s | 2.212ms | 376.35x | 1.464s | 2.046ms | 715.83x | 407.07x | no |
| local_op_scalar | fp32 | B=32 | 0.217ms | 0.104ms | 2.09x | 0.589ms | 0.138ms | 4.27x | 1.57x | no |
| local_op_scalar | fp32 | B=256 | 0.298ms | 95.7µs | 3.11x | 5.988ms | 0.148ms | 40.32x | 2.01x | no |
| local_op_scalar | fp32 | B=1024 | 6.002ms | 95.4µs | 62.90x | 6.023ms | 0.147ms | 41.10x | 40.96x | no |
| local_op_scalar | fp32 | B=4096 | 4.201ms | 95.9µs | 43.81x | 1.157ms | 0.148ms | 7.84x | 28.47x | no |
| local_op_scalar | fp32 | B=16384 | 5.937ms | 0.115ms | 51.72x | 4.089ms | 0.155ms | 26.35x | 38.27x | no |
| local_op_scalar | fp32 | B=65536 | 33.560ms | 0.119ms | 282.26x | 0.412s | 0.193ms | 2135.06x | 173.76x | no |
| local_op_scalar | fp32 | B=262144 | 6.233ms | 0.129ms | 48.47x | 18.487ms | 0.535ms | 34.59x | 11.66x | no |
| local_op_scalar | fp64 | B=32 | 0.198ms | 98.6µs | 2.01x | 0.586ms | 0.155ms | 3.78x | 1.28x | no |
| local_op_scalar | fp64 | B=256 | 0.282ms | 0.109ms | 2.58x | 0.767ms | 0.173ms | 4.43x | 1.63x | no |
| local_op_scalar | fp64 | B=1024 | 5.998ms | 0.123ms | 48.66x | 5.998ms | 0.194ms | 30.96x | 30.96x | no |
| local_op_scalar | fp64 | B=4096 | 0.617ms | 0.125ms | 4.91x | 5.994ms | 0.197ms | 30.44x | 3.13x | no |
| local_op_scalar | fp64 | B=16384 | 1.182ms | 0.127ms | 9.32x | 2.635ms | 0.212ms | 12.44x | 5.58x | no |
| local_op_scalar | fp64 | B=65536 | 5.476ms | 0.175ms | 31.26x | 0.560s | 0.320ms | 1747.96x | 17.09x | no |
| local_op_scalar | fp64 | B=262144 | 12.515ms | 0.372ms | 33.62x | 29.292ms | 0.556ms | 52.69x | 22.51x | no |
| solver | fp32 | ne=4(dof=12) | 38.953ms | 35.701ms | 1.09x | 0.178s | 33.718ms | 5.28x | 1.16x | no |
| solver | fp32 | ne=8(dof=24) | — | — | — | — | — | — | — | no |
| solver | fp32 | ne=16(dof=48) | — | — | — | — | — | — | — | no |
| solver | fp32 | ne=32(dof=96) | — | — | — | — | — | — | — | no |
| solver | fp32 | ne=64(dof=192) | — | — | — | — | — | — | — | no |
| solver | fp64 | ne=4(dof=12) | 21.965ms | 27.630ms | 0.79x | 0.121s | 25.541ms | 4.75x | 0.86x | YES(GPU更慢) |
| solver | fp64 | ne=8(dof=24) | 25.841ms | 27.659ms | 0.93x | 0.129s | 26.350ms | 4.89x | 0.98x | YES(GPU更慢) |
| solver | fp64 | ne=16(dof=48) | 29.957ms | 28.599ms | 1.05x | 0.130s | 26.328ms | 4.95x | 1.14x | no |
| solver | fp64 | ne=32(dof=96) | 0.292s | 31.629ms | 9.23x | 0.399s | 29.855ms | 13.38x | 9.78x | no |
| solver | fp64 | ne=64(dof=192) | 1.422s | 48.907ms | 29.08x | 1.293s | 45.619ms | 28.34x | 31.17x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.211ms | 2.6s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.149ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.667ms | 3.1s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 1.996ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.220ms | 3.4s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.289ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.330ms | 0.1s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.442ms | 3.8s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 3.889ms | 0.1s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 4.387ms | 0.1s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.194ms | 7.0s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.164ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 2.282ms | 15.2s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 3.690ms | 0.2s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.214ms | 3.6s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.327ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.371ms | 0.1s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.817ms | 4.7s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 7.459ms | 0.1s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 8.454ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 88.4µs | 0.6s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 70.3µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.111ms | 0.8s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.179ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.112ms | 0.7s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 87.8µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.112ms | 1.4s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.289ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.544ms | 1.2s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.137ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.882ms | 1.8s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.534ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 93.2µs | 0.6s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 75.8µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.299ms | 1.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.373ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.148ms | 0.7s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 96.4µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.368ms | 1.6s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.560ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.535ms | 1.2s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.154ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.611ms | 2.1s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 1.078ms | 0.0s |  |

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
  - cuda: compile(element_energy_response[forward]): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `assembly cpu/fp32 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo _assemble requires CPU float64
- `assembly cpu/fp32 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo _assemble(legacy) requires CPU float64
- `solver cpu/fp32 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(analytic) requires CPU float64
- `solver cpu/fp32 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(legacy) requires CPU float64
- `assembly cuda/fp64 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo _assemble requires CPU float64
- `assembly cuda/fp64 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo _assemble(legacy) requires CPU float64
- `solver cuda/fp64 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(analytic) requires CPU float64
- `solver cuda/fp64 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(legacy) requires CPU float64
- `assembly cuda/fp32 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo _assemble requires CPU float64
- `assembly cuda/fp32 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo _assemble(legacy) requires CPU float64
- `solver cuda/fp32 ne=4(dof=12) A1-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(analytic) requires CPU float64
- `solver cuda/fp32 ne=4(dof=12) A3-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(legacy) requires CPU float64
- `assembly cpu/fp32 ne=8(dof=24) A1-orig`: **UNSUPPORTED** — ValueError: repo _assemble requires CPU float64
- `assembly cpu/fp32 ne=8(dof=24) A3-orig`: **UNSUPPORTED** — ValueError: repo _assemble(legacy) requires CPU float64
- `solver cpu/fp32 ne=8(dof=24) A1-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(analytic) requires CPU float64
- `solver cpu/fp32 ne=8(dof=24) A1-opt`: **NO_CONVERGE** — RuntimeError: beam did not converge in 40 iterations at step 1
- `solver cpu/fp32 ne=8(dof=24) A2`: **NO_CONVERGE** — RuntimeError: beam did not converge in 40 iterations at step 1
- `solver cpu/fp32 ne=8(dof=24) A3-orig`: **UNSUPPORTED** — ValueError: repo solve_corotational_beam(legacy) requires CPU float64
- `solver cpu/fp32 ne=8(dof=24) A4-rev`: **NO_CONVERGE** — RuntimeError: beam did not converge in 40 iterations at step 1
- （其余 91 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c02.py --out results/C02 --devices cpu cuda --dtypes fp64 fp32 --reps 7 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C02
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 714
  rows_ok: 563
  rows_negative: 131
  compile_failures: 15
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.684e-07
```
