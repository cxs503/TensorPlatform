# C12 — D2Q9 LBM Collision Linearization & von Neumann Stability (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorLBM` @ `ec13847a5d5e`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：476（OK=278, 异常/负面=198）
- FP64 全方法相对解析参考最大误差：`4.101e-10`

## 摘要 / Abstract
本目录记录 `C12` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C12` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op_bgk` / `local_op_mrt`：`size=B` 为独立 D2Q9 格点数（与 `examples/adnum_c12.py` 同一平衡态采样 `u~U(-0.09,0.09)`、`tau=0.8`）；`A1-orig` 为原仓 `collision_jacobian_batch(..., backend='analytic')`（含主机同步校验与每步 `C.to`/`W_EXACT` 分配）；`A1-opt` 缓存设备常量并去除主机同步，保持完全相同的解析雅科夫代数；`local_op_*_scalar` 采用代理目标 `J=0.5*||f^post||^2` 及其解析梯度 `A1g-opt`；
- `spectral_scan`：`size=12*n_theta^2` 为 `(tau∈{0.45,0.55,0.8,1.2}×Ma∈{0,0.15,0.35})×(n_theta×n_theta)` 波矢网格总点数；原仓 `von_neumann.lambda_max_grid` 为 NumPy CPU FP64 实现，在 CUDA 与 FP32 下如实记为 `UNSUPPORTED`；`A1-opt`/`A4-rev`/`A5` 为等价纯 PyTorch 设备端批量 `eigvals` 扫描（同一碰撞矩阵与波矢离散）；
- `rollout`：`size=9*N^2` 为 `N×N` 周期盒总分布自由度，沿用 `examples/adnum_c12.py` 20 步模态回放设置（`u0=(0.05,0)`、`kx=2π/N, ky=4π/N`、`amp=1e-6`），对比矩阵无关 `A4`（`jvp`）、逐格点雅科夫矩阵形式 `A4-Jrev`（`vmap(jacrev)`）与编译版 `A5`；
- FP32 组单独列示，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op_bgk | cuda/fp32 | B=32 | 0.337ms | 0.648ms | 0.115ms (A1-opt-c) | 6.753ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=256 | 0.334ms | 0.637ms | 0.131ms (A1-opt-c) | 6.579ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=1024 | 0.340ms | 0.650ms | 0.151ms (A1-opt-c) | 6.714ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=4096 | 0.341ms | 0.716ms | 0.233ms (A1-opt-c) | 6.751ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=16384 | 0.346ms | 1.008ms | 0.553ms (A1-opt-c) | 8.482ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=65536 | 0.337ms | 1.679ms | 1.993ms (A1-opt-c) | 6.955ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp32 | B=262144 | 0.378ms | 7.999ms | 6.785ms (A1-opt-c) | 12.107ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=32 | 0.378ms | 0.697ms | 0.118ms (A1-opt-c) | 7.864ms | 0.135s | 3.984ms (A4-rev) | 0.218ms (A5) | 1.85x | 0.55x | 33.9x | 18.29x |
| local_op_bgk | cuda/fp64 | B=256 | 0.345ms | 0.649ms | 0.143ms (A1-opt-c) | 6.852ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=1024 | 0.403ms | 0.663ms | 0.167ms (A1-opt-c) | 6.757ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=4096 | 0.349ms | 0.773ms | 0.301ms (A1-opt-c) | 8.742ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=16384 | 0.341ms | 1.289ms | 0.820ms (A1-opt-c) | 6.782ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=65536 | 0.356ms | 3.531ms | 3.212ms (A1-opt-c) | 7.262ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk | cuda/fp64 | B=262144 | 0.932ms | 12.898ms | 7.923ms (A1-opt-c) | 15.651ms | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=32 | 0.275ms | — | 0.188ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=256 | 0.266ms | — | 0.120ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=1024 | 0.276ms | — | 0.226ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=4096 | 0.272ms | — | 0.324ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=16384 | 0.269ms | — | 0.675ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=65536 | 0.275ms | — | 2.278ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=262144 | 0.345ms | — | 6.739ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=32 | 0.280ms | — | 0.115ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=256 | 0.285ms | — | 0.236ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=1024 | 0.278ms | — | 0.149ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=4096 | 0.281ms | — | 0.389ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=16384 | 0.277ms | — | 0.959ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=65536 | 0.343ms | — | 3.561ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=262144 | 0.944ms | — | 8.686ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=32 | 0.327ms | 0.627ms | 0.118ms (A1-opt-c) | 6.658ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=256 | 0.332ms | 0.641ms | 0.131ms (A1-opt-c) | 6.653ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=1024 | 0.339ms | 0.654ms | 0.151ms (A1-opt-c) | 6.699ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=4096 | 0.331ms | 0.645ms | 0.233ms (A1-opt-c) | 6.806ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=16384 | 0.339ms | 1.024ms | 0.554ms (A1-opt-c) | 6.790ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=65536 | 0.332ms | 2.394ms | 1.195ms (A1-opt-c) | 6.865ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp32 | B=262144 | 0.614ms | 8.048ms | 6.331ms (A1-opt-c) | 11.377ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=32 | 0.429ms | 0.647ms | 0.118ms (A1-opt-c) | 6.751ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=256 | 0.340ms | 0.647ms | 0.145ms (A1-opt-c) | 6.824ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=1024 | 0.328ms | 0.662ms | 0.168ms (A1-opt-c) | 6.730ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=4096 | 0.336ms | 0.757ms | 0.302ms (A1-opt-c) | 6.754ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=16384 | 0.341ms | 1.288ms | 0.489ms (A1-opt-c) | 6.774ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=65536 | 0.351ms | 3.531ms | 3.212ms (A1-opt-c) | 7.171ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt | cuda/fp64 | B=262144 | 0.934ms | 12.905ms | 7.919ms (A1-opt-c) | 20.415ms | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=32 | 0.263ms | — | 0.188ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=256 | 0.267ms | — | 0.205ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=1024 | 0.276ms | — | 0.226ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=4096 | 0.274ms | — | 0.319ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=16384 | 0.272ms | — | 0.517ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=65536 | 0.273ms | — | 2.284ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=262144 | 0.558ms | — | 5.445ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=32 | 0.271ms | — | 0.188ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=256 | 0.286ms | — | 0.236ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=1024 | 0.275ms | — | 0.241ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=4096 | 0.275ms | — | 0.389ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=16384 | 0.270ms | — | 0.957ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=65536 | 0.340ms | — | 3.559ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=262144 | 0.945ms | — | 8.676ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=16(dof=2304) | 8.986ms | — | 21.114ms (A1-opt) | 27.007ms | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=32(dof=9216) | 9.075ms | — | 21.354ms (A1-opt) | 26.987ms | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=64(dof=36864) | 9.015ms | — | 21.324ms (A1-opt) | 27.078ms | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=16(dof=2304) | 9.198ms | — | 21.572ms (A1-opt) | 27.592ms | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=32(dof=9216) | 9.128ms | — | 21.624ms (A1-opt) | 27.253ms | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=64(dof=36864) | 9.182ms | — | 21.548ms (A1-opt) | 27.436ms | — | — (—) | — (—) | — | — | — | — |
| spectral_scan | cuda/fp32 | K=17x17(pts=3468) | — | — | 1.763s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| spectral_scan | cuda/fp32 | K=33x33(pts=13068) | — | — | 6.621s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| spectral_scan | cuda/fp64 | K=17x17(pts=3468) | — | — | 1.861s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| spectral_scan | cuda/fp64 | K=33x33(pts=13068) | — | — | 6.966s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_bgk_scalar | cuda/fp32 | B=32 | 0.275ms | — | — | 99.6µs | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=256 | 0.266ms | — | — | 0.107ms | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=1024 | 0.276ms | — | — | 0.110ms | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=4096 | 0.272ms | — | — | 0.114ms | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=16384 | 0.269ms | — | — | 0.133ms | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=65536 | 0.275ms | — | — | 0.205ms | — | — |
| local_op_bgk_scalar | cuda/fp32 | B=262144 | 0.345ms | — | — | 0.319ms | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=32 | 0.280ms | — | — | 99.8µs | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=256 | 0.285ms | — | — | 0.124ms | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=1024 | 0.278ms | — | — | 71.3µs | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=4096 | 0.281ms | — | — | 0.120ms | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=16384 | 0.277ms | — | — | 0.148ms | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=65536 | 0.343ms | — | — | 0.290ms | — | — |
| local_op_bgk_scalar | cuda/fp64 | B=262144 | 0.944ms | — | — | 0.917ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=32 | 0.263ms | — | — | 0.103ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=256 | 0.267ms | — | — | 0.108ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=1024 | 0.276ms | — | — | 0.109ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=4096 | 0.274ms | — | — | 70.7µs | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=16384 | 0.272ms | — | — | 0.132ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=65536 | 0.273ms | — | — | 0.203ms | — | — |
| local_op_mrt_scalar | cuda/fp32 | B=262144 | 0.558ms | — | — | 0.517ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=32 | 0.271ms | — | — | 99.5µs | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=256 | 0.286ms | — | — | 0.124ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=1024 | 0.275ms | — | — | 0.109ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=4096 | 0.275ms | — | — | 0.120ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=16384 | 0.270ms | — | — | 0.146ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=65536 | 0.340ms | — | — | 0.291ms | — | — |
| local_op_mrt_scalar | cuda/fp64 | B=262144 | 0.945ms | — | — | 0.918ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：14 组，不合格 0 组
- 加速卡候选择优实测记录（共 140 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op_bgk/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.115ms | 0.0s |  |
| local_op_bgk/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A1-opt-c | cuda_graph | OK | 7.712ms | 0.0s |  |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp32/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.256ms | 2.3s |  |
| local_op_bgk/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.117ms | 0.0s |  |
| local_op_bgk/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=262144/A1-opt-c | cuda_graph | OK | 7.922ms | 0.0s |  |
| local_op_bgk/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.382ms | 0.4s |  |
| local_op_bgk/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.217ms | 0.0s |  |
| local_op_bgk/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 98.8µs | 0.0s |  |
| local_op_bgk_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.319ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.187ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 8.680ms | 0.0s |  |
| local_op_bgk_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_bgk_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_bgk_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 99.4µs | 0.3s |  |
| local_op_bgk_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.916ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.114ms | 0.0s |  |
| local_op_bgk_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 9.612ms | 0.1s |  |
| local_op_bgk_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_bgk_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_bgk_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_bgk_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.142ms | 0.2s |  |
| local_op_mrt/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A1-opt-c | cuda_graph | OK | 7.714ms | 0.0s |  |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp32/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.117ms | 0.0s |  |
| local_op_mrt/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A1-opt-c | cuda_graph | OK | 9.443ms | 0.1s |  |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.103ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.515ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.186ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 5.444ms | 0.0s |  |
| local_op_mrt_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_mrt_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_mrt_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 98.8µs | 0.0s |  |
| local_op_mrt_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.914ms | 0.0s |  |
| local_op_mrt_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.207ms | 0.4s |  |
| local_op_mrt_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 11.938ms | 0.1s |  |
| local_op_mrt_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_mrt_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_mrt_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_mrt_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 334 条）：
  - cuda [local_op_bgk/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_bgk/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op_bgk/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_bgk/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op_bgk/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_bgk/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op_bgk/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_bgk/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op_bgk/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_bgk_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp32 B=32 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=32 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp64 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp32 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp64 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp64 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp64 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp32 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp32 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp32 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp64 B=4096 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=4096 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp64 B=4096 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_bgk cuda/fp64 B=4096 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_bgk_scalar cuda/fp64 B=4096 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_bgk_scalar cuda/fp64 B=4096 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_bgk cuda/fp32 B=4096 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op_bgk cuda/fp32 B=4096 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- （其余 158 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c12.py --out results/C12 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144 --scan-grids 17 33
```

```text
TEST_RESULT:
  case: C12
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 476
  rows_ok: 278
  rows_negative: 198
  compile_failures: 334
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 4.101e-10
```
