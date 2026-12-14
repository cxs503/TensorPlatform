# C20 — Nonlinear Added-Mass FSI Coupling & Monolithic Newton (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorPhysics` @ `33c1fafba429`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：451（OK=371, 异常/负面=64）
- FP64 全方法相对解析参考最大误差：`8.271e-11`

## 摘要 / Abstract
本目录记录 `C20` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C20` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（固定 `n=16` 即 `2n=32` 耦合 DOF，`beta=2.0, dt=0.025`，size=`n16_B=` 状态批量，默认 32..32768）：`A1-orig`/`A3-orig` 逐样本调用原仓 `AddedMassSystem.jacobian`（CPU FP64 only，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步批量解析 `(2n)×(2n)` 雅可比组装；`A4-rev/fwd` 与 `A5` 为 `vmap(jacrev/jacfwd)` 与 CUDA 编译版。
- `local_op_scalar`：自然标量残差能量 `0.5||R(z)||_2^2` 及其 `O(n^2)` 直接解析梯度 `A1g-opt = J^T R`（不显式组装稠密雅可比），与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 自由度档位，默认 `4, 16, 64, 128`，对应 `2n=8/32/128/256` 耦合未知数，`beta=2.0`，8 步至 `T=0.2`）：设备端整体牛顿求解器 `monolithic_step_dev` 严格保持原仓同一残差、L2 收敛判据（FP64 `tol=1e-10`, `max_iterations=80`, 12 步减半回溯及终态残差校验）；FP32 独立放宽至 `tol=1e-3, fd_step=2e-3`（不替代 FP64 验收）；原仓 `A1-orig`/`A3-orig` 在 CUDA/FP32 均诚实报 UNSUPPORTED。
- `coupling_regime`（CPU FP64，`n=16`，`beta=0.2, 2.0, 12.0`）：复现 `examples/adnum_c20.py` 的强附加质量耦合发散边界——无松弛分区法 `part-none` 在 `beta>=2.0` 触发 `CouplingFailure`，适配层将其诚实映射为 `NO_CONVERGE`（绝不伪造成功）；加速分区法 `part-aitken`/`part-iqn-ils` 以更高迭代开销收敛，而整体牛顿 `A1-opt`/`A4-rev` 全程稳定收敛至机器精度。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| coupling_regime | cpu/fp64 | n=16,beta=0.2 | — | — | 9.200ms (A1-opt) | — | — | 22.403ms (A4-rev) | — (—) | 2.44x | 2.44x | — | — |
| coupling_regime | cpu/fp64 | n=16,beta=2 | — | — | 9.524ms (A1-opt) | — | — | 24.494ms (A4-rev) | — (—) | 2.57x | 2.57x | — | — |
| coupling_regime | cpu/fp64 | n=16,beta=12 | — | — | 10.063ms (A1-opt) | — | — | 24.439ms (A4-rev) | — (—) | 2.43x | 2.43x | — | — |
| local_op | cpu/fp32 | n16_B=32 | 0.116ms | — | 0.156ms (A1-opt) | 16.128ms | 29.709ms | 5.987ms (A4-rev) | — (—) | 38.47x | 38.47x | 5.0x | — |
| local_op | cpu/fp32 | n16_B=256 | 0.132ms | — | 37.946ms (A1-opt) | 15.080ms | 0.250s | 0.127s (A4-rev) | — (—) | 3.35x | 3.35x | 2.0x | — |
| local_op | cpu/fp32 | n16_B=1024 | 5.991ms | — | 35.029ms (A1-opt) | 0.388s | 0.987s | 0.121s (A4-rev) | — (—) | 3.46x | 3.46x | 8.1x | — |
| local_op | cpu/fp32 | n16_B=4096 | 88.995ms | — | 83.026ms (A1-opt) | 7.039s | 4.011s | 0.215s (A4-rev) | — (—) | 2.59x | 2.59x | 18.6x | — |
| local_op | cpu/fp32 | n16_B=16384 | 0.101s | — | 91.632ms (A1-opt) | 6.967s | 15.914s | 0.278s (A4-rev) | — (—) | 3.03x | 3.03x | 57.3x | — |
| local_op | cpu/fp32 | n16_B=32768 | 86.995ms | — | 92.064ms (A1-opt) | 7.105s | 31.665s | 0.462s (A4-rev) | — (—) | 5.02x | 5.02x | 68.5x | — |
| local_op | cpu/fp64 | n16_B=32 | 0.105ms | 2.647ms | 0.165ms (A1-opt) | 11.539ms | 29.513ms | 6.036ms (A4-rev) | — (—) | 36.58x | 36.58x | 4.9x | — |
| local_op | cpu/fp64 | n16_B=256 | 0.139ms | 21.664ms | 29.480ms (A1-opt) | 17.355ms | 0.251s | 0.144s (A4-rev) | — (—) | 4.89x | 4.89x | 1.7x | — |
| local_op | cpu/fp64 | n16_B=1024 | 6.007ms | 84.098ms | 32.745ms (A1-opt) | 0.430s | 0.958s | 0.143s (A4-rev) | — (—) | 4.35x | 4.35x | 6.7x | — |
| local_op | cpu/fp64 | n16_B=4096 | 95.027ms | 0.361s | 66.231ms (A1-opt) | 7.109s | 3.886s | 0.304s (A4-rev) | — (—) | 4.59x | 4.59x | 12.8x | — |
| local_op | cpu/fp64 | n16_B=16384 | 91.035ms | 1.420s | 0.101s (A1-opt) | 7.055s | 15.820s | 0.418s (A4-rev) | — (—) | 4.12x | 4.12x | 37.8x | — |
| local_op | cpu/fp64 | n16_B=32768 | 0.101s | 2.854s | 0.132s (A1-opt) | 7.163s | 31.950s | 0.625s (A4-rev) | — (—) | 4.73x | 4.73x | 51.2x | — |
| local_op | cuda/fp32 | n16_B=32 | 0.236ms | — | 0.160ms (A1-opt-c) | 19.356ms | 0.111s | 2.461ms (A4-rev) | 73.3µs (A5) | 0.46x | 0.22x | 45.2x | 33.57x |
| local_op | cuda/fp32 | n16_B=256 | 0.230ms | — | 0.156ms (A1-opt-c) | 20.036ms | 0.552s | 2.470ms (A4-rev) | 90.9µs (A5) | 0.58x | 0.27x | 223.4x | 27.16x |
| local_op | cuda/fp32 | n16_B=1024 | 0.261ms | — | 0.159ms (A1-opt-c) | 19.521ms | 3.038s | 2.449ms (A4-rev) | 0.191ms (A5) | 1.20x | 0.54x | 1240.7x | 12.79x |
| local_op | cuda/fp32 | n16_B=4096 | 0.224ms | — | 0.164ms (A1-opt-c) | 19.777ms | 5.709s | 1.684ms (A4-rev) | 0.395ms (A5) | 2.41x | 1.15x | 3389.8x | 4.26x |
| local_op | cuda/fp32 | n16_B=16384 | 0.230ms | — | 0.381ms (A1-opt-c) | 21.756ms | 56.374s | 3.726ms (A4-rev) | 1.110ms (A5) | 2.91x | 2.80x | 15130.3x | 3.36x |
| local_op | cuda/fp32 | n16_B=32768 | 0.232ms | — | 0.535ms (A1-opt) | 23.692ms | 54.687s | 5.854ms (A4-rev) | 1.934ms (A5) | 3.61x | 3.61x | 9342.3x | 3.03x |
| local_op | cuda/fp64 | n16_B=32 | 0.424ms | — | 0.152ms (A1-opt-c) | 19.318ms | 93.327ms | 1.607ms (A4-rev) | 81.0µs (A5) | 0.53x | 0.24x | 58.1x | 19.85x |
| local_op | cuda/fp64 | n16_B=256 | 0.325ms | — | 0.160ms (A1-opt-c) | 19.521ms | 0.650s | 2.511ms (A4-rev) | 0.115ms (A5) | 0.72x | 0.31x | 258.7x | 21.78x |
| local_op | cuda/fp64 | n16_B=1024 | 0.228ms | — | 0.163ms (A1-opt-c) | 19.408ms | 2.625s | 1.845ms (A4-rev) | 0.274ms (A5) | 1.68x | 0.81x | 1422.8x | 6.73x |
| local_op | cuda/fp64 | n16_B=4096 | 0.228ms | — | 0.223ms (A1-opt-c) | 20.160ms | 11.169s | 2.657ms (A4-rev) | 0.591ms (A5) | 2.65x | 1.75x | 4203.8x | 4.49x |
| local_op | cuda/fp64 | n16_B=16384 | 0.251ms | — | 0.485ms (A1-opt) | 21.719ms | 38.994s | 5.759ms (A4-rev) | 1.792ms (A5) | 3.69x | 3.69x | 6770.6x | 3.21x |
| local_op | cuda/fp64 | n16_B=32768 | 0.343ms | — | 0.779ms (A1-opt) | 26.612ms | 105.824s | 10.584ms (A4-rev) | 3.605ms (A5) | 4.63x | 4.63x | 9998.4x | 2.94x |
| local_op_scalar | cpu/fp32 | n16_B=32 | 0.152ms | — | 0.179ms (A1g-opt) | — | — | 0.604ms (A4g-rev) | — (—) | 3.38x | 3.38x | — | — |
| local_op_scalar | cpu/fp32 | n16_B=256 | 0.175ms | — | 0.206ms (A1g-opt) | — | — | 0.676ms (A4g-rev) | — (—) | 3.28x | 3.28x | — | — |
| local_op_scalar | cpu/fp32 | n16_B=1024 | 13.432ms | — | 12.001ms (A1g-opt) | — | — | 18.986ms (A4g-rev) | — (—) | 1.58x | 1.58x | — | — |
| local_op_scalar | cpu/fp32 | n16_B=4096 | 97.998ms | — | 0.146s (A1g-opt) | — | — | 0.238s (A4g-rev) | — (—) | 1.63x | 1.63x | — | — |
| local_op_scalar | cpu/fp32 | n16_B=16384 | 0.111s | — | 0.144s (A1g-opt) | — | — | 0.236s (A4g-rev) | — (—) | 1.64x | 1.64x | — | — |
| local_op_scalar | cpu/fp32 | n16_B=32768 | 0.104s | — | 0.148s (A1g-opt) | — | — | 0.263s (A4g-rev) | — (—) | 1.78x | 1.78x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=32 | 0.135ms | — | 0.163ms (A1g-opt) | — | — | 0.573ms (A4g-rev) | — (—) | 3.52x | 3.52x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=256 | 0.177ms | — | 0.211ms (A1g-opt) | — | — | 0.694ms (A4g-rev) | — (—) | 3.28x | 3.28x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=1024 | 14.032ms | — | 11.994ms (A1g-opt) | — | — | 18.993ms (A4g-rev) | — (—) | 1.58x | 1.58x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=4096 | 97.992ms | — | 0.161s (A1g-opt) | — | — | 0.228s (A4g-rev) | — (—) | 1.41x | 1.41x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=16384 | 0.103s | — | 0.151s (A1g-opt) | — | — | 0.245s (A4g-rev) | — (—) | 1.63x | 1.63x | — | — |
| local_op_scalar | cpu/fp64 | n16_B=32768 | 0.107s | — | 0.140s (A1g-opt) | — | — | 0.230s (A4g-rev) | — (—) | 1.65x | 1.65x | — | — |
| local_op_scalar | cuda/fp32 | n16_B=32 | 0.285ms | — | 61.9µs (A1g-opt-c) | — | — | 1.187ms (A4g-rev) | 83.3µs (A5g-rev) | 1.35x | 0.24x | — | 14.26x |
| local_op_scalar | cuda/fp32 | n16_B=256 | 0.282ms | — | 60.2µs (A1g-opt-c) | — | — | 1.479ms (A4g-rev) | 82.6µs (A5g-rev) | 1.37x | 0.24x | — | 17.92x |
| local_op_scalar | cuda/fp32 | n16_B=1024 | 0.295ms | — | 61.9µs (A1g-opt-c) | — | — | 0.974ms (A4g-rev) | 84.8µs (A5g-rev) | 1.37x | 0.25x | — | 11.49x |
| local_op_scalar | cuda/fp32 | n16_B=4096 | 0.290ms | — | 65.4µs (A1g-opt-c) | — | — | 1.570ms (A4g-rev) | 93.9µs (A5g-rev) | 1.44x | 0.27x | — | 16.73x |
| local_op_scalar | cuda/fp32 | n16_B=16384 | 0.286ms | — | 87.1µs (A1g-opt-c) | — | — | 1.081ms (A4g-rev) | 0.142ms (A5g-rev) | 1.63x | 0.41x | — | 7.61x |
| local_op_scalar | cuda/fp32 | n16_B=32768 | 0.289ms | — | 0.159ms (A1g-opt-c) | — | — | 1.490ms (A4g-rev) | 0.271ms (A5g-rev) | 1.71x | 0.77x | — | 5.49x |
| local_op_scalar | cuda/fp64 | n16_B=32 | 0.284ms | — | 76.0µs (A1g-opt-c) | — | — | 1.556ms (A4g-rev) | 0.101ms (A5g-rev) | 1.33x | 0.29x | — | 15.35x |
| local_op_scalar | cuda/fp64 | n16_B=256 | 0.288ms | — | 75.2µs (A1g-opt-c) | — | — | 0.889ms (A4g-rev) | 0.102ms (A5g-rev) | 1.36x | 0.29x | — | 8.68x |
| local_op_scalar | cuda/fp64 | n16_B=1024 | 0.296ms | — | 77.2µs (A1g-opt-c) | — | — | 1.186ms (A4g-rev) | 0.106ms (A5g-rev) | 1.38x | 0.30x | — | 11.15x |
| local_op_scalar | cuda/fp64 | n16_B=4096 | 0.304ms | — | 98.6µs (A1g-opt-c) | — | — | 1.524ms (A4g-rev) | 0.142ms (A5g-rev) | 1.44x | 0.39x | — | 10.76x |
| local_op_scalar | cuda/fp64 | n16_B=16384 | 0.288ms | — | 0.239ms (A1g-opt-c) | — | — | 1.505ms (A4g-rev) | 0.367ms (A5g-rev) | 1.53x | 1.02x | — | 4.11x |
| local_op_scalar | cuda/fp64 | n16_B=32768 | 0.408ms | — | 0.360ms (A1g-opt-c) | — | — | 1.502ms (A4g-rev) | 0.761ms (A5g-rev) | 2.11x | 1.43x | — | 1.97x |
| solver | cpu/fp32 | n=4(2n=8,b=2.0) | — | — | 4.507ms (A1-opt) | 5.464ms | — | 11.710ms (A4-rev) | — (—) | 2.60x | 2.60x | — | — |
| solver | cpu/fp32 | n=16(2n=32,b=2.0) | — | — | 5.696ms (A1-opt) | 7.651ms | — | 12.722ms (A4-rev) | — (—) | 2.23x | 2.23x | — | — |
| solver | cpu/fp32 | n=64(2n=128,b=2.0) | — | — | 9.850ms (A1-opt) | 99.018ms | — | 54.066ms (A4-rev) | — (—) | 5.49x | 5.49x | — | — |
| solver | cpu/fp32 | n=128(2n=256,b=2.0) | — | — | 0.208s (A1-opt) | 0.604s | — | 0.289s (A4-fwd) | — (—) | 1.39x | 1.39x | — | — |
| solver | cpu/fp64 | n=4(2n=8,b=2.0) | — | 8.582ms | 6.749ms (A1-opt) | 8.143ms | 23.525ms | 20.987ms (A4-rev) | — (—) | 3.11x | 3.11x | 1.1x | — |
| solver | cpu/fp64 | n=16(2n=32,b=2.0) | — | 12.890ms | 9.157ms (A1-opt) | 12.416ms | 29.979ms | 24.644ms (A4-rev) | — (—) | 2.69x | 2.69x | 1.2x | — |
| solver | cpu/fp64 | n=64(2n=128,b=2.0) | — | 26.872ms | 13.811ms (A1-opt) | 0.208s | 0.107s | 0.106s (A4-rev) | — (—) | 7.67x | 7.67x | 1.0x | — |
| solver | cpu/fp64 | n=128(2n=256,b=2.0) | — | 0.372s | 66.305ms (A1-opt) | 0.631s | 0.582s | 0.219s (A4-fwd) | — (—) | 3.30x | 3.30x | 2.7x | — |
| solver | cuda/fp32 | n=4(2n=8,b=2.0) | — | — | 11.580ms (A1-opt-c) | 13.873ms | — | 26.569ms (A4-rev) | 11.886ms (A5) | 1.03x | 1.01x | — | 2.24x |
| solver | cuda/fp32 | n=16(2n=32,b=2.0) | — | — | 12.002ms (A1-opt-c) | 14.518ms | — | 26.631ms (A4-rev) | 11.934ms (A5) | 0.99x | 0.96x | — | 2.23x |
| solver | cuda/fp32 | n=64(2n=128,b=2.0) | — | — | 12.611ms (A1-opt-c) | 15.177ms | — | 26.191ms (A4-rev) | 13.104ms (A5) | 1.04x | 1.02x | — | 2.00x |
| solver | cuda/fp32 | n=128(2n=256,b=2.0) | — | — | 14.634ms (A1-opt-c) | 17.073ms | — | 28.978ms (A4-rev) | 15.002ms (A5) | 1.03x | 1.02x | — | 1.93x |
| solver | cuda/fp64 | n=4(2n=8,b=2.0) | — | — | 19.312ms (A1-opt-c) | 23.161ms | — | 57.991ms (A4-rev) | 19.886ms (A5) | 1.03x | 1.02x | — | 2.92x |
| solver | cuda/fp64 | n=16(2n=32,b=2.0) | — | — | 18.898ms (A1-opt-c) | 24.224ms | — | 52.581ms (A4-rev) | 19.537ms (A5) | 1.03x | 0.99x | — | 2.69x |
| solver | cuda/fp64 | n=64(2n=128,b=2.0) | — | — | 22.929ms (A1-opt-c) | 27.560ms | — | 57.975ms (A4-rev) | 23.699ms (A5) | 1.03x | 1.01x | — | 2.45x |
| solver | cuda/fp64 | n=128(2n=256,b=2.0) | — | — | 31.703ms (A1-opt-c) | 34.898ms | — | 60.021ms (A4-rev) | 31.707ms (A5) | 1.00x | 0.96x | — | 1.89x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | n16_B=32 | 0.152ms | 0.604ms | 3.96x | — | — | — |
| local_op_scalar | cpu/fp32 | n16_B=256 | 0.175ms | 0.676ms | 3.85x | — | — | — |
| local_op_scalar | cpu/fp32 | n16_B=1024 | 13.432ms | 18.986ms | 1.41x | — | — | — |
| local_op_scalar | cpu/fp32 | n16_B=4096 | 97.998ms | 0.238s | 2.43x | — | — | — |
| local_op_scalar | cpu/fp32 | n16_B=16384 | 0.111s | 0.236s | 2.13x | — | — | — |
| local_op_scalar | cpu/fp32 | n16_B=32768 | 0.104s | 0.263s | 2.53x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=32 | 0.135ms | 0.573ms | 4.26x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=256 | 0.177ms | 0.694ms | 3.93x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=1024 | 14.032ms | 18.993ms | 1.35x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=4096 | 97.992ms | 0.228s | 2.33x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=16384 | 0.103s | 0.245s | 2.38x | — | — | — |
| local_op_scalar | cpu/fp64 | n16_B=32768 | 0.107s | 0.230s | 2.15x | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=32 | 0.285ms | 1.187ms | 4.17x | 52.5µs | 83.3µs | 1.59x |
| local_op_scalar | cuda/fp32 | n16_B=256 | 0.282ms | 1.479ms | 5.25x | 52.3µs | 82.6µs | 1.58x |
| local_op_scalar | cuda/fp32 | n16_B=1024 | 0.295ms | 0.974ms | 3.31x | 53.2µs | 84.8µs | 1.59x |
| local_op_scalar | cuda/fp32 | n16_B=4096 | 0.290ms | 1.570ms | 5.41x | 57.4µs | 93.9µs | 1.64x |
| local_op_scalar | cuda/fp32 | n16_B=16384 | 0.286ms | 1.081ms | 3.78x | 78.7µs | 0.142ms | 1.81x |
| local_op_scalar | cuda/fp32 | n16_B=32768 | 0.289ms | 1.490ms | 5.16x | 0.133ms | 0.271ms | 2.04x |
| local_op_scalar | cuda/fp64 | n16_B=32 | 0.284ms | 1.556ms | 5.47x | 61.4µs | 0.101ms | 1.65x |
| local_op_scalar | cuda/fp64 | n16_B=256 | 0.288ms | 0.889ms | 3.08x | 61.6µs | 0.102ms | 1.66x |
| local_op_scalar | cuda/fp64 | n16_B=1024 | 0.296ms | 1.186ms | 4.01x | 64.0µs | 0.106ms | 1.66x |
| local_op_scalar | cuda/fp64 | n16_B=4096 | 0.304ms | 1.524ms | 5.02x | 84.1µs | 0.142ms | 1.69x |
| local_op_scalar | cuda/fp64 | n16_B=16384 | 0.288ms | 1.505ms | 5.22x | 0.183ms | 0.367ms | 2.00x |
| local_op_scalar | cuda/fp64 | n16_B=32768 | 0.408ms | 1.502ms | 3.69x | 0.285ms | 0.761ms | 2.67x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_op | fp32 | n16_B=32 | 0.156ms | 0.160ms | 0.97x | 5.987ms | 73.3µs | 81.68x | 2.12x | no |
| local_op | fp32 | n16_B=256 | 37.946ms | 0.156ms | 242.57x | 0.127s | 90.9µs | 1396.84x | 417.32x | no |
| local_op | fp32 | n16_B=1024 | 35.029ms | 0.159ms | 219.87x | 0.121s | 0.191ms | 633.72x | 182.99x | no |
| local_op | fp32 | n16_B=4096 | 83.026ms | 0.164ms | 507.06x | 0.215s | 0.395ms | 543.90x | 209.99x | no |
| local_op | fp32 | n16_B=16384 | 91.632ms | 0.381ms | 240.54x | 0.278s | 1.110ms | 250.34x | 82.58x | no |
| local_op | fp32 | n16_B=32768 | 92.064ms | 0.535ms | 171.96x | 0.462s | 1.934ms | 239.03x | 47.61x | no |
| local_op | fp64 | n16_B=32 | 0.165ms | 0.152ms | 1.09x | 6.036ms | 81.0µs | 74.54x | 2.04x | no |
| local_op | fp64 | n16_B=256 | 29.480ms | 0.160ms | 184.46x | 0.144s | 0.115ms | 1249.41x | 255.72x | no |
| local_op | fp64 | n16_B=1024 | 32.745ms | 0.163ms | 200.31x | 0.143s | 0.274ms | 520.03x | 119.45x | no |
| local_op | fp64 | n16_B=4096 | 66.231ms | 0.223ms | 296.49x | 0.304s | 0.591ms | 514.12x | 112.00x | no |
| local_op | fp64 | n16_B=16384 | 0.101s | 0.485ms | 209.09x | 0.418s | 1.792ms | 233.33x | 56.59x | no |
| local_op | fp64 | n16_B=32768 | 0.132s | 0.779ms | 169.44x | 0.625s | 3.605ms | 173.25x | 36.59x | no |
| local_op_scalar | fp32 | n16_B=32 | 0.179ms | 61.9µs | 2.89x | 0.604ms | 83.3µs | 7.25x | 2.15x | no |
| local_op_scalar | fp32 | n16_B=256 | 0.206ms | 60.2µs | 3.43x | 0.676ms | 82.6µs | 8.19x | 2.50x | no |
| local_op_scalar | fp32 | n16_B=1024 | 12.001ms | 61.9µs | 194.02x | 18.986ms | 84.8µs | 223.88x | 141.51x | no |
| local_op_scalar | fp32 | n16_B=4096 | 0.146s | 65.4µs | 2233.11x | 0.238s | 93.9µs | 2535.57x | 1555.58x | no |
| local_op_scalar | fp32 | n16_B=16384 | 0.144s | 87.1µs | 1653.94x | 0.236s | 0.142ms | 1661.21x | 1013.62x | no |
| local_op_scalar | fp32 | n16_B=32768 | 0.148s | 0.159ms | 931.24x | 0.263s | 0.271ms | 969.85x | 545.67x | no |
| local_op_scalar | fp64 | n16_B=32 | 0.163ms | 76.0µs | 2.15x | 0.573ms | 0.101ms | 5.66x | 1.61x | no |
| local_op_scalar | fp64 | n16_B=256 | 0.211ms | 75.2µs | 2.81x | 0.694ms | 0.102ms | 6.78x | 2.06x | no |
| local_op_scalar | fp64 | n16_B=1024 | 11.994ms | 77.2µs | 155.28x | 18.993ms | 0.106ms | 178.45x | 112.69x | no |
| local_op_scalar | fp64 | n16_B=4096 | 0.161s | 98.6µs | 1637.19x | 0.228s | 0.142ms | 1608.52x | 1138.68x | no |
| local_op_scalar | fp64 | n16_B=16384 | 0.151s | 0.239ms | 630.72x | 0.245s | 0.367ms | 668.28x | 410.97x | no |
| local_op_scalar | fp64 | n16_B=32768 | 0.140s | 0.360ms | 389.03x | 0.230s | 0.761ms | 302.70x | 183.96x | no |
| solver | fp32 | n=4(2n=8,b=2.0) | 4.507ms | 11.580ms | 0.39x | 11.710ms | 11.886ms | 0.99x | 0.38x | YES(GPU更慢) |
| solver | fp32 | n=16(2n=32,b=2.0) | 5.696ms | 12.002ms | 0.47x | 12.722ms | 11.934ms | 1.07x | 0.48x | YES(GPU更慢) |
| solver | fp32 | n=64(2n=128,b=2.0) | 9.850ms | 12.611ms | 0.78x | 54.066ms | 13.104ms | 4.13x | 0.75x | YES(GPU更慢) |
| solver | fp32 | n=128(2n=256,b=2.0) | 0.208s | 14.634ms | 14.24x | 0.289s | 15.002ms | 19.27x | 13.89x | no |
| solver | fp64 | n=4(2n=8,b=2.0) | 6.749ms | 19.312ms | 0.35x | 20.987ms | 19.886ms | 1.06x | 0.34x | YES(GPU更慢) |
| solver | fp64 | n=16(2n=32,b=2.0) | 9.157ms | 18.898ms | 0.48x | 24.644ms | 19.537ms | 1.26x | 0.47x | YES(GPU更慢) |
| solver | fp64 | n=64(2n=128,b=2.0) | 13.811ms | 22.929ms | 0.60x | 0.106s | 23.699ms | 4.47x | 0.58x | YES(GPU更慢) |
| solver | fp64 | n=128(2n=256,b=2.0) | 66.305ms | 31.703ms | 2.09x | 0.219s | 31.707ms | 6.89x | 2.09x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：10 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/n16_B=32/A1-opt-c | torch.compile(static) | OK | 0.145ms | 0.1s |  |
| local_op/fp32/n16_B=32/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/n16_B=32768/A1-opt-c | torch.compile(static) | OK | 0.687ms | 1.2s |  |
| local_op/fp32/n16_B=32768/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacrev), static) | OK | 0.227ms | 0.4s |  |
| local_op/fp32/n16_B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 71.3µs | 0.0s |  |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 89.3µs | 0.0s |  |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacrev), static) | OK | 2.092ms | 1.2s |  |
| local_op/fp32/n16_B=32768/A5 | cuda_graph(vmap(jacrev)) | OK | 5.045ms | 0.0s |  |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A5 | cuda_graph(vmap(jacfwd)) | OK | 6.141ms | 0.0s |  |
| local_op/fp64/n16_B=32/A1-opt-c | torch.compile(static) | OK | 0.224ms | 5.7s |  |
| local_op/fp64/n16_B=32/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/n16_B=32768/A1-opt-c | torch.compile(static) | OK | 1.199ms | 2.0s |  |
| local_op/fp64/n16_B=32768/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/n16_B=32/A5 | compile(vmap(jacrev), static) | OK | 0.214ms | 0.4s |  |
| local_op/fp64/n16_B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 78.8µs | 0.0s |  |
| local_op/fp64/n16_B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 96.9µs | 0.0s |  |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacrev), static) | OK | 3.899ms | 1.3s |  |
| local_op/fp64/n16_B=32768/A5 | cuda_graph(vmap(jacrev)) | OK | 9.820ms | 0.1s |  |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32768/A5 | cuda_graph(vmap(jacfwd)) | OK | 11.600ms | 0.1s |  |
| local_op_scalar/fp32/n16_B=32/A0g-c | torch.compile(static) | OK | 0.184ms | 0.1s |  |
| local_op_scalar/fp32/n16_B=32/A0g-c | cuda_graph | OK | 51.8µs | 0.0s |  |
| local_op_scalar/fp32/n16_B=32768/A0g-c | torch.compile(static) | OK | 0.202ms | 1.4s |  |
| local_op_scalar/fp32/n16_B=32768/A0g-c | cuda_graph | OK | 0.132ms | 0.0s |  |
| local_op_scalar/fp32/n16_B=32/A1g-opt-c | torch.compile(static) | OK | 0.203ms | 0.1s |  |
| local_op_scalar/fp32/n16_B=32/A1g-opt-c | cuda_graph | OK | 59.8µs | 0.0s |  |
| local_op_scalar/fp32/n16_B=32768/A1g-opt-c | torch.compile(static) | OK | 0.205ms | 0.6s |  |
| local_op_scalar/fp32/n16_B=32768/A1g-opt-c | cuda_graph | OK | 0.158ms | 0.0s |  |
| local_op_scalar/fp32/n16_B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.153ms | 0.1s |  |
| local_op_scalar/fp32/n16_B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 82.0µs | 0.0s |  |
| local_op_scalar/fp32/n16_B=32768/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.732ms | 1.3s |  |
| local_op_scalar/fp32/n16_B=32768/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.272ms | 0.0s |  |
| local_op_scalar/fp64/n16_B=32/A0g-c | torch.compile(static) | OK | 0.193ms | 0.1s |  |
| local_op_scalar/fp64/n16_B=32/A0g-c | cuda_graph | OK | 59.5µs | 0.0s |  |
| local_op_scalar/fp64/n16_B=32768/A0g-c | torch.compile(static) | OK | 0.279ms | 2.2s |  |
| local_op_scalar/fp64/n16_B=32768/A0g-c | cuda_graph | OK | 0.355ms | 0.0s |  |
| local_op_scalar/fp64/n16_B=32/A1g-opt-c | torch.compile(static) | OK | 0.207ms | 0.1s |  |
| local_op_scalar/fp64/n16_B=32/A1g-opt-c | cuda_graph | OK | 74.4µs | 0.0s |  |
| local_op_scalar/fp64/n16_B=32768/A1g-opt-c | torch.compile(static) | OK | 0.357ms | 0.6s |  |
| local_op_scalar/fp64/n16_B=32768/A1g-opt-c | cuda_graph | OK | 0.477ms | 0.0s |  |
| local_op_scalar/fp64/n16_B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.155ms | 0.1s |  |
| local_op_scalar/fp64/n16_B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 100.0µs | 0.0s |  |
| local_op_scalar/fp64/n16_B=32768/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.886ms | 1.8s |  |
| local_op_scalar/fp64/n16_B=32768/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.760ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 24 条）：
  - cuda [local_op/fp32/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 n16_B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=32 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=32 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=256 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=256 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=256 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=1024 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=1024 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=1024 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=4096 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=4096 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=4096 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp64 n16_B=16384 A3-orig`: **TIMEOUT** — single probe 17.25s > max_single=15s
- `local_op cpu/fp32 n16_B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=16384 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=16384 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=16384 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp64 n16_B=32768 A3-orig`: **TIMEOUT** — single probe 34.88s > max_single=15s
- `local_op cpu/fp32 n16_B=32768 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cpu/fp32 n16_B=32768 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=32768 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=32768 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32768 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32768 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `solver cpu/fp32 n=4(2n=8,b=2.0) A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.step is CPU FP64 only
- `solver cpu/fp32 n=4(2n=8,b=2.0) A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.step is CPU FP64 only
- （其余 24 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c20.py --out results/C20 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 32768
```

```text
TEST_RESULT:
  case: C20
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 451
  rows_ok: 371
  rows_negative: 64
  compile_failures: 24
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.271e-11
```
