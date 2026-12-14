# C06 — 相场脆性断裂非对称耦合切线 AD（TensorFEM） (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `2346ecd07554`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：658（OK=516, 异常/负面=122）
- FP64 全方法相对解析参考最大误差：`1.063e-12`

## 摘要 / Abstract
本目录记录 `C06` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C06` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c06.py`：二维 Q4 相场脆性断裂 `E=1000, ν=0.3, Gc=0.001, l=0.1, k_res=1e-6`，组装采用含 1/7 空洞单元与主/被动混合历史场的 `mixed_state`；求解器采用 7 步加载-卸载-再加载路径并核验均匀场损伤/应力解析解。
- `local_op`：单批次 `B` 个 12-DOF 单元 `[u(8), d(4)]` 的非对称切线 `∂r/∂q (B,12,12)`（`seed=42`，叠加 `0.002*xy` 拉伸偏置使所有高斯点避开 `tr(e)=0` 非光滑折点，确保 A2 中心差分与 ref-check 可稳定验证，同时保留主/被动历史场与空洞单元）。`A0` 为原仓 `element_response`，`A1-orig` 复刻原仓 CPU FP64 解析分块组装公式（CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为消除 `cplus/cminus` 4D 中间张量的融合闭式切线，`A3-orig` 为原仓 `element_jacobian(backend='ad')`，`A4-rev`/`A4-fwd`/`A5` 为结构化与编译 AD。
- `local_op_scalar`：因历史场 `drive=max(H,ψ+)` 使完整残差非变分（`K_du ≠ K_ud^T`），标量目标取自由能泛函 `Π(u,d)`。
- `assembly` 与 `solver`：`size` 为单元数 `E=n²`（总自由度 `3(n+1)²`），默认 5 档 `n ∈ {4, 8, 16, 24, 32}`（前 3 档与示例一致）。原仓 `assemble`/`PhaseFieldSolver` 使用 numpy/scipy `splu`（仅 CPU FP64）；设备端求解器复现原仓判据（`‖R_free‖₂ ≤ tol*ref` 或 `< abs_floor*max(1,ref)`、`max_iter=30`、6 步减半线搜索、损伤截断 `[0,1]` 与历史场更新），参考解取原仓 `analytic` 后端 CPU FP64 终态 `(u, d)`。
- FP32 组：求解器容差放宽为 `tol=1e-4, abs_floor=1e-5`（不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | n=4(E=16,dof=75) | — | — | 1.434ms (A1-opt) | 19.753ms | — | 6.398ms (A4-rev) | — (—) | 4.46x | 4.46x | — | — |
| assembly | cpu/fp32 | n=8(E=64,dof=243) | — | — | 3.195ms (A1-opt) | — | — | 33.976ms (A4-rev) | — (—) | 10.63x | 10.63x | — | — |
| assembly | cpu/fp32 | n=16(E=256,dof=867) | — | — | 48.994ms (A1-opt) | — | — | 0.232s (A4-rev) | — (—) | 4.73x | 4.73x | — | — |
| assembly | cpu/fp32 | n=24(E=576,dof=1875) | — | — | 0.115s (A1-opt) | — | — | 0.278s (A4-rev) | — (—) | 2.42x | 2.42x | — | — |
| assembly | cpu/fp32 | n=32(E=1024,dof=3267) | — | — | 0.125s (A1-opt) | — | — | 47.390ms (A4-fwd) | — (—) | 0.38x | 0.38x | — | — |
| assembly | cpu/fp64 | n=4(E=16,dof=75) | — | 6.018ms | 1.381ms (A1-opt) | 17.840ms | 8.057ms | 6.299ms (A4-rev) | — (—) | 4.56x | 4.56x | 1.3x | — |
| assembly | cpu/fp64 | n=8(E=64,dof=243) | — | 4.845ms | 5.979ms (A1-opt) | — | 32.958ms | 31.986ms (A4-rev) | — (—) | 5.35x | 5.35x | 1.0x | — |
| assembly | cpu/fp64 | n=16(E=256,dof=867) | — | 17.949ms | 52.888ms (A1-opt) | — | 0.201s | 13.177ms (A4-rev) | — (—) | 0.25x | 0.25x | 15.3x | — |
| assembly | cpu/fp64 | n=24(E=576,dof=1875) | — | 85.268ms | 0.112s (A1-opt) | — | 0.244s | 18.968ms (A4-rev) | — (—) | 0.17x | 0.17x | 12.9x | — |
| assembly | cpu/fp64 | n=32(E=1024,dof=3267) | — | 27.777ms | 0.130s (A1-opt) | — | 0.714s | 0.679s (A4-rev) | — (—) | 5.22x | 5.22x | 1.1x | — |
| assembly | cuda/fp32 | n=4(E=16,dof=75) | — | — | 1.750ms (A1-opt-c) | 37.923ms | — | 11.624ms (A4-rev) | 1.786ms (A5) | 1.02x | 0.68x | — | 6.51x |
| assembly | cuda/fp32 | n=8(E=64,dof=243) | — | — | 1.733ms (A1-opt-c) | — | — | 11.030ms (A4-rev) | 1.838ms (A5) | 1.06x | 0.70x | — | 6.00x |
| assembly | cuda/fp32 | n=16(E=256,dof=867) | — | — | 1.825ms (A1-opt-c) | — | — | 9.429ms (A4-rev) | 1.856ms (A5) | 1.02x | 0.70x | — | 5.08x |
| assembly | cuda/fp32 | n=24(E=576,dof=1875) | — | — | 1.928ms (A1-opt-c) | — | — | 13.552ms (A4-rev) | 1.951ms (A5) | 1.01x | 0.73x | — | 6.95x |
| assembly | cuda/fp32 | n=32(E=1024,dof=3267) | — | — | 2.213ms (A1-opt-c) | — | — | 10.941ms (A4-rev) | 2.081ms (A5) | 0.94x | 0.79x | — | 5.26x |
| assembly | cuda/fp64 | n=4(E=16,dof=75) | — | — | 1.754ms (A1-opt-c) | 38.062ms | — | 15.663ms (A4-rev) | 1.797ms (A5) | 1.02x | 0.34x | — | 8.71x |
| assembly | cuda/fp64 | n=8(E=64,dof=243) | — | — | 1.764ms (A1-opt-c) | — | — | 16.536ms (A4-rev) | 1.823ms (A5) | 1.03x | 0.66x | — | 9.07x |
| assembly | cuda/fp64 | n=16(E=256,dof=867) | — | — | 1.941ms (A1-opt-c) | — | — | 15.160ms (A4-rev) | 1.919ms (A5) | 0.99x | 0.73x | — | 7.90x |
| assembly | cuda/fp64 | n=24(E=576,dof=1875) | — | — | 2.128ms (A1-opt-c) | — | — | 12.085ms (A4-rev) | 2.068ms (A5) | 0.97x | 0.78x | — | 5.84x |
| assembly | cuda/fp64 | n=32(E=1024,dof=3267) | — | — | 2.288ms (A1-opt-c) | — | — | 14.937ms (A4-rev) | 2.454ms (A5) | 1.07x | 0.91x | — | 6.09x |
| local_op | cpu/fp32 | B=32 | 0.735ms | — | 1.359ms (A1-opt) | — | 0.112s | 24.965ms (A4-rev) | — (—) | 18.37x | 18.37x | 4.5x | — |
| local_op | cpu/fp32 | B=256 | 1.385ms | — | 17.997ms (A1-opt) | — | 0.912s | 0.206s (A4-rev) | — (—) | 11.45x | 11.45x | 4.4x | — |
| local_op | cpu/fp32 | B=1024 | 2.547ms | — | 5.600ms (A1-opt) | — | 3.649s | 14.217ms (A4-rev) | — (—) | 2.54x | 2.54x | 256.6x | — |
| local_op | cpu/fp32 | B=4096 | 0.102s | — | 0.335s (A1-opt) | — | 15.162s | 0.727s (A4-fwd) | — (—) | 2.17x | 2.17x | 20.8x | — |
| local_op | cpu/fp32 | B=16384 | 14.700ms | — | 0.880s (A1-opt) | — | 58.555s | 0.345s (A4-rev) | — (—) | 0.39x | 0.39x | 169.6x | — |
| local_op | cpu/fp32 | B=65536 | 18.720ms | — | 0.862s (A1-opt) | — | 234.489s | 1.410s (A4-fwd) | — (—) | 1.63x | 1.63x | 166.3x | — |
| local_op | cpu/fp32 | B=262144 | 89.303ms | — | 1.254s (A1-opt) | — | 921.154s | 3.050s (A4-rev) | — (—) | 2.43x | 2.43x | 302.0x | — |
| local_op | cpu/fp64 | B=32 | 0.673ms | 5.994ms | 1.332ms (A1-opt) | 17.433ms | 0.113s | 6.700ms (A4-rev) | — (—) | 5.03x | 5.03x | 16.9x | — |
| local_op | cpu/fp64 | B=256 | 1.370ms | 12.502ms | 33.077ms (A1-opt) | 34.790ms | 0.945s | 0.185s (A4-rev) | — (—) | 5.59x | 5.59x | 5.1x | — |
| local_op | cpu/fp64 | B=1024 | 18.921ms | 5.411ms | 5.125ms (A1-opt) | 0.384s | 3.638s | 37.218ms (A4-fwd) | — (—) | 7.26x | 7.26x | 97.8x | — |
| local_op | cpu/fp64 | B=4096 | 98.627ms | 0.282s | 0.346s (A1-opt) | 0.149s | 14.933s | 0.738s (A4-rev) | — (—) | 2.13x | 2.13x | 20.2x | — |
| local_op | cpu/fp64 | B=16384 | 11.453ms | 30.196ms | 29.088ms (A1-opt) | 6.215s | 58.576s | 0.187s (A4-rev) | — (—) | 6.43x | 6.43x | 313.3x | — |
| local_op | cpu/fp64 | B=65536 | 31.198ms | 0.309s | 0.944s (A1-opt) | 6.619s | 234.050s | 1.835s (A4-rev) | — (—) | 1.94x | 1.94x | 127.6x | — |
| local_op | cpu/fp64 | B=262144 | 0.577s | 1.286s | 0.806s (A1-opt) | — | 935.630s | 4.662s (A4-rev) | — (—) | 5.78x | 5.78x | 200.7x | — |
| local_op | cuda/fp32 | B=32 | 1.382ms | — | 0.255ms (A1-opt-c) | — | 0.374s | 13.550ms (A4-rev) | 0.311ms (A5) | 1.22x | 0.13x | 27.6x | 43.55x |
| local_op | cuda/fp32 | B=256 | 1.379ms | — | 0.327ms (A1-opt-c) | — | 3.321s | 12.211ms (A4-rev) | 0.358ms (A5) | 1.10x | 0.15x | 272.0x | 34.09x |
| local_op | cuda/fp32 | B=1024 | 1.373ms | — | 0.517ms (A1-opt-c) | — | 16.115s | 14.253ms (A4-rev) | 0.570ms (A5) | 1.10x | 0.24x | 1130.6x | 24.99x |
| local_op | cuda/fp32 | B=4096 | 1.387ms | — | 1.268ms (A1-opt-c) | — | 62.241s | 14.903ms (A4-rev) | 1.163ms (A5) | 0.92x | 0.42x | 4176.4x | 12.82x |
| local_op | cuda/fp32 | B=16384 | 1.443ms | — | 4.366ms (A1-opt-c) | — | 200.711s | 14.027ms (A4-rev) | 4.041ms (A5) | 0.93x | 0.69x | 14309.3x | 3.47x |
| local_op | cuda/fp32 | B=65536 | 2.477ms | — | 15.266ms (A1-opt-c) | — | 940.891s | 23.160ms (A4-rev) | 13.848ms (A5) | 0.91x | 0.71x | 40626.4x | 1.67x |
| local_op | cuda/fp32 | B=262144 | 7.692ms | — | 61.400ms (A1-opt-c) | — | 3555.828s | 75.795ms (A4-rev) | 55.462ms (A5) | 0.90x | 0.81x | 46913.6x | 1.37x |
| local_op | cuda/fp64 | B=32 | 1.349ms | — | 0.300ms (A1-opt-c) | 35.037ms | 0.367s | 12.575ms (A4-rev) | 0.347ms (A5) | 1.16x | 0.15x | 29.2x | 36.22x |
| local_op | cuda/fp64 | B=256 | 1.383ms | — | 0.437ms (A1-opt-c) | 34.764ms | 3.025s | 9.083ms (A4-rev) | 0.438ms (A5) | 1.00x | 0.19x | 333.0x | 20.73x |
| local_op | cuda/fp64 | B=1024 | 1.409ms | — | 0.798ms (A1-opt-c) | 34.037ms | 15.390s | 7.591ms (A4-rev) | 0.683ms (A5) | 0.86x | 0.29x | 2027.4x | 11.11x |
| local_op | cuda/fp64 | B=4096 | 1.375ms | — | 2.285ms (A1-opt-c) | 34.091ms | 50.378s | 14.625ms (A4-rev) | 1.688ms (A5) | 0.74x | 0.45x | 3444.7x | 8.66x |
| local_op | cuda/fp64 | B=16384 | 1.523ms | — | 8.561ms (A1-opt-c) | 35.963ms | 157.232s | 13.479ms (A4-rev) | 5.427ms (A5) | 0.63x | 0.54x | 11665.3x | 2.48x |
| local_op | cuda/fp64 | B=65536 | 3.001ms | — | 29.604ms (A1-opt-c) | 63.094ms | 651.295s | 33.025ms (A4-rev) | 20.828ms (A5) | 0.70x | 0.64x | 19721.3x | 1.59x |
| local_op | cuda/fp64 | B=262144 | 10.825ms | — | 0.118s (A1-opt-c) | 0.246s | 2732.558s | 0.118s (A4-rev) | 83.657ms (A5) | 0.71x | 0.65x | 23136.4x | 1.41x |
| local_op_scalar | cpu/fp32 | B=32 | 0.506ms | — | 0.573ms (A1g-opt) | — | — | 1.225ms (A4g-rev) | — (—) | 2.14x | 2.14x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 0.665ms | — | 0.877ms (A1g-opt) | — | — | 2.425ms (A4g-rev) | — (—) | 2.77x | 2.77x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 0.999ms | — | 9.142ms (A1g-opt) | — | — | 2.485ms (A4g-rev) | — (—) | 0.27x | 0.27x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 1.413ms | — | 2.653ms (A1g-opt) | — | — | 4.258ms (A4g-rev) | — (—) | 1.61x | 1.61x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.151s | — | 4.564ms (A1g-opt) | — | — | 6.933ms (A4g-rev) | — (—) | 1.52x | 1.52x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.275s | — | 0.456s (A1g-opt) | — | — | 17.964ms (A4g-rev) | — (—) | 0.04x | 0.04x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.267s | — | 0.498s (A1g-opt) | — | — | 0.749s (A4g-rev) | — (—) | 1.50x | 1.50x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.320ms | — | 0.528ms (A1g-opt) | — | — | 1.178ms (A4g-rev) | — (—) | 2.23x | 2.23x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.661ms | — | 0.892ms (A1g-opt) | — | — | 1.528ms (A4g-rev) | — (—) | 1.71x | 1.71x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 1.124ms | — | 2.030ms (A1g-opt) | — | — | 2.638ms (A4g-rev) | — (—) | 1.30x | 1.30x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 32.924ms | — | 77.988ms (A1g-opt) | — | — | 96.015ms (A4g-rev) | — (—) | 1.23x | 1.23x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.276s | — | 6.720ms (A1g-opt) | — | — | 9.012ms (A4g-rev) | — (—) | 1.34x | 1.34x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.292s | — | 0.428s (A1g-opt) | — | — | 27.494ms (A4g-rev) | — (—) | 0.06x | 0.06x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.105s | — | 0.248s (A1g-opt) | — | — | 0.298s (A4g-rev) | — (—) | 1.20x | 1.20x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.741ms | — | 0.148ms (A1g-opt-c) | — | — | 2.942ms (A4g-rev) | 0.202ms (A5g-rev) | 1.37x | 0.18x | — | 14.55x |
| local_op_scalar | cuda/fp32 | B=256 | 0.751ms | — | 0.153ms (A1g-opt-c) | — | — | 4.607ms (A4g-rev) | 0.207ms (A5g-rev) | 1.35x | 0.18x | — | 22.29x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.758ms | — | 0.165ms (A1g-opt-c) | — | — | 4.358ms (A4g-rev) | 0.212ms (A5g-rev) | 1.29x | 0.19x | — | 20.53x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.743ms | — | 0.215ms (A1g-opt-c) | — | — | 4.273ms (A4g-rev) | 0.240ms (A5g-rev) | 1.12x | 0.21x | — | 17.82x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.892ms | — | 0.454ms (A1g-opt-c) | — | — | 2.247ms (A4g-rev) | 0.371ms (A5g-rev) | 0.82x | 0.32x | — | 6.06x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.779ms | — | 1.325ms (A1g-opt-c) | — | — | 4.333ms (A4g-rev) | 1.036ms (A5g-rev) | 0.78x | 0.56x | — | 4.18x |
| local_op_scalar | cuda/fp32 | B=262144 | 1.667ms | — | 5.007ms (A1g-opt-c) | — | — | 3.968ms (A4g-rev) | 2.688ms (A5g-rev) | 0.54x | 0.46x | — | 1.48x |
| local_op_scalar | cuda/fp64 | B=32 | 0.729ms | — | 0.161ms (A1g-opt-c) | — | — | 4.266ms (A4g-rev) | 0.222ms (A5g-rev) | 1.38x | 0.20x | — | 19.22x |
| local_op_scalar | cuda/fp64 | B=256 | 0.751ms | — | 0.195ms (A1g-opt-c) | — | — | 4.215ms (A4g-rev) | 0.241ms (A5g-rev) | 1.23x | 0.21x | — | 17.51x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.733ms | — | 0.190ms (A1g-opt-c) | — | — | 4.410ms (A4g-rev) | 0.246ms (A5g-rev) | 1.30x | 0.22x | — | 17.89x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.739ms | — | 0.270ms (A1g-opt-c) | — | — | 4.343ms (A4g-rev) | 0.294ms (A5g-rev) | 1.09x | 0.26x | — | 14.79x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.738ms | — | 0.595ms (A1g-opt-c) | — | — | 4.391ms (A4g-rev) | 0.520ms (A5g-rev) | 0.87x | 0.44x | — | 8.44x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.825ms | — | 1.897ms (A1g-opt-c) | — | — | 3.706ms (A4g-rev) | 1.345ms (A5g-rev) | 0.71x | 0.54x | — | 2.76x |
| local_op_scalar | cuda/fp64 | B=262144 | 2.558ms | — | 6.228ms (A1g-opt-c) | — | — | 6.493ms (A4g-rev) | 3.636ms (A5g-rev) | 0.58x | 0.43x | — | 1.79x |
| solver | cpu/fp32 | n=4(E=16,dof=75) | — | — | 44.515ms (A1-opt) | — | — | 0.109s (A4-rev) | — (—) | 2.45x | 2.45x | — | — |
| solver | cpu/fp32 | n=8(E=64,dof=243) | — | — | 0.238s (A1-opt) | — | — | 0.562s (A4-rev) | — (—) | 2.36x | 2.36x | — | — |
| solver | cpu/fp32 | n=16(E=256,dof=867) | — | — | 0.127s (A1-opt) | — | — | 3.116s (A4-rev) | — (—) | 24.58x | 24.58x | — | — |
| solver | cpu/fp32 | n=24(E=576,dof=1875) | — | — | 0.907s (A1-opt) | — | — | 2.198s (A4-rev) | — (—) | 2.42x | 2.42x | — | — |
| solver | cpu/fp32 | n=32(E=1024,dof=3267) | — | — | 3.821s (A1-opt) | — | — | 4.694s (A4-rev) | — (—) | 1.23x | 1.23x | — | — |
| solver | cpu/fp64 | n=4(E=16,dof=75) | — | 72.022ms | 41.647ms (A1-opt) | 0.351s | 0.101s | 0.109s (A4-rev) | — (—) | 2.62x | 2.62x | 0.9x | — |
| solver | cpu/fp64 | n=8(E=64,dof=243) | — | 0.114s | 0.240s (A1-opt) | 0.762s | 0.393s | 0.391s (A4-fwd) | — (—) | 1.63x | 1.63x | 1.0x | — |
| solver | cpu/fp64 | n=16(E=256,dof=867) | — | 0.266s | 1.154s (A1-opt) | 1.759s | 0.244s | 2.976s (A4-rev) | — (—) | 2.58x | 2.58x | 0.1x | — |
| solver | cpu/fp64 | n=24(E=576,dof=1875) | — | 1.234s | 0.361s (A1-opt) | 7.499s | 3.296s | 0.812s (A4-fwd) | — (—) | 2.25x | 2.25x | 4.1x | — |
| solver | cpu/fp64 | n=32(E=1024,dof=3267) | — | 1.911s | 4.434s (A1-opt) | 13.342s | 8.083s | 5.402s (A4-fwd) | — (—) | 1.22x | 1.22x | 1.5x | — |
| solver | cuda/fp32 | n=4(E=16,dof=75) | — | — | 38.319ms (A1-opt-c) | — | — | 0.185s (A4-rev) | 39.694ms (A5) | 1.04x | 0.61x | — | 4.67x |
| solver | cuda/fp32 | n=8(E=64,dof=243) | — | — | 41.002ms (A1-opt-c) | — | — | 0.260s (A4-rev) | 40.703ms (A5) | 0.99x | 0.59x | — | 6.39x |
| solver | cuda/fp32 | n=16(E=256,dof=867) | — | — | 48.372ms (A1-opt-c) | — | — | 0.194s (A4-rev) | 48.967ms (A5) | 1.01x | 0.65x | — | 3.97x |
| solver | cuda/fp32 | n=24(E=576,dof=1875) | — | — | 63.238ms (A1-opt-c) | — | — | 0.238s (A4-rev) | 63.655ms (A5) | 1.01x | 0.69x | — | 3.74x |
| solver | cuda/fp32 | n=32(E=1024,dof=3267) | — | — | 92.678ms (A1-opt-c) | — | — | 0.296s (A4-rev) | 91.195ms (A5) | 0.98x | 0.79x | — | 3.24x |
| solver | cuda/fp64 | n=4(E=16,dof=75) | — | — | 38.442ms (A1-opt-c) | 0.628s | — | 0.281s (A4-rev) | 39.608ms (A5) | 1.03x | 0.61x | — | 7.09x |
| solver | cuda/fp64 | n=8(E=64,dof=243) | — | — | 41.618ms (A1-opt-c) | 0.624s | — | 0.184s (A4-rev) | 42.961ms (A5) | 1.03x | 0.64x | — | 4.28x |
| solver | cuda/fp64 | n=16(E=256,dof=867) | — | — | 61.265ms (A1-opt-c) | 0.668s | — | 0.221s (A4-rev) | 62.967ms (A5) | 1.03x | 0.68x | — | 3.51x |
| solver | cuda/fp64 | n=24(E=576,dof=1875) | — | — | 0.125s (A1-opt-c) | 0.856s | — | 0.230s (A4-rev) | 0.126s (A5) | 1.01x | 0.85x | — | 1.82x |
| solver | cuda/fp64 | n=32(E=1024,dof=3267) | — | — | 0.321s (A1-opt-c) | 1.131s | — | 0.469s (A4-rev) | 0.324s (A5) | 1.01x | 0.94x | — | 1.45x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 0.506ms | 1.225ms | 2.42x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 0.665ms | 2.425ms | 3.64x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 0.999ms | 2.485ms | 2.49x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 1.413ms | 4.258ms | 3.01x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 0.151s | 6.933ms | 0.05x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.275s | 17.964ms | 0.07x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.267s | 0.749s | 2.80x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.320ms | 1.178ms | 3.68x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 0.661ms | 1.528ms | 2.31x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 1.124ms | 2.638ms | 2.35x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 32.924ms | 96.015ms | 2.92x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 0.276s | 9.012ms | 0.03x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.292s | 27.494ms | 0.09x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.105s | 0.298s | 2.85x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.741ms | 2.942ms | 3.97x | 0.121ms | 0.202ms | 1.68x |
| local_op_scalar | cuda/fp32 | B=256 | 0.751ms | 4.607ms | 6.13x | 0.123ms | 0.207ms | 1.68x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.758ms | 4.358ms | 5.75x | 0.125ms | 0.212ms | 1.69x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.743ms | 4.273ms | 5.75x | 0.136ms | 0.240ms | 1.76x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.892ms | 2.247ms | 2.52x | 0.196ms | 0.371ms | 1.89x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.779ms | 4.333ms | 5.56x | 0.517ms | 1.036ms | 2.01x |
| local_op_scalar | cuda/fp32 | B=262144 | 1.667ms | 3.968ms | 2.38x | 1.235ms | 2.688ms | 2.18x |
| local_op_scalar | cuda/fp64 | B=32 | 0.729ms | 4.266ms | 5.85x | 0.128ms | 0.222ms | 1.73x |
| local_op_scalar | cuda/fp64 | B=256 | 0.751ms | 4.215ms | 5.61x | 0.135ms | 0.241ms | 1.78x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.733ms | 4.410ms | 6.02x | 0.140ms | 0.246ms | 1.76x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.739ms | 4.343ms | 5.88x | 0.164ms | 0.294ms | 1.79x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.738ms | 4.391ms | 5.95x | 0.281ms | 0.520ms | 1.85x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.825ms | 3.706ms | 4.49x | 0.904ms | 1.345ms | 1.49x |
| local_op_scalar | cuda/fp64 | B=262144 | 2.558ms | 6.493ms | 2.54x | 1.876ms | 3.636ms | 1.94x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | n=4(E=16,dof=75) | 1.434ms | 1.750ms | 0.82x | 6.398ms | 1.786ms | 3.58x | 0.80x | YES(GPU更慢) |
| assembly | fp32 | n=8(E=64,dof=243) | 3.195ms | 1.733ms | 1.84x | 33.976ms | 1.838ms | 18.49x | 1.74x | no |
| assembly | fp32 | n=16(E=256,dof=867) | 48.994ms | 1.825ms | 26.84x | 0.232s | 1.856ms | 124.91x | 26.39x | no |
| assembly | fp32 | n=24(E=576,dof=1875) | 0.115s | 1.928ms | 59.65x | 0.278s | 1.951ms | 142.49x | 58.95x | no |
| assembly | fp32 | n=32(E=1024,dof=3267) | 0.125s | 2.213ms | 56.34x | 47.390ms | 2.081ms | 22.77x | 59.91x | no |
| assembly | fp64 | n=4(E=16,dof=75) | 1.381ms | 1.754ms | 0.79x | 6.299ms | 1.797ms | 3.50x | 0.77x | YES(GPU更慢) |
| assembly | fp64 | n=8(E=64,dof=243) | 5.979ms | 1.764ms | 3.39x | 31.986ms | 1.823ms | 17.55x | 3.28x | no |
| assembly | fp64 | n=16(E=256,dof=867) | 52.888ms | 1.941ms | 27.25x | 13.177ms | 1.919ms | 6.87x | 27.56x | no |
| assembly | fp64 | n=24(E=576,dof=1875) | 0.112s | 2.128ms | 52.73x | 18.968ms | 2.068ms | 9.17x | 54.26x | no |
| assembly | fp64 | n=32(E=1024,dof=3267) | 0.130s | 2.288ms | 56.83x | 0.679s | 2.454ms | 276.73x | 53.00x | no |
| local_op | fp32 | B=32 | 1.359ms | 0.255ms | 5.32x | 24.965ms | 0.311ms | 80.25x | 4.37x | no |
| local_op | fp32 | B=256 | 17.997ms | 0.327ms | 55.06x | 0.206s | 0.358ms | 575.23x | 50.25x | no |
| local_op | fp32 | B=1024 | 5.600ms | 0.517ms | 10.83x | 14.217ms | 0.570ms | 24.93x | 9.82x | no |
| local_op | fp32 | B=4096 | 0.335s | 1.268ms | 264.11x | 0.727s | 1.163ms | 625.44x | 288.12x | no |
| local_op | fp32 | B=16384 | 0.880s | 4.366ms | 201.53x | 0.345s | 4.041ms | 85.42x | 217.79x | no |
| local_op | fp32 | B=65536 | 0.862s | 15.266ms | 56.49x | 1.410s | 13.848ms | 101.81x | 62.28x | no |
| local_op | fp32 | B=262144 | 1.254s | 61.400ms | 20.43x | 3.050s | 55.462ms | 55.00x | 22.62x | no |
| local_op | fp64 | B=32 | 1.332ms | 0.300ms | 4.44x | 6.700ms | 0.347ms | 19.30x | 3.84x | no |
| local_op | fp64 | B=256 | 33.077ms | 0.437ms | 75.75x | 0.185s | 0.438ms | 422.10x | 75.47x | no |
| local_op | fp64 | B=1024 | 5.125ms | 0.798ms | 6.42x | 37.218ms | 0.683ms | 54.46x | 7.50x | no |
| local_op | fp64 | B=4096 | 0.346s | 2.285ms | 151.45x | 0.738s | 1.688ms | 437.28x | 204.95x | no |
| local_op | fp64 | B=16384 | 29.088ms | 8.561ms | 3.40x | 0.187s | 5.427ms | 34.45x | 5.36x | no |
| local_op | fp64 | B=65536 | 0.944s | 29.604ms | 31.90x | 1.835s | 20.828ms | 88.09x | 45.33x | no |
| local_op | fp64 | B=262144 | 0.806s | 0.118s | 6.84x | 4.662s | 83.657ms | 55.73x | 9.64x | no |
| local_op_scalar | fp32 | B=32 | 0.573ms | 0.148ms | 3.88x | 1.225ms | 0.202ms | 6.06x | 2.83x | no |
| local_op_scalar | fp32 | B=256 | 0.877ms | 0.153ms | 5.72x | 2.425ms | 0.207ms | 11.73x | 4.24x | no |
| local_op_scalar | fp32 | B=1024 | 9.142ms | 0.165ms | 55.56x | 2.485ms | 0.212ms | 11.71x | 43.06x | no |
| local_op_scalar | fp32 | B=4096 | 2.653ms | 0.215ms | 12.34x | 4.258ms | 0.240ms | 17.76x | 11.06x | no |
| local_op_scalar | fp32 | B=16384 | 4.564ms | 0.454ms | 10.05x | 6.933ms | 0.371ms | 18.70x | 12.31x | no |
| local_op_scalar | fp32 | B=65536 | 0.456s | 1.325ms | 344.06x | 17.964ms | 1.036ms | 17.34x | 440.09x | no |
| local_op_scalar | fp32 | B=262144 | 0.498s | 5.007ms | 99.38x | 0.749s | 2.688ms | 278.50x | 185.11x | no |
| local_op_scalar | fp64 | B=32 | 0.528ms | 0.161ms | 3.29x | 1.178ms | 0.222ms | 5.31x | 2.38x | no |
| local_op_scalar | fp64 | B=256 | 0.892ms | 0.195ms | 4.57x | 1.528ms | 0.241ms | 6.35x | 3.71x | no |
| local_op_scalar | fp64 | B=1024 | 2.030ms | 0.190ms | 10.68x | 2.638ms | 0.246ms | 10.70x | 8.24x | no |
| local_op_scalar | fp64 | B=4096 | 77.988ms | 0.270ms | 288.69x | 96.015ms | 0.294ms | 326.99x | 265.60x | no |
| local_op_scalar | fp64 | B=16384 | 6.720ms | 0.595ms | 11.30x | 9.012ms | 0.520ms | 17.33x | 12.92x | no |
| local_op_scalar | fp64 | B=65536 | 0.428s | 1.897ms | 225.67x | 27.494ms | 1.345ms | 20.44x | 318.23x | no |
| local_op_scalar | fp64 | B=262144 | 0.248s | 6.228ms | 39.85x | 0.298s | 3.636ms | 82.08x | 68.26x | no |
| solver | fp32 | n=4(E=16,dof=75) | 44.515ms | 38.319ms | 1.16x | 0.109s | 39.694ms | 2.75x | 1.12x | no |
| solver | fp32 | n=8(E=64,dof=243) | 0.238s | 41.002ms | 5.80x | 0.562s | 40.703ms | 13.80x | 5.85x | no |
| solver | fp32 | n=16(E=256,dof=867) | 0.127s | 48.372ms | 2.62x | 3.116s | 48.967ms | 63.64x | 2.59x | no |
| solver | fp32 | n=24(E=576,dof=1875) | 0.907s | 63.238ms | 14.34x | 2.198s | 63.655ms | 34.54x | 14.24x | no |
| solver | fp32 | n=32(E=1024,dof=3267) | 3.821s | 92.678ms | 41.23x | 4.694s | 91.195ms | 51.47x | 41.90x | no |
| solver | fp64 | n=4(E=16,dof=75) | 41.647ms | 38.442ms | 1.08x | 0.109s | 39.608ms | 2.76x | 1.05x | no |
| solver | fp64 | n=8(E=64,dof=243) | 0.240s | 41.618ms | 5.76x | 0.391s | 42.961ms | 9.11x | 5.58x | no |
| solver | fp64 | n=16(E=256,dof=867) | 1.154s | 61.265ms | 18.84x | 2.976s | 62.967ms | 47.27x | 18.33x | no |
| solver | fp64 | n=24(E=576,dof=1875) | 0.361s | 0.125s | 2.88x | 0.812s | 0.126s | 6.42x | 2.85x | no |
| solver | fp64 | n=32(E=1024,dof=3267) | 4.434s | 0.321s | 13.80x | 5.402s | 0.324s | 16.69x | 13.70x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 90 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| asm_a1/fp32/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.460ms | 3.3s |  |
| asm_a1/fp32/n=16(E=256,dof=867) | cuda_graph | OK | 0.333ms | 0.0s |  |
| asm_a1/fp32/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.474ms | 3.8s |  |
| asm_a1/fp32/n=24(E=576,dof=1875) | cuda_graph | OK | 0.422ms | 0.0s |  |
| asm_a1/fp32/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.471ms | 3.4s |  |
| asm_a1/fp32/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.543ms | 0.0s |  |
| asm_a1/fp32/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.460ms | 0.4s |  |
| asm_a1/fp32/n=4(E=16,dof=75) | cuda_graph | OK | 0.258ms | 0.0s |  |
| asm_a1/fp32/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.462ms | 3.5s |  |
| asm_a1/fp32/n=8(E=64,dof=243) | cuda_graph | OK | 0.269ms | 0.0s |  |
| asm_a1/fp64/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.471ms | 3.6s |  |
| asm_a1/fp64/n=16(E=256,dof=867) | cuda_graph | OK | 0.442ms | 0.0s |  |
| asm_a1/fp64/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.490ms | 3.8s |  |
| asm_a1/fp64/n=24(E=576,dof=1875) | cuda_graph | OK | 0.617ms | 0.0s |  |
| asm_a1/fp64/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.554ms | 3.6s |  |
| asm_a1/fp64/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.841ms | 0.0s |  |
| asm_a1/fp64/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.693ms | 3.1s |  |
| asm_a1/fp64/n=4(E=16,dof=75) | cuda_graph | OK | 0.298ms | 0.0s |  |
| asm_a1/fp64/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.461ms | 3.6s |  |
| asm_a1/fp64/n=8(E=64,dof=243) | cuda_graph | OK | 0.315ms | 0.0s |  |
| asm_a5_rev/fp32/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.681ms | 4.0s |  |
| asm_a5_rev/fp32/n=16(E=256,dof=867) | cuda_graph | OK | 0.365ms | 0.0s |  |
| asm_a5_rev/fp32/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.677ms | 5.1s |  |
| asm_a5_rev/fp32/n=24(E=576,dof=1875) | cuda_graph | OK | 0.437ms | 0.0s |  |
| asm_a5_rev/fp32/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.676ms | 4.0s |  |
| asm_a5_rev/fp32/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.546ms | 0.0s |  |
| asm_a5_rev/fp32/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.659ms | 0.9s |  |
| asm_a5_rev/fp32/n=4(E=16,dof=75) | cuda_graph | OK | 0.313ms | 0.0s |  |
| asm_a5_rev/fp32/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.667ms | 5.0s |  |
| asm_a5_rev/fp32/n=8(E=64,dof=243) | cuda_graph | OK | 0.388ms | 0.0s |  |
| asm_a5_rev/fp64/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.663ms | 4.1s |  |
| asm_a5_rev/fp64/n=16(E=256,dof=867) | cuda_graph | OK | 0.443ms | 0.0s |  |
| asm_a5_rev/fp64/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.679ms | 5.1s |  |
| asm_a5_rev/fp64/n=24(E=576,dof=1875) | cuda_graph | OK | 0.568ms | 0.0s |  |
| asm_a5_rev/fp64/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.679ms | 4.1s |  |
| asm_a5_rev/fp64/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.744ms | 0.0s |  |
| asm_a5_rev/fp64/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.661ms | 5.1s |  |
| asm_a5_rev/fp64/n=4(E=16,dof=75) | cuda_graph | OK | 0.344ms | 0.0s |  |
| asm_a5_rev/fp64/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.658ms | 5.2s |  |
| asm_a5_rev/fp64/n=8(E=64,dof=243) | cuda_graph | OK | 0.368ms | 0.0s |  |
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.470ms | 0.4s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.252ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 61.068ms | 3.4s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 69.364ms | 0.3s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.655ms | 0.9s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.311ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.397ms | 0.1s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 55.266ms | 5.7s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 75.426ms | 0.4s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.102s | 0.5s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.467ms | 3.0s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.297ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.118s | 4.5s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.131s | 0.6s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.642ms | 1.1s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.345ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.430ms | 0.1s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 83.329ms | 5.8s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 0.120s | 0.6s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.159s | 0.7s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.225ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.117ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 1.377ms | 4.1s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 1.846ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.391ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.145ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 5.011ms | 1.8s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 6.155ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.460ms | 0.2s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.198ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.836ms | 3.3s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 4.116ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.229ms | 0.2s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.126ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 1.881ms | 4.3s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 3.288ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.392ms | 0.2s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.159ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 6.209ms | 1.7s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 8.541ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.490ms | 0.2s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.220ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 3.961ms | 3.4s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 6.799ms | 0.0s |  |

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
- `local_op cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.071e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.071e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.131e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.131e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=1.181e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=1.181e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=1.138e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.056s)
- `local_op cuda/fp64 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=1.138e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.238e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.267s)
- `local_op cuda/fp64 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.238e-01 > tol=1.0e-01
- `local_op cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=1.166e-01 > tol=1.0e-01; reps reduced 5->1 (single=8.863s)
- `local_op cuda/fp64 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=1.166e-01 > tol=1.0e-01
- `local_op cpu/fp64 B=262144 A2`: **TIMEOUT** — single probe 15.13s > max_single=15s
- `local_op cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cpu/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=1.240e-01 > tol=1.0e-01; reps reduced 5->1 (single=11.693s)
- `local_op cuda/fp64 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=1.240e-01 > tol=1.0e-01
- `assembly cpu/fp32 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(analytic) requires CPU float64
- `assembly cpu/fp32 n=4(E=16,dof=75) A3-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(ad) requires CPU float64
- `solver cpu/fp32 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(analytic) requires CPU float64
- `solver cpu/fp32 n=4(E=16,dof=75) A2`: **NO_CONVERGE** — RuntimeError: phase-field Newton did not converge at amp=0.0016
- （其余 82 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c06.py --out results/C06 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C06
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 658
  rows_ok: 516
  rows_negative: 122
  compile_failures: 14
  ref_check_failed: 0
  fp64_fail_acc_rows: 8
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 1.063e-12
```
