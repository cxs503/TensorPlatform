# C17 — Periodic WCSPH Implicit Pressure Operator & Midpoint GMRES (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorSPH` @ `55adf778e3ca`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：216（OK=182, 异常/负面=28）
- FP64 全方法相对解析参考最大误差：`2.817e-08`

## 摘要 / Abstract
本目录记录 `C17` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C17` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定晶格 `n=8` 共 `64` 粒子，size=`n8_B=` 方向批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，避免在 32GB CPU 主机上超出可用内存）：沿用 `examples/adnum_c17.py` 参数 `h=1.3/n, rho0=1, c0=1, gamma=7` 与 `x_b=x+1e-4*v`；`A1-orig` 逐方向调用原仓 `PeriodicPressure.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（代数消去 `grad W` 中 `r/r` 零除项以安全支持 FP32）；`A3/A4/A5` 为 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为完整雅可比矩阵对照。
- `local_jvp_scalar`：自然物理内能 `E_int(x)=Σ m_a e(rho_a)` 及其解析梯度 `A1g-opt=-m·F(x)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=36/64/144/256` 粒子）：4 步隐式中心点法轨迹（`T=0.04, dt=0.01`）；设备端薄适配器 `pressure_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 scipy `gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=15`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收，按 `rtol_eff=rtol*min(||b||,1)` 精确匹配 scipy 容差）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。
- 已知边界：单系统 `solver` 每次 GMRES 仅 72–512 自由度，CUDA 易受内核启动延迟主导；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cuda/fp32 | n8_B=8 | 0.455ms | — | 0.141ms (A1-opt-c) | 1.190ms | 50.640ms | 5.542ms (A4-Jrev) | 0.191ms (A5) | 1.36x | 0.23x | 9.1x | 28.99x |
| local_jvp | cuda/fp32 | n8_B=32 | 1.258ms | — | 0.144ms (A1-opt-c) | 1.145ms | 0.203s | 7.224ms (A4) | 0.187ms (A5) | 1.30x | 0.18x | 28.2x | 38.58x |
| local_jvp | cuda/fp32 | n8_B=128 | 0.470ms | — | 0.144ms (A1-opt-c) | 1.151ms | 0.816s | 7.243ms (A4) | 0.196ms (A5) | 1.36x | 0.22x | 112.7x | 37.03x |
| local_jvp | cuda/fp32 | n8_B=512 | 0.813ms | — | 0.239ms (A1-opt-c) | 1.257ms | 3.350s | 7.459ms (A4) | 0.241ms (A5) | 1.01x | 0.15x | 449.0x | 30.98x |
| local_jvp | cuda/fp32 | n8_B=2048 | 2.779ms | — | 0.321ms (A1-opt-c) | 5.806ms | 13.293s | 8.131ms (A4) | 0.387ms (A5) | 1.21x | 0.07x | 1634.9x | 21.01x |
| local_jvp | cuda/fp64 | n8_B=8 | 0.449ms | — | 0.139ms (A1-opt-c) | 1.165ms | 49.881ms | 6.010ms (A4-Jrev) | 0.187ms (A5) | 1.35x | 0.22x | 8.3x | 32.18x |
| local_jvp | cuda/fp64 | n8_B=32 | 0.458ms | — | 0.193ms (A1-opt-c) | 1.990ms | 0.201s | 7.130ms (A4) | 0.200ms (A5) | 1.04x | 0.23x | 28.2x | 35.64x |
| local_jvp | cuda/fp64 | n8_B=128 | 0.561ms | — | 0.149ms (A1-opt-c) | 1.158ms | 0.808s | 7.136ms (A4) | 0.183ms (A5) | 1.23x | 0.22x | 113.3x | 38.99x |
| local_jvp | cuda/fp64 | n8_B=512 | 1.288ms | — | 0.213ms (A1-opt-c) | 2.807ms | 3.246s | 7.342ms (A4) | 0.274ms (A5) | 1.29x | 0.11x | 442.1x | 26.76x |
| local_jvp | cuda/fp64 | n8_B=2048 | 4.252ms | — | 0.554ms (A1-opt-c) | 8.714ms | 13.015s | 13.510ms (A4) | 0.679ms (A5) | 1.22x | 0.08x | 963.4x | 19.90x |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.513ms | — | 0.130ms (A1g-opt-c) | — | — | 2.923ms (A4g-rev) | 0.227ms (A5g-rev) | 1.75x | 0.47x | — | 12.85x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 1.050ms | — | 0.131ms (A1g-opt-c) | — | — | 2.818ms (A4g-rev) | 0.246ms (A5g-rev) | 1.88x | 0.52x | — | 11.43x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.524ms | — | 0.138ms (A1g-opt-c) | — | — | 2.869ms (A4g-rev) | 0.326ms (A5g-rev) | 2.36x | 0.69x | — | 8.81x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.566ms | — | 0.150ms (A1g-opt-c) | — | — | 2.991ms (A4g-rev) | 0.922ms (A5g-rev) | 6.14x | 1.11x | — | 3.25x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 2.113ms | — | 0.244ms (A1g-opt-c) | — | — | 5.317ms (A4g-rev) | 0.844ms (A5g-rev) | 3.46x | 0.30x | — | 6.30x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.517ms | — | 0.130ms (A1g-opt-c) | — | — | 3.063ms (A4g-rev) | 0.376ms (A5g-rev) | 2.90x | 0.80x | — | 8.15x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.528ms | — | 0.146ms (A1g-opt-c) | — | — | 1.679ms (A4g-rev) | 0.301ms (A5g-rev) | 2.07x | 0.64x | — | 5.59x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 1.469ms | — | 0.132ms (A1g-opt-c) | — | — | 2.772ms (A4g-rev) | 0.453ms (A5g-rev) | 3.42x | 0.97x | — | 6.12x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 0.953ms | — | 0.197ms (A1g-opt-c) | — | — | 2.894ms (A4g-rev) | 0.849ms (A5g-rev) | 4.31x | 0.65x | — | 3.41x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 3.753ms | — | 0.404ms (A1g-opt-c) | — | — | 9.146ms (A4g-rev) | 1.114ms (A5g-rev) | 2.76x | 0.24x | — | 8.21x |
| solver | cuda/fp32 | n=6(N=36) | — | — | 4.090ms (A1-opt) | 4.113ms | — | 4.051ms (A4) | 4.106ms (A5) | 0.99x | 0.99x | — | 0.99x |
| solver | cuda/fp32 | n=8(N=64) | — | — | 4.111ms (A1-opt) | 4.043ms | — | 4.038ms (A4) | 4.142ms (A5) | 0.98x | 0.98x | — | 0.97x |
| solver | cuda/fp32 | n=12(N=144) | — | — | 4.102ms (A1-opt-c) | 4.157ms | — | 4.133ms (A4) | 4.177ms (A5) | 1.01x | 0.99x | — | 0.99x |
| solver | cuda/fp32 | n=16(N=256) | — | — | 4.124ms (A1-opt-c) | 4.145ms | — | 5.074ms (A4) | 4.214ms (A5) | 1.02x | 1.01x | — | 1.20x |
| solver | cuda/fp64 | n=6(N=36) | — | — | 0.150s (A1-opt-c) | 0.238s | — | 0.955s (A4) | 0.145s (A5) | 0.97x | 0.64x | — | 6.60x |
| solver | cuda/fp64 | n=8(N=64) | — | — | 43.799ms (A1-opt-c) | 0.119s | — | 0.386s (A4) | 0.145s (A5) | 3.30x | 1.91x | — | 2.67x |
| solver | cuda/fp64 | n=12(N=144) | — | — | 0.151s (A1-opt-c) | 0.242s | — | 0.970s (A4) | 0.149s (A5) | 0.99x | 0.65x | — | 6.52x |
| solver | cuda/fp64 | n=16(N=256) | — | — | 0.151s (A1-opt-c) | 0.241s | — | 0.984s (A4) | 0.150s (A5) | 0.99x | 0.66x | — | 6.57x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.513ms | 2.923ms | 5.70x | 0.128ms | 0.227ms | 1.77x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 1.050ms | 2.818ms | 2.68x | 0.122ms | 0.246ms | 2.03x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.524ms | 2.869ms | 5.48x | 0.132ms | 0.326ms | 2.47x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.566ms | 2.991ms | 5.29x | 0.136ms | 0.922ms | 6.77x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 2.113ms | 5.317ms | 2.52x | 0.138ms | 0.844ms | 6.10x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.517ms | 3.063ms | 5.93x | 0.129ms | 0.376ms | 2.92x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.528ms | 1.679ms | 3.18x | 0.130ms | 0.301ms | 2.32x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 1.469ms | 2.772ms | 1.89x | 0.129ms | 0.453ms | 3.51x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 0.953ms | 2.894ms | 3.04x | 0.132ms | 0.849ms | 6.43x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 3.753ms | 9.146ms | 2.44x | 0.237ms | 1.114ms | 4.70x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：9 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.129ms | 2.6s |  |
| local_jvp/fp32/n8_B=8/A1-opt-c | cuda_graph | OK | 0.323ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 0.315ms | 2.6s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | cuda_graph | OK | 4.240ms | 0.0s |  |
| local_jvp/fp32/n8_B=8/A5 | torch.compile(static) | OK | 0.180ms | 3.5s |  |
| local_jvp/fp32/n8_B=8/A5 | cuda_graph | OK | 0.289ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A5 | torch.compile(static) | OK | 0.572ms | 3.5s |  |
| local_jvp/fp32/n8_B=2048/A5 | cuda_graph | OK | 6.771ms | 0.1s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | torch.compile(static) | OK | 0.419ms | 4.7s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | cuda_graph | OK | 1.816ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | torch.compile(static) | OK | 71.156ms | 36.1s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | cuda_graph | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capaci |
| local_jvp/fp64/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.124ms | 7.1s |  |
| local_jvp/fp64/n8_B=8/A1-opt-c | cuda_graph | OK | 0.344ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 0.640ms | 3.9s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | cuda_graph | OK | 7.780ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5 | torch.compile(static) | OK | 0.174ms | 5.5s |  |
| local_jvp/fp64/n8_B=8/A5 | cuda_graph | OK | 0.502ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A5 | torch.compile(static) | OK | 1.080ms | 4.9s |  |
| local_jvp/fp64/n8_B=2048/A5 | cuda_graph | OK | 12.523ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | torch.compile(static) | OK | 0.580ms | 5.6s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | cuda_graph | OK | 3.303ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(static) | OK | 0.112s | 56.8s |  |
| local_jvp/fp64/n8_B=2048/A5-Jrev | cuda_graph | OOM | — | — | OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capaci |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | torch.compile(static) | OK | 0.116ms | 0.8s |  |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | cuda_graph | OK | 0.179ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.123ms | 0.9s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | cuda_graph | OK | 2.335ms | 1.4s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.116ms | 1.5s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.185ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.237ms | 1.5s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | cuda_graph | OK | 2.379ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.857ms | 2.4s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.228ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.852ms | 3.4s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 4.460ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | torch.compile(static) | OK | 0.119ms | 0.9s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | cuda_graph | OK | 0.193ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.315ms | 1.3s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | cuda_graph | OK | 3.937ms | 3.8s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.120ms | 2.2s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.121ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.337ms | 2.2s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | cuda_graph | OK | 4.204ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.506ms | 2.2s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.374ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.966ms | 3.2s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 8.446ms | 0.1s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 2 条）：
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.30 GiB is free. Including non-PyTorch memory, this process has 33.17 GiB memory in use. Of the allocated memory 20.58 GiB
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.43 GiB is free. Including non-PyTorch memory, this process has 34.00 GiB memory in use. Of the allocated memory 33.33 GiB
- `local_jvp cuda/fp64 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=2048 A4-Jrev`: **OOM** — CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.48 GiB is free. Including non-PyTorch memory, this process has 34.00 GiB memory i
- `local_jvp cuda/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=2048 A4-Jrev`: **OOM** — CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.39 GiB is free. Including non-PyTorch memory, this process has 33.10 GiB memory i
- `solver cuda/fp64 n=6(N=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=6(N=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=6(N=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=6(N=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=8(N=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=8(N=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=8(N=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=8(N=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=12(N=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=12(N=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=12(N=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=12(N=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=16(N=256) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=16(N=256) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=16(N=256) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=16(N=256) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required

## 4. 一键复现命令
```bash
python scripts/run_c17.py --out results/C17 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 8 32 128 512 2048
```

```text
TEST_RESULT:
  case: C17
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 216
  rows_ok: 182
  rows_negative: 28
  compile_failures: 2
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.817e-08
```
