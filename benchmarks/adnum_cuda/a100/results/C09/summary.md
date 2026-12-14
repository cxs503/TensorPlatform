# C09 — 3D Periodic MAC Navier-Stokes Implicit Midpoint Newton-GMRES (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFVM` @ `f8952c348c82`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：308（OK=262, 异常/负面=36）
- FP64 全方法相对解析参考最大误差：`1.692e-11`

## 摘要 / Abstract
本目录记录 `C09` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C09` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为独立 3D MAC 双控制体对流通量模板样本数（输入 `(B,12)` -> 3×3 面对流通量），评测 A0–A5 方向导数、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；
- `field_jvp`：`size=3*N^3` 为 `N×N×N` 周期交错网格面速度自由度（`N=4/8/12/16/24`，含 `scripts/adnum_c09.py` 全部档位）；原仓 `NewtonMACSolver.residual_action` 强制 CPU FP64，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；`A1-opt`/`A4`/`A5` 采用纯函数式 3D 模板 + `torch.fft.fftn/ifftn` 投影（无原地切片写入与主机同步），`A5` 依次尝试整段编译与「编译 3D 模板 JVP + eager FFT」两候选；
- `solver`：`size=3*N^3`，完整 3 步隐式中点推进（`dt=0.05, nu=0.05`，含 Picard 固定点基线 `A0`）；原仓 `step_newton` 依赖 CPU FP64 与 scipy GMRES，CUDA/FP32 下 `A1-orig`/`A4-orig` 如实 `UNSUPPORTED`；
- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-12`、上限 100 步、12 次折半线搜索；右预处理 Givens GMRES(30) + 亥姆霍兹 FFT 预处理，判据 `||b-Ax||_2 <= max(1e-9*||b||_2, 1e-14)`，最多 10 次重启）；FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-4, atol=1e-5` 并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| field_jvp | cuda/fp32 | N=4(dof=192) | 2.174ms | — | 2.914ms (A1-opt) | 4.057ms | — | 32.356ms (A4) | 0.747ms (A5) | 0.26x | 0.26x | — | 43.29x |
| field_jvp | cuda/fp32 | N=8(dof=1536) | 2.207ms | — | 2.907ms (A1-opt) | 4.130ms | — | 32.262ms (A4) | 0.764ms (A5) | 0.26x | 0.26x | — | 42.21x |
| field_jvp | cuda/fp32 | N=12(dof=5184) | 2.201ms | — | 3.008ms (A1-opt) | 4.139ms | — | 32.418ms (A4) | 0.771ms (A5) | 0.26x | 0.26x | — | 42.06x |
| field_jvp | cuda/fp32 | N=16(dof=12288) | 2.208ms | — | 2.911ms (A1-opt) | 4.124ms | — | 32.337ms (A4) | 0.763ms (A5) | 0.26x | 0.26x | — | 42.39x |
| field_jvp | cuda/fp32 | N=24(dof=41472) | 2.187ms | — | 2.910ms (A1-opt) | 4.133ms | — | 37.988ms (A4) | 0.766ms (A5) | 0.26x | 0.26x | — | 49.59x |
| field_jvp | cuda/fp64 | N=4(dof=192) | 2.163ms | — | 2.825ms (A1-opt) | 4.016ms | — | 30.300ms (A4) | 0.718ms (A5) | 0.25x | 0.25x | — | 42.20x |
| field_jvp | cuda/fp64 | N=8(dof=1536) | 2.669ms | — | 2.898ms (A1-opt) | 4.047ms | — | 32.324ms (A4) | 0.726ms (A5) | 0.25x | 0.25x | — | 44.50x |
| field_jvp | cuda/fp64 | N=12(dof=5184) | 2.199ms | — | 2.896ms (A1-opt) | 4.072ms | — | 32.308ms (A4) | 0.744ms (A5) | 0.26x | 0.26x | — | 43.41x |
| field_jvp | cuda/fp64 | N=16(dof=12288) | 2.212ms | — | 2.906ms (A1-opt) | 4.110ms | — | 33.054ms (A4) | 0.743ms (A5) | 0.26x | 0.26x | — | 44.48x |
| field_jvp | cuda/fp64 | N=24(dof=41472) | 2.225ms | — | 4.358ms (A1-opt) | 4.130ms | — | 33.215ms (A4) | 0.769ms (A5) | 0.18x | 0.18x | — | 43.20x |
| local_jvp | cuda/fp32 | B=32 | 91.7µs | — | 63.2µs (A1-opt-c) | 0.455ms | 38.428ms | 1.403ms (A4) | 56.6µs (A5) | 0.89x | 0.34x | 27.4x | 24.81x |
| local_jvp | cuda/fp32 | B=256 | 91.0µs | — | 67.5µs (A1-opt-c) | 0.447ms | 0.307s | 1.406ms (A4) | 86.7µs (A5) | 1.28x | 0.52x | 218.5x | 16.22x |
| local_jvp | cuda/fp32 | B=1024 | 93.3µs | — | 89.2µs (A1-opt-c) | 0.459ms | 1.225s | 1.413ms (A4) | 87.9µs (A5) | 0.99x | 0.52x | 867.1x | 16.08x |
| local_jvp | cuda/fp32 | B=4096 | 93.2µs | — | 71.8µs (A1-opt-c) | 0.462ms | 4.947s | 1.447ms (A4) | 93.5µs (A5) | 1.30x | 0.54x | 3418.9x | 15.48x |
| local_jvp | cuda/fp32 | B=16384 | 0.127ms | — | 54.2µs (A1-opt-c) | 0.471ms | 19.913s | 1.436ms (A4) | 0.101ms (A5) | 1.86x | 0.20x | 13868.5x | 14.24x |
| local_jvp | cuda/fp32 | B=65536 | 92.8µs | — | 93.4µs (A1-opt-c) | 0.463ms | 80.630s | 1.466ms (A4) | 0.138ms (A5) | 1.47x | 0.80x | 55010.0x | 10.66x |
| local_jvp | cuda/fp32 | B=262144 | 0.148ms | — | 0.164ms (A1-opt-c) | 1.292ms | 324.960s | 1.463ms (A4) | 0.138ms (A5) | 0.84x | 0.47x | 222136.7x | 10.60x |
| local_jvp | cuda/fp64 | B=32 | 89.0µs | — | 0.107ms (A1-opt-c) | 0.447ms | 37.439ms | 1.373ms (A4) | 82.8µs (A5) | 0.77x | 0.50x | 27.3x | 16.59x |
| local_jvp | cuda/fp64 | B=256 | 92.7µs | — | 70.6µs (A1-opt-c) | 0.456ms | 0.304s | 1.398ms (A4) | 61.8µs (A5) | 0.88x | 0.37x | 217.0x | 22.61x |
| local_jvp | cuda/fp64 | B=1024 | 92.4µs | — | 88.5µs (A1-opt-c) | 0.450ms | 1.212s | 1.392ms (A4) | 90.1µs (A5) | 1.02x | 0.54x | 870.9x | 15.44x |
| local_jvp | cuda/fp64 | B=4096 | 93.8µs | — | 54.0µs (A1-opt-c) | 0.452ms | 4.906s | 1.423ms (A4) | 97.4µs (A5) | 1.80x | 0.20x | 3448.7x | 14.61x |
| local_jvp | cuda/fp64 | B=16384 | 91.6µs | — | 95.0µs (A1-opt-c) | 0.472ms | 19.629s | 1.446ms (A4) | 73.6µs (A5) | 0.77x | 0.43x | 13571.1x | 19.66x |
| local_jvp | cuda/fp64 | B=65536 | 95.8µs | — | 96.9µs (A1-opt-c) | 0.463ms | 79.791s | 1.444ms (A4) | 0.135ms (A5) | 1.40x | 0.73x | 55272.3x | 10.67x |
| local_jvp | cuda/fp64 | B=262144 | 0.195ms | — | 0.130ms (A1-opt-c) | 1.002ms | 321.623s | 1.489ms (A4) | 0.385ms (A5) | 2.97x | 0.81x | 216026.4x | 3.87x |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.146ms | — | — | — | — | 1.063ms (A4g-rev) | 0.103ms (A5g-rev) | — | — | — | 10.37x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.149ms | — | — | — | — | 1.055ms (A4g-rev) | 0.117ms (A5g-rev) | — | — | — | 9.01x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.149ms | — | — | — | — | 1.065ms (A4g-rev) | 0.119ms (A5g-rev) | — | — | — | 8.93x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.151ms | — | — | — | — | 1.074ms (A4g-rev) | 0.123ms (A5g-rev) | — | — | — | 8.70x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.151ms | — | — | — | — | 1.561ms (A4g-rev) | 0.140ms (A5g-rev) | — | — | — | 11.15x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.167ms | — | — | — | — | 1.091ms (A4g-rev) | 0.216ms (A5g-rev) | — | — | — | 5.04x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.241ms | — | — | — | — | 1.598ms (A4g-rev) | 0.555ms (A5g-rev) | — | — | — | 2.88x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.146ms | — | — | — | — | 1.068ms (A4g-rev) | 0.110ms (A5g-rev) | — | — | — | 9.70x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.146ms | — | — | — | — | 1.057ms (A4g-rev) | 0.121ms (A5g-rev) | — | — | — | 8.70x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.149ms | — | — | — | — | 1.053ms (A4g-rev) | 0.123ms (A5g-rev) | — | — | — | 8.53x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.198ms | — | — | — | — | 1.357ms (A4g-rev) | 0.129ms (A5g-rev) | — | — | — | 10.53x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.146ms | — | — | — | — | 1.069ms (A4g-rev) | 0.156ms (A5g-rev) | — | — | — | 6.87x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.163ms | — | — | — | — | 1.083ms (A4g-rev) | 0.288ms (A5g-rev) | — | — | — | 3.77x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.362ms | — | — | — | — | 1.180ms (A4g-rev) | 0.804ms (A5g-rev) | — | — | — | 1.47x |
| solver | cuda/fp32 | N=4(dof=192,steps=3) | 13.278ms | — | 57.136ms (A1-opt) | 71.395ms | — | 0.411s (A4) | 32.130ms (A5) | 0.56x | 0.56x | — | 12.78x |
| solver | cuda/fp32 | N=8(dof=1536,steps=3) | 20.047ms | — | 57.651ms (A1-opt) | 72.069ms | — | 0.414s (A4) | 32.559ms (A5) | 0.56x | 0.56x | — | 12.71x |
| solver | cuda/fp32 | N=12(dof=5184,steps=3) | 19.474ms | — | 65.597ms (A1-opt) | 85.907ms | — | 0.509s (A4) | 35.773ms (A5) | 0.55x | 0.55x | — | 14.22x |
| solver | cuda/fp32 | N=16(dof=12288,steps=3) | 26.658ms | — | 67.029ms (A1-opt) | 84.987ms | — | 0.515s (A4) | 36.127ms (A5) | 0.54x | 0.54x | — | 14.27x |
| solver | cuda/fp64 | N=4(dof=192,steps=3) | 39.659ms | — | 0.143s (A1-opt) | 0.185s | — | 1.175s (A4) | 69.192ms (A5) | 0.48x | 0.48x | — | 16.99x |
| solver | cuda/fp64 | N=8(dof=1536,steps=3) | 52.599ms | — | 0.167s (A1-opt) | 0.216s | — | 1.408s (A4) | 76.629ms (A5) | 0.46x | 0.46x | — | 18.37x |
| solver | cuda/fp64 | N=12(dof=5184,steps=3) | 60.184ms | — | 0.165s (A1-opt) | 0.217s | — | 1.396s (A4) | 77.473ms (A5) | 0.47x | 0.47x | — | 18.02x |
| solver | cuda/fp64 | N=16(dof=12288,steps=3) | 72.997ms | — | 0.224s (A1-opt) | 0.294s | — | 1.891s (A4) | 0.102s (A5) | 0.46x | 0.46x | — | 18.54x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | B=32 | 0.146ms | 1.063ms | 7.29x | 53.3µs | 0.103ms | 1.92x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.149ms | 1.055ms | 7.08x | 55.8µs | 0.117ms | 2.10x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.149ms | 1.065ms | 7.16x | 56.6µs | 0.119ms | 2.11x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.151ms | 1.074ms | 7.10x | 59.0µs | 0.123ms | 2.09x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.151ms | 1.561ms | 10.31x | 66.1µs | 0.140ms | 2.12x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.167ms | 1.091ms | 6.55x | 99.6µs | 0.216ms | 2.17x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.241ms | 1.598ms | 6.64x | 0.122ms | 0.555ms | 4.54x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.146ms | 1.068ms | 7.31x | 52.6µs | 0.110ms | 2.09x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.146ms | 1.057ms | 7.22x | 57.6µs | 0.121ms | 2.11x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.149ms | 1.053ms | 7.07x | 57.2µs | 0.123ms | 2.16x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.198ms | 1.357ms | 6.85x | 66.5µs | 0.129ms | 1.94x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.146ms | 1.069ms | 7.32x | 70.8µs | 0.156ms | 2.20x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.163ms | 1.083ms | 6.65x | 0.122ms | 0.288ms | 2.35x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.362ms | 1.180ms | 3.26x | 0.142ms | 0.804ms | 5.65x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：12 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 82.3µs | 0.4s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 62.5µs | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 97.5µs | 0.4s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.298ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.124ms | 0.6s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 55.5µs | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.133ms | 0.7s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.404ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.208ms | 1.1s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 0.101ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 1.362ms | 1.2s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 2.533ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 78.0µs | 3.1s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.108ms | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.120ms | 0.4s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.535ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.121ms | 0.9s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 81.0µs | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.161ms | 0.7s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 0.716ms | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.198ms | 1.4s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 0.104ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 1.671ms | 2.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 4.655ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 92.9µs | 0.5s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 51.0µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.116ms | 1.1s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.220ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.480ms | 0.9s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.103ms | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.515ms | 2.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.379ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 96.6µs | 0.6s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 51.0µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.130ms | 1.3s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.357ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.483ms | 1.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.110ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.933ms | 1.2s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.977ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 1 条）：
  - cuda: compile(res_action_ad_full): InductorError: AttributeError: 'StrictLessThan' object has no attribute 'diff'
- `field_jvp cuda/fp64 N=4(dof=192) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=4(dof=192) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=4(dof=192) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=4(dof=192) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=8(dof=1536) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=8(dof=1536) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=8(dof=1536) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=8(dof=1536) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=12(dof=5184) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=12(dof=5184) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=12(dof=5184) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=12(dof=5184) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=16(dof=12288) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=16(dof=12288) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=16(dof=12288) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=16(dof=12288) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=24(dof=41472) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp64 N=24(dof=41472) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=24(dof=41472) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `field_jvp cuda/fp32 N=24(dof=41472) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 face velocity required
- `solver cuda/fp64 N=4(dof=192,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=4(dof=192,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=4(dof=192,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=4(dof=192,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=8(dof=1536,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=8(dof=1536,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=8(dof=1536,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=8(dof=1536,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=12(dof=5184,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=12(dof=5184,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=12(dof=5184,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=12(dof=5184,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=16(dof=12288,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp64 N=16(dof=12288,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=16(dof=12288,steps=3) A1-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres
- `solver cuda/fp32 N=16(dof=12288,steps=3) A4-orig`: **UNSUPPORTED** — repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres

## 4. 一键复现命令
```bash
python scripts/run_c09.py --out results/C09 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C09
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 308
  rows_ok: 262
  rows_negative: 36
  compile_failures: 1
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 1.692e-11
```
