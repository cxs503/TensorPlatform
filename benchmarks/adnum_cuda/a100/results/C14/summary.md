# C14 — Hertz Contact Pair Implicit Midpoint & Tangent Stiffness (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorDEM` @ `44e2de5f5131`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：324（OK=150, 异常/负面=174）
- FP64 全方法相对解析参考最大误差：`7.300e-07`

## 摘要 / Abstract
本目录记录 `C14` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C14` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（size=`B=` 接触对批量，默认 32..524288）：沿用 `examples/adnum_c14.py` 参数 `(R=0.1, E*=1e6, R_eff=0.025)` 与 seed=23，50% 有效接触 (`r∈[0.097,0.0985]`) / 50% 分离 (`r∈[0.1015,0.103]`)；避开 `|r-R|<1.5e-3` 的 $C^1$ 接触起裂尖点（$\delta^{3/2}$ 三阶导发散，中心差分 `h=7.3e-6` 会失阶）。
- `A0`：无校验/无主机同步的批量 Hertz 法向力 `F(q)`；`A1-orig`：原仓 `hertz_pair_response(..., backend='analytic')`（含 `_validate` 主机同步与 FP64-only 校验，FP32 诚实报 UNSUPPORTED）；`A1-opt`：去校验/去同步的闭式切线刚度 `-k(n⊗n)+(mag/r)(I-n⊗n)`；`A3-orig`：原仓 `backend='ad'`（`vmap(jacrev)` 含 `_validate`）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。
- `local_op_scalar`：自然标量接触势能 `U(q)=(8/15)E*√R_eff δ^(5/2)` 及其解析梯度 `∇U=-F`（`A1g-opt`），与 `autograd.grad`（`A4g-rev`/`A5g-rev`）对标正反向开销比。
- `step`（size=`B=` 批量接触对，默认 32..16384，`dt=TC/40`）与 `solver`（对心弹性碰撞完整轨迹，`div=20/40/80`，`steps=ceil(1.2*div)`，单接触对 `(1,3)`）：设备端薄适配器 `midpoint_step_dev` 绕过 `_validate` 并支持 FP32/CUDA，保持与原仓 `hertz_midpoint_step` 完全一致的残差定义、max-norm 收敛判据（FP64 `tol=1e-12`，FP32 单独放宽至 `tol=1e-6` 以匹配 `dt·v≈3.6e-5` 步长量级并高于 FP32 舍入底噪）、`max_iterations=20` 与 12 步回溯；参考解均为原仓 `backend='analytic'` 在 CPU FP64 的解。
- 已知边界：单接触对轨迹 `solver` 在 CUDA 上受核启动开销主导，易出现 GPU 慢于 CPU 的性能反转；原仓 `A1-orig`/`A3-orig` 在 FP32 上因 FP64-only 校验返回 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op | cuda/fp32 | B=32 | 0.139ms | — | 72.4µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.139ms | — | 77.6µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.140ms | — | 79.8µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.139ms | — | 82.2µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.144ms | — | 88.3µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.146ms | — | 0.107ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.147ms | — | 0.195ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.139ms | 0.405ms | 75.7µs (A1-opt-c) | 1.322ms | 95.107ms | 1.897ms (A4-fwd) | 94.0µs (A5) | 1.24x | 0.45x | 50.1x | 20.18x |
| local_op | cuda/fp64 | B=256 | 0.166ms | 0.397ms | 82.6µs (A1-opt-c) | 1.212ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.138ms | 0.390ms | 53.0µs (A1-opt-c) | 1.205ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.139ms | 0.404ms | 88.1µs (A1-opt-c) | 1.254ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.138ms | 0.421ms | 94.4µs (A1-opt-c) | 1.214ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 0.142ms | 0.413ms | 0.124ms (A1-opt-c) | 1.226ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.139ms | 0.544ms | 0.294ms (A1-opt-c) | 1.269ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.147ms | — | 57.4µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.137ms | — | 62.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.140ms | — | 43.5µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.142ms | — | 64.5µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.140ms | — | 67.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.145ms | — | 73.4µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.149ms | — | 98.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.139ms | — | 41.3µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.139ms | — | 65.4µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.131ms | — | 66.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.144ms | — | 68.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.143ms | — | 48.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.154ms | — | 77.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.144ms | — | 82.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | div=20(steps=24) | — | — | 20.816ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | div=40(steps=48) | — | — | 36.303ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | div=80(steps=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | div=20(steps=24) | — | 60.283ms | 35.713ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | div=40(steps=48) | — | 0.110s | 63.960ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | div=80(steps=96) | — | 0.164s | 86.202ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp32 | B=32 | — | — | 1.083ms (A1-opt) | 2.058ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp32 | B=256 | — | — | 1.539ms (A1-opt) | 2.938ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp32 | B=1024 | — | — | 1.131ms (A1-opt) | 2.161ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp32 | B=4096 | — | — | 1.133ms (A1-opt) | 2.136ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp32 | B=16384 | — | — | 4.294ms (A1-opt) | 4.853ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp64 | B=32 | — | 3.034ms | 1.891ms (A1-opt) | 3.838ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp64 | B=256 | — | 4.118ms | 2.618ms (A1-opt) | 5.395ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp64 | B=1024 | — | 3.061ms | 1.904ms (A1-opt) | 3.921ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp64 | B=4096 | — | 4.663ms | 1.863ms (A1-opt) | 3.861ms | — | — (—) | — (—) | — | — | — | — |
| step | cuda/fp64 | B=16384 | — | 3.350ms | 1.959ms (A1-opt) | 3.964ms | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.147ms | — | — | 55.1µs | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.137ms | — | — | 56.9µs | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.140ms | — | — | 58.7µs | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.142ms | — | — | 61.5µs | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.140ms | — | — | 65.1µs | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.145ms | — | — | 52.7µs | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.149ms | — | — | 92.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.139ms | — | — | 42.5µs | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.139ms | — | — | 60.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.131ms | — | — | 61.7µs | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.144ms | — | — | 65.0µs | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.143ms | — | — | 71.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.154ms | — | — | 83.5µs | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.144ms | — | — | 0.109ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：15 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 70.9µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.192ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 75.2µs | 3.1s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 73.6µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.293ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.160ms | 1.6s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.160ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 54.5µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 90.7µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 56.1µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 98.1µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 56.3µs | 0.2s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.107ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 40.2µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.104ms | 0.3s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 168 条）：
  - cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
  - cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=3.924e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=32 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=5.053e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=4.669e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 separation with shape (...,3) required
- `local_op cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- （其余 134 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c14.py --out results/C14 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C14
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 324
  rows_ok: 150
  rows_negative: 174
  compile_failures: 168
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 7.300e-07
```
