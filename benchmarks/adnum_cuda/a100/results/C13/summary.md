# C13 — D2Q9 BFL Cut-Cell Boundary Linearization & Rollout (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorLBM` @ `1649ae2ec096`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：294（OK=252, 异常/负面=32）
- FP64 全方法相对解析参考最大误差：`1.040e-07`

## 摘要 / Abstract
本目录记录 `C13` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C13` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为独立切割连杆样本数，输入状态 `(fi, fd, fs, sf, ss, wall_proj)` 覆盖 `q<0.5` 与 `q>0.5` 两支（避开 `q=0.05/0.5/0.95` 折点），同时评测矩阵无关 `A4`（`vmap(jvp)`）、矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||F||^2` 正反向开销比；
- `field_jvp`：`size=N^2` 为圆柱切割网格格点数（`N=16/32/64/128`，与 `examples/adnum_c13.py` 一致）；原仓 `BFLLinearization.action` / `rollout` 按设计要求 CPU FP64，CUDA 与 FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；
- 薄设备端适配器说明（`A1-opt`/`A4`/`A5`）：把 `BFLLinearization` 预计算的 CPU 索引张量 `(solid, x, y, i, d, behind, target)` 与 `D2Q9 C/W` 搬移至目标设备，去除每步主机同步校检（`isfinite` 与 SDF 拓扑校验），并沿用与原仓 `BFLLinearization._value`/`action`/`collision_action` 完全一致的代数公式；已在 CPU FP64 上核验薄适配器与原仓 `op.action` 相对误差及 `op.value` 对 `interpolated_bounce_back_2d` 误差；
- `rollout`：`size=9*N^2` 为 12 步碰撞-迁移-BFL 固定拓扑轨迹灵敏度（`direction=(0, -1, 0)`，`tau=0.8`）；FP32 组单列，不替代 FP64 验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| field_jvp | cuda/fp32 | N=16(cuts=70) | 0.432ms | — | 0.832ms (A1-opt) | 0.992ms | — | 2.590ms (A4) | 0.192ms (A5) | 0.23x | 0.23x | — | 13.46x |
| field_jvp | cuda/fp32 | N=32(cuts=138) | 0.440ms | — | 0.842ms (A1-opt) | 0.988ms | — | 2.616ms (A4) | 0.232ms (A5) | 0.28x | 0.28x | — | 11.27x |
| field_jvp | cuda/fp32 | N=64(cuts=276) | 0.437ms | — | 0.852ms (A1-opt) | 1.005ms | — | 2.692ms (A4) | 0.231ms (A5) | 0.27x | 0.27x | — | 11.66x |
| field_jvp | cuda/fp32 | N=128(cuts=548) | 0.443ms | — | 0.857ms (A1-opt) | 1.008ms | — | 2.665ms (A4) | 0.240ms (A5) | 0.28x | 0.28x | — | 11.12x |
| field_jvp | cuda/fp64 | N=16(cuts=70) | 0.435ms | — | 0.812ms (A1-opt) | 0.984ms | — | 2.553ms (A4) | 0.188ms (A5) | 0.23x | 0.23x | — | 13.54x |
| field_jvp | cuda/fp64 | N=32(cuts=138) | 0.433ms | — | 0.847ms (A1-opt) | 0.986ms | — | 2.585ms (A4) | 0.231ms (A5) | 0.27x | 0.27x | — | 11.21x |
| field_jvp | cuda/fp64 | N=64(cuts=276) | 0.443ms | — | 0.849ms (A1-opt) | 0.997ms | — | 2.622ms (A4) | 0.234ms (A5) | 0.28x | 0.28x | — | 11.20x |
| field_jvp | cuda/fp64 | N=128(cuts=548) | 0.450ms | — | 0.871ms (A1-opt) | 1.007ms | — | 2.636ms (A4) | 0.240ms (A5) | 0.28x | 0.28x | — | 10.97x |
| local_jvp | cuda/fp32 | B=32 | 0.258ms | — | 92.7µs (A1-opt-c) | 0.762ms | 50.791ms | 1.966ms (A4) | 0.139ms (A5) | 1.50x | 0.26x | 25.8x | 14.17x |
| local_jvp | cuda/fp32 | B=256 | 0.260ms | — | 96.3µs (A1-opt-c) | 0.768ms | 0.408s | 2.009ms (A4) | 0.138ms (A5) | 1.44x | 0.26x | 203.2x | 14.52x |
| local_jvp | cuda/fp32 | B=1024 | 0.264ms | — | 93.5µs (A1-opt-c) | 0.783ms | 1.649s | 2.017ms (A4) | 0.134ms (A5) | 1.43x | 0.25x | 817.7x | 15.07x |
| local_jvp | cuda/fp32 | B=4096 | 0.267ms | — | 94.8µs (A1-opt-c) | 0.784ms | 6.625s | 2.029ms (A4) | 0.137ms (A5) | 1.44x | 0.25x | 3264.9x | 14.86x |
| local_jvp | cuda/fp32 | B=16384 | 0.267ms | — | 100.0µs (A1-opt-c) | 0.786ms | 26.747s | 2.026ms (A4) | 0.149ms (A5) | 1.49x | 0.27x | 13200.8x | 13.60x |
| local_jvp | cuda/fp32 | B=65536 | 0.268ms | — | 97.0µs (A1-opt-c) | 0.783ms | 106.367s | 2.017ms (A4) | 0.159ms (A5) | 1.64x | 0.29x | 52728.2x | 12.69x |
| local_jvp | cuda/fp32 | B=262144 | 0.271ms | — | 98.3µs (A1-opt-c) | 0.777ms | 427.734s | 2.037ms (A4) | 0.141ms (A5) | 1.44x | 0.27x | 209958.3x | 14.40x |
| local_jvp | cuda/fp64 | B=32 | 0.254ms | — | 91.3µs (A1-opt-c) | 0.752ms | 49.277ms | 1.884ms (A4) | 0.129ms (A5) | 1.41x | 0.25x | 26.2x | 14.58x |
| local_jvp | cuda/fp64 | B=256 | 0.264ms | — | 0.113ms (A1-opt-c) | 0.765ms | 0.398s | 1.924ms (A4) | 0.133ms (A5) | 1.17x | 0.26x | 207.1x | 14.49x |
| local_jvp | cuda/fp64 | B=1024 | 0.260ms | — | 93.0µs (A1-opt-c) | 0.768ms | 1.605s | 1.914ms (A4) | 0.137ms (A5) | 1.48x | 0.26x | 838.5x | 13.93x |
| local_jvp | cuda/fp64 | B=4096 | 0.253ms | — | 93.0µs (A1-opt-c) | 0.791ms | 6.454s | 1.940ms (A4) | 0.136ms (A5) | 1.46x | 0.25x | 3326.9x | 14.30x |
| local_jvp | cuda/fp64 | B=16384 | 0.306ms | — | 0.103ms (A1-opt-c) | 0.795ms | 25.894s | 1.929ms (A4) | 0.138ms (A5) | 1.33x | 0.25x | 13426.5x | 13.99x |
| local_jvp | cuda/fp64 | B=65536 | 0.289ms | — | 96.7µs (A1-opt-c) | 0.774ms | 102.355s | 1.909ms (A4) | 0.140ms (A5) | 1.45x | 0.26x | 53621.3x | 13.65x |
| local_jvp | cuda/fp64 | B=262144 | 0.264ms | — | 0.100ms (A1-opt-c) | 0.763ms | 416.477s | 1.968ms (A4) | 0.138ms (A5) | 1.38x | 0.26x | 211579.2x | 14.23x |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.317ms | — | — | — | — | 2.135ms (A4g-rev) | 0.219ms (A5g-rev) | — | — | — | 9.76x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.319ms | — | — | — | — | 2.281ms (A4g-rev) | 0.227ms (A5g-rev) | — | — | — | 10.04x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.321ms | — | — | — | — | 2.136ms (A4g-rev) | 0.238ms (A5g-rev) | — | — | — | 8.99x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.317ms | — | — | — | — | 2.145ms (A4g-rev) | 0.250ms (A5g-rev) | — | — | — | 8.58x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.324ms | — | — | — | — | 2.163ms (A4g-rev) | 0.258ms (A5g-rev) | — | — | — | 8.37x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.328ms | — | — | — | — | 2.148ms (A4g-rev) | 0.303ms (A5g-rev) | — | — | — | 7.10x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.335ms | — | — | — | — | 2.248ms (A4g-rev) | 0.432ms (A5g-rev) | — | — | — | 5.21x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.311ms | — | — | — | — | 2.118ms (A4g-rev) | 0.215ms (A5g-rev) | — | — | — | 9.86x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.324ms | — | — | — | — | 1.372ms (A4g-rev) | 0.239ms (A5g-rev) | — | — | — | 5.75x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.317ms | — | — | — | — | 2.141ms (A4g-rev) | 0.253ms (A5g-rev) | — | — | — | 8.47x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.325ms | — | — | — | — | 2.228ms (A4g-rev) | 0.265ms (A5g-rev) | — | — | — | 8.40x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.323ms | — | — | — | — | 2.245ms (A4g-rev) | 0.278ms (A5g-rev) | — | — | — | 8.08x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.332ms | — | — | — | — | 3.317ms (A4g-rev) | 0.338ms (A5g-rev) | — | — | — | 9.81x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.328ms | — | — | — | — | 2.182ms (A4g-rev) | 0.530ms (A5g-rev) | — | — | — | 4.12x |
| rollout | cuda/fp32 | N=16(dof=2304) | 10.310ms | — | 27.369ms (A1-opt) | 30.914ms | — | 93.756ms (A4) | 4.669ms (A5) | 0.17x | 0.17x | — | 20.08x |
| rollout | cuda/fp32 | N=32(dof=9216) | 10.474ms | — | 27.715ms (A1-opt) | 31.480ms | — | 94.180ms (A4) | 5.078ms (A5) | 0.18x | 0.18x | — | 18.55x |
| rollout | cuda/fp32 | N=64(dof=36864) | 10.523ms | — | 27.843ms (A1-opt) | 31.799ms | — | 94.264ms (A4) | 5.212ms (A5) | 0.19x | 0.19x | — | 18.09x |
| rollout | cuda/fp32 | N=128(dof=147456) | 10.687ms | — | 27.858ms (A1-opt) | 31.821ms | — | 93.490ms (A4) | 5.367ms (A5) | 0.19x | 0.19x | — | 17.42x |
| rollout | cuda/fp64 | N=16(dof=2304) | 10.384ms | — | 27.368ms (A1-opt) | 31.085ms | — | 92.520ms (A4) | 4.527ms (A5) | 0.17x | 0.17x | — | 20.44x |
| rollout | cuda/fp64 | N=32(dof=9216) | 10.408ms | — | 27.493ms (A1-opt) | 31.162ms | — | 93.200ms (A4) | 5.001ms (A5) | 0.18x | 0.18x | — | 18.64x |
| rollout | cuda/fp64 | N=64(dof=36864) | 10.507ms | — | 27.621ms (A1-opt) | 31.549ms | — | 0.112s (A4) | 5.132ms (A5) | 0.19x | 0.19x | — | 21.79x |
| rollout | cuda/fp64 | N=128(dof=147456) | 10.553ms | — | 27.587ms (A1-opt) | 31.248ms | — | 0.112s (A4) | 5.177ms (A5) | 0.19x | 0.19x | — | 21.54x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | B=32 | 0.317ms | 2.135ms | 6.74x | 96.1µs | 0.219ms | 2.28x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.319ms | 2.281ms | 7.15x | 83.6µs | 0.227ms | 2.72x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.321ms | 2.136ms | 6.66x | 87.4µs | 0.238ms | 2.72x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.317ms | 2.145ms | 6.76x | 89.9µs | 0.250ms | 2.78x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.324ms | 2.163ms | 6.69x | 70.4µs | 0.258ms | 3.67x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.328ms | 2.148ms | 6.55x | 0.124ms | 0.303ms | 2.44x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.335ms | 2.248ms | 6.71x | 99.1µs | 0.432ms | 4.36x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.311ms | 2.118ms | 6.81x | 84.8µs | 0.215ms | 2.54x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.324ms | 1.372ms | 4.23x | 88.4µs | 0.239ms | 2.70x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.317ms | 2.141ms | 6.75x | 73.0µs | 0.253ms | 3.46x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.325ms | 2.228ms | 6.85x | 89.6µs | 0.265ms | 2.96x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.323ms | 2.245ms | 6.96x | 0.121ms | 0.278ms | 2.30x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.332ms | 3.317ms | 9.98x | 0.121ms | 0.338ms | 2.78x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.328ms | 2.182ms | 6.65x | 0.121ms | 0.530ms | 4.38x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：11 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 84.1µs | 0.7s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.156ms | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 86.9µs | 1.6s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.185ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.126ms | 1.0s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 0.189ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.130ms | 1.3s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 0.414ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.197ms | 1.5s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 0.186ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.682ms | 1.7s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 0.896ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 84.5µs | 3.5s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.161ms | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 88.9µs | 1.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.430ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.120ms | 1.2s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 0.181ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.129ms | 1.3s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 0.514ms | 0.0s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.195ms | 1.6s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 0.192ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 0.741ms | 1.8s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 0.818ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 83.2µs | 0.6s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 98.1µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.114ms | 2.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 97.2µs | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.938ms | 1.1s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.239ms | 0.2s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.525ms | 2.2s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.437ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 78.9µs | 0.8s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 95.5µs | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.117ms | 1.7s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.184ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.689ms | 1.1s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.214ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.633ms | 3.1s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.530ms | 0.0s |  |

- `field_jvp cuda/fp64 N=16(cuts=70) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=16(cuts=70) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=16(cuts=70) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=16(cuts=70) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=16(dof=2304) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=16(dof=2304) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=16(dof=2304) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=16(dof=2304) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=32(cuts=138) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=32(cuts=138) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=32(cuts=138) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=32(cuts=138) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=32(dof=9216) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=32(dof=9216) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=32(dof=9216) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=32(dof=9216) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=64(cuts=276) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=64(cuts=276) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=64(cuts=276) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=64(cuts=276) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=64(dof=36864) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=64(dof=36864) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=64(dof=36864) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=64(dof=36864) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=128(cuts=548) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp64 N=128(cuts=548) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=128(cuts=548) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `field_jvp cuda/fp32 N=128(cuts=548) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=128(dof=147456) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp64 N=128(dof=147456) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=128(dof=147456) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required
- `rollout cuda/fp32 N=128(dof=147456) A4-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 fields required

## 4. 一键复现命令
```bash
python scripts/run_c13.py --out results/C13 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C13
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 294
  rows_ok: 252
  rows_negative: 32
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 1.040e-07
```
