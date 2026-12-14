# C16 — Coupled Elastic-Gate WCSPH Linearization & Implicit Midpoint GMRES (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorSPH` @ `4b926dbb985f`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：215（OK=181, 异常/负面=28）
- FP64 全方法相对解析参考最大误差：`2.854e-09`

## 摘要 / Abstract
本目录记录 `C16` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C16` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定耦合系统 `n=8`，size=`n8_B=` 方向向量批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，$B>2048$ 在 32GB 主机 CPU 内存下易触发 OOM）：沿用 `examples/adnum_c16.py` 几何与 `q_b = q + 1e-4*d` 协议；`A1-orig` 逐方向调用原仓 `CoupledGate.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（复用同一 Wendland C2 + Tait 压力与弹性杆公式，代数消去 `grad W` 中 `r/r` 零除项以兼容 FP32）；`A3/A4/A5` 为逐样本/vmap/compile 的 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为显式构造完整雅可比再乘向量的矩阵对照。
- `local_jvp_scalar`：自然物理总势能 `E_pot(q)=E_pressure(map(q))+E_rod(q_rod)` 及其解析梯度 `A1g-opt=-F(q)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=34/61/139/249` 广义节点、粒子云 `36/64/144/256` 触及原仓 256 上限）：8 步隐式中心点法轨迹（`T=0.04, dt=0.005`）；设备端薄适配器 `coupled_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 `scipy.sparse.linalg.gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=20`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收；按 `rtol_eff=rtol*min(||b||,1)` 抵消 `gmres_torch` 的 `max(||b||,1)` 下限）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。
- 已知边界：单系统 `solver` 每次 GMRES 仅 68–496 自由度，CUDA 易受内核启动延迟主导出现性能反转；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cuda/fp32 | n8_B=8 | 1.131ms | — | 0.381ms (A1-opt-c) | 2.519ms | 81.027ms | 11.867ms (A4) | 0.507ms (A5) | 1.33x | 0.26x | 6.8x | 23.41x |
| local_jvp | cuda/fp32 | n8_B=32 | 1.173ms | — | 0.380ms (A1-opt-c) | 2.555ms | 0.327s | 11.831ms (A4) | 0.605ms (A5) | 1.59x | 0.31x | 27.7x | 19.55x |
| local_jvp | cuda/fp32 | n8_B=128 | 1.171ms | — | 0.392ms (A1-opt-c) | 2.596ms | 1.317s | 11.943ms (A4) | 0.614ms (A5) | 1.57x | 0.31x | 110.3x | 19.45x |
| local_jvp | cuda/fp32 | n8_B=512 | 1.166ms | — | 0.395ms (A1-opt-c) | 2.567ms | 5.241s | 11.862ms (A4) | 0.621ms (A5) | 1.57x | 0.29x | 441.9x | 19.11x |
| local_jvp | cuda/fp32 | n8_B=2048 | 3.273ms | — | 0.834ms (A1-opt-c) | 6.453ms | 21.323s | 12.072ms (A4) | 0.873ms (A5) | 1.05x | 0.18x | 1766.4x | 13.83x |
| local_jvp | cuda/fp64 | n8_B=8 | 1.132ms | — | 0.372ms (A1-opt-c) | 2.492ms | 79.658ms | 9.840ms (A4-Jrev) | 0.588ms (A5) | 1.58x | 0.18x | 8.1x | 16.73x |
| local_jvp | cuda/fp64 | n8_B=32 | 1.164ms | — | 0.386ms (A1-opt-c) | 2.548ms | 0.325s | 11.733ms (A4) | 1.217ms (A5) | 3.15x | 0.62x | 27.7x | 9.64x |
| local_jvp | cuda/fp64 | n8_B=128 | 1.159ms | — | 1.028ms (A1-opt-c) | 2.575ms | 1.303s | 11.771ms (A4) | 0.616ms (A5) | 0.60x | 0.32x | 110.7x | 19.09x |
| local_jvp | cuda/fp64 | n8_B=512 | 1.616ms | — | 1.041ms (A1-opt-c) | 2.697ms | 5.209s | 11.792ms (A4) | 0.620ms (A5) | 0.60x | 0.21x | 441.7x | 19.02x |
| local_jvp | cuda/fp64 | n8_B=2048 | 4.941ms | — | 1.432ms (A1-opt-c) | 10.096ms | 20.914s | 14.653ms (A4) | 1.344ms (A5) | 0.94x | 0.15x | 1427.3x | 10.90x |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.962ms | — | 0.271ms (A1g-opt-c) | — | — | 7.259ms (A4g-rev) | 0.713ms (A5g-rev) | 2.64x | 0.62x | — | 10.17x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 0.965ms | — | 0.288ms (A1g-opt-c) | — | — | 7.133ms (A4g-rev) | 0.745ms (A5g-rev) | 2.58x | 0.64x | — | 9.58x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.985ms | — | 0.295ms (A1g-opt-c) | — | — | 4.722ms (A4g-rev) | 0.526ms (A5g-rev) | 1.78x | 0.45x | — | 8.97x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.987ms | — | 0.281ms (A1g-opt-c) | — | — | 7.416ms (A4g-rev) | 1.104ms (A5g-rev) | 3.92x | 0.93x | — | 6.72x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 2.226ms | — | 0.415ms (A1g-opt-c) | — | — | 8.169ms (A4g-rev) | 1.324ms (A5g-rev) | 3.19x | 0.51x | — | 6.17x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.957ms | — | 0.272ms (A1g-opt-c) | — | — | 7.195ms (A4g-rev) | 0.748ms (A5g-rev) | 2.75x | 0.66x | — | 9.62x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.970ms | — | 0.275ms (A1g-opt-c) | — | — | 7.202ms (A4g-rev) | 0.829ms (A5g-rev) | 3.01x | 0.71x | — | 8.69x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 0.989ms | — | 0.282ms (A1g-opt-c) | — | — | 7.470ms (A4g-rev) | 0.666ms (A5g-rev) | 2.36x | 0.57x | — | 11.21x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.114ms | — | 0.273ms (A1g-opt-c) | — | — | 7.302ms (A4g-rev) | 1.335ms (A5g-rev) | 4.89x | 0.82x | — | 5.47x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 3.995ms | — | 0.482ms (A1g-opt-c) | — | — | 10.086ms (A4g-rev) | 1.484ms (A5g-rev) | 3.08x | 0.30x | — | 6.80x |
| solver | cuda/fp32 | n=6(N=34,cloud=36) | — | — | 19.790ms (A1-opt-c) | 19.849ms | — | 19.804ms (A4) | 19.879ms (A5) | 1.00x | 0.99x | — | 1.00x |
| solver | cuda/fp32 | n=8(N=61,cloud=64) | — | — | 20.032ms (A1-opt) | 20.405ms | — | 20.110ms (A4) | 20.056ms (A5) | 1.00x | 1.00x | — | 1.00x |
| solver | cuda/fp32 | n=12(N=139,cloud=144) | — | — | 20.009ms (A1-opt-c) | 19.686ms | — | 20.050ms (A4) | 19.990ms (A5) | 1.00x | 1.00x | — | 1.00x |
| solver | cuda/fp32 | n=16(N=249,cloud=256) | — | — | 19.912ms (A1-opt-c) | 20.114ms | — | 20.214ms (A4) | 20.186ms (A5) | 1.01x | 1.00x | — | 1.00x |
| solver | cuda/fp64 | n=6(N=34,cloud=36) | — | — | 0.446s (A1-opt-c) | 0.860s | — | 2.941s (A4) | 0.446s (A5) | 1.00x | 0.58x | — | 6.59x |
| solver | cuda/fp64 | n=8(N=61,cloud=64) | — | — | 0.453s (A1-opt-c) | 0.872s | — | 3.025s (A4) | 0.453s (A5) | 1.00x | 0.58x | — | 6.67x |
| solver | cuda/fp64 | n=12(N=139,cloud=144) | — | — | 0.449s (A1-opt-c) | 0.868s | — | 2.985s (A4) | 0.457s (A5) | 1.02x | 0.58x | — | 6.53x |
| solver | cuda/fp64 | n=16(N=249,cloud=256) | — | — | 0.446s (A1-opt-c) | 0.872s | — | 2.999s (A4) | 0.456s (A5) | 1.02x | 0.59x | — | 6.57x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.962ms | 7.259ms | 7.55x | 0.194ms | 0.713ms | 3.68x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 0.965ms | 7.133ms | 7.39x | 0.260ms | 0.745ms | 2.86x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.985ms | 4.722ms | 4.79x | 0.203ms | 0.526ms | 2.60x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.987ms | 7.416ms | 7.51x | 0.211ms | 1.104ms | 5.24x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 2.226ms | 8.169ms | 3.67x | 0.243ms | 1.324ms | 5.45x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.957ms | 7.195ms | 7.52x | 0.198ms | 0.748ms | 3.78x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.970ms | 7.202ms | 7.43x | 0.367ms | 0.829ms | 2.26x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 0.989ms | 7.470ms | 7.56x | 0.207ms | 0.666ms | 3.22x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.114ms | 7.302ms | 6.55x | 0.207ms | 1.335ms | 6.44x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 3.995ms | 10.086ms | 2.52x | 0.235ms | 1.484ms | 6.32x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：9 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.427ms | 5.0s |  |
| local_jvp/fp32/n8_B=8/A1-opt-c | cuda_graph | OK | 0.508ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 0.834ms | 6.1s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | cuda_graph | OK | 4.389ms | 0.0s |  |
| local_jvp/fp32/n8_B=8/A5 | torch.compile(static) | OK | 0.571ms | 5.6s |  |
| local_jvp/fp32/n8_B=8/A5 | cuda_graph | OK | 0.505ms | 0.1s |  |
| local_jvp/fp32/n8_B=2048/A5 | torch.compile(static) | OK | 0.894ms | 6.0s |  |
| local_jvp/fp32/n8_B=2048/A5 | cuda_graph | OK | 6.894ms | 0.1s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | torch.compile(static) | OK | 0.750ms | 9.8s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | cuda_graph | OK | 2.071ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | torch.compile(static) | OK | 0.114s | 30.6s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | cuda_graph | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capaci |
| local_jvp/fp64/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.350ms | 8.8s |  |
| local_jvp/fp64/n8_B=8/A1-opt-c | cuda_graph | OK | 0.361ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 1.444ms | 7.1s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | cuda_graph | OK | 7.866ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5 | torch.compile(static) | OK | 0.569ms | 5.7s |  |
| local_jvp/fp64/n8_B=8/A5 | cuda_graph | OK | 0.749ms | 0.1s |  |
| local_jvp/fp64/n8_B=2048/A5 | torch.compile(static) | OK | 1.345ms | 6.2s |  |
| local_jvp/fp64/n8_B=2048/A5 | cuda_graph | OK | 12.742ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | torch.compile(static) | OK | 1.052ms | 11.4s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | cuda_graph | OK | 3.544ms | 0.1s |  |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(static) | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capaci |
| local_jvp/fp64/n8_B=2048/A5-Jrev | cuda_graph | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capaci |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(dynamic) | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capaci |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | torch.compile(static) | OK | 0.183ms | 2.2s |  |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | cuda_graph | OK | 0.248ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.192ms | 3.2s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | cuda_graph | OK | 2.069ms | 0.8s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.256ms | 1.9s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.297ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.295ms | 2.9s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | cuda_graph | OK | 2.349ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.173ms | 4.4s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.712ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.928ms | 6.4s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 4.710ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | torch.compile(static) | OK | 0.187ms | 2.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | cuda_graph | OK | 0.270ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.229ms | 3.6s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | cuda_graph | OK | 3.712ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.258ms | 2.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.311ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.469ms | 3.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | cuda_graph | OK | 4.293ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.918ms | 4.5s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.770ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.296ms | 7.6s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 8.717ms | 0.1s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 4 条）：
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.42 GiB is free. Including non-PyTorch memory, this process has 33.05 GiB memory in use. Of the allocated memory 23.89 GiB
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.48 GiB is free. Including non-PyTorch memory, this process has 34.00 GiB memory in use. Of the allocated memory 32.35 GiB
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(dynamic): OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.51 GiB is free. Including non-PyTorch memory, this process has 32.97 GiB memory in use. Of the allocated memory 31.36 GiB
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.44 GiB is free. Including non-PyTorch memory, this process has 33.04 GiB memory in use. Of the allocated memory 31.35 GiB
- `local_jvp cuda/fp64 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=2048 A4-Jrev`: **OOM** — CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.55 GiB is free. Including non-PyTorch memory, this process has 33.93 GiB memory i
- `local_jvp cuda/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=2048 A4-Jrev`: **OOM** — CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.43 GiB is free. Including non-PyTorch memory, this process has 33.05 GiB memory i
- `solver cuda/fp64 n=6(N=34,cloud=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=6(N=34,cloud=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=6(N=34,cloud=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=6(N=34,cloud=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=8(N=61,cloud=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=8(N=61,cloud=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=8(N=61,cloud=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=8(N=61,cloud=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=12(N=139,cloud=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=12(N=139,cloud=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=12(N=139,cloud=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=12(N=139,cloud=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=16(N=249,cloud=256) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=16(N=249,cloud=256) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=16(N=249,cloud=256) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=16(N=249,cloud=256) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required

## 4. 一键复现命令
```bash
python scripts/run_c16.py --out results/C16 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 8 32 128 512 2048
```

```text
TEST_RESULT:
  case: C16
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 215
  rows_ok: 181
  rows_negative: 28
  compile_failures: 4
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.854e-09
```
