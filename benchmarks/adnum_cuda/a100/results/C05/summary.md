# C05 — 浅壳后屈曲能量二阶 AD 与平衡路径追踪（TensorFEM） (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `6af55760b531`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：412（OK=155, 异常/负面=257）
- FP64 全方法相对解析参考最大误差：`8.442e-08`

## 摘要 / Abstract
本目录记录 `C05` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C05` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c05.py`：浅壳条带 `L=1, A=100, D=1/1200, curvature=0.1`，8 步压缩后屈曲路径 `factor ∈ {0, 0.5, 0.9, 1.2, 1.4, 1.6, 1.8, 2.0}`（`factor=1.2` 施加 1.25 倍模态分支扰动），并记录与解析模态振幅/支反力的误差自检。
- `local_op`：固定 `ne=8 (nf=16)` 条带的批量状态刚度 `K(q) (B,16,16)`（`shortening=1.5*N_crit*L/A, seed=42`）。`A0` 为内力，`A1-orig`/`A3-orig` 逐样本调用原仓 `model.response(..., backend='analytic'|'ad')`（原仓 `_check` 强校验 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为无循环批量外积解析基线，`A4-rev`/`A4-fwd` 为对内力的一阶 `vmap(jac)`，`A4-hess-rev`/`A4-hess-fwd` 为对能量的二阶 `vmap(jac(grad))`；超宿主机内存保护阈值（`B*nf²*8 > 1.5GB`）的批量显式记 `OOM`。
- `local_op_scalar`：浅壳总势能 `E(q)` 一阶正反向（解析梯度即为 `force(q)`）。
- `assembly` 与 `solver`：`size` 为自由度 `nf=2*ne`，默认 5 档 `ne ∈ {8, 16, 32, 64, 128}`（前 3 档与示例一致）。设备端求解器复现原仓判据（`‖f‖₂ ≤ tol`、`max_iterations=30`、16 步减半线搜索、`eigvalsh((K+K^T)/2)[0] > 0` 稳定性校验），参考解取原仓 `analytic` 后端 CPU FP64 终态。
- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | ne=8(nf=16) | 0.114ms | — | 0.123ms (A1-opt) | 0.330ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=16(nf=32) | 0.114ms | — | 0.130ms (A1-opt) | 0.340ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=32(nf=64) | 0.119ms | — | 0.137ms (A1-opt) | 0.354ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=64(nf=128) | 0.121ms | — | 0.133ms (A1-opt) | 0.343ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=128(nf=256) | 0.127ms | — | 0.160ms (A1-opt) | 0.616ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=8(nf=16) | 0.120ms | — | 0.130ms (A1-opt) | 0.350ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=16(nf=32) | 0.114ms | — | 0.130ms (A1-opt) | 0.337ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=32(nf=64) | 0.114ms | — | 0.128ms (A1-opt) | 0.365ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=64(nf=128) | 0.119ms | — | 0.137ms (A1-opt) | 0.351ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=128(nf=256) | 0.118ms | — | 0.135ms (A1-opt) | 0.343ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 0.124ms | — | 62.5µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.124ms | — | 65.8µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.123ms | — | 72.3µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.133ms | — | 98.6µs (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.126ms | — | 0.221ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.165ms | — | 0.627ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.362ms | — | 2.375ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.138ms | — | 62.8µs (A1-opt-c) | 6.339ms | 68.597ms | 1.966ms (A4-rev) | 98.0µs (A5) | 1.56x | 0.60x | 34.9x | 20.06x |
| local_op | cuda/fp64 | B=256 | 0.125ms | — | 68.9µs (A1-opt-c) | 7.731ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.152ms | — | 76.2µs (A1-opt-c) | 5.634ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.129ms | — | 79.8µs (A1-opt-c) | 5.646ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.129ms | — | 0.362ms (A1-opt) | 7.540ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 0.214ms | — | 0.999ms (A1-opt) | 10.135ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.595ms | — | 3.777ms (A1-opt) | 27.999ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.165ms | — | 41.5µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.165ms | — | 60.6µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.166ms | — | 61.6µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.172ms | — | 65.0µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.165ms | — | 76.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.187ms | — | 0.131ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.437ms | — | 0.364ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.166ms | — | 56.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.165ms | — | 58.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.170ms | — | 42.8µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.170ms | — | 65.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.169ms | — | 82.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.239ms | — | 0.184ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.628ms | — | 0.560ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=8(nf=16) | — | — | 9.536ms (A1-opt) | 12.949ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=16(nf=32) | — | — | 10.909ms (A1-opt) | 14.301ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=32(nf=64) | — | — | — | 15.469ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=64(nf=128) | — | — | — | 17.635ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=128(nf=256) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=8(nf=16) | — | — | 17.420ms (A1-opt) | 23.251ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=16(nf=32) | — | — | 19.156ms (A1-opt) | 25.210ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=32(nf=64) | — | — | 18.928ms (A1-opt) | 24.801ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=64(nf=128) | — | — | 26.178ms (A1-opt) | 32.044ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=128(nf=256) | — | — | 62.444ms (A1-opt) | 68.888ms | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.165ms | — | — | 71.0µs | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.165ms | — | — | 73.3µs | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.166ms | — | — | 72.8µs | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.172ms | — | — | 77.5µs | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.165ms | — | — | 58.9µs | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.187ms | — | — | 0.157ms | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.437ms | — | — | 0.423ms | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.166ms | — | — | 67.7µs | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.165ms | — | — | 71.0µs | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.170ms | — | — | 49.3µs | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.170ms | — | — | 57.0µs | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.169ms | — | — | 0.100ms | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.239ms | — | — | 0.214ms | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.628ms | — | — | 0.639ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 62.0µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 2.915ms | 0.0s |  |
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
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.141ms | 3.3s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 61.6µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 4.790ms | 0.1s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.326ms | 2.1s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 95.9µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 93.2µs | 0.1s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.422ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 40.4µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.381ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 67.3µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.638ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 55.1µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.633ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 167 条）：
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
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=32 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=32 A4-hess-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=32 A4-hess-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.430e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=32 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A4-hess-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-hess-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A4-hess-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-hess-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.331e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp32 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A4-hess-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-hess-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 free DOFs and shortening required
- （其余 217 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c05.py --out results/C05 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C05
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 412
  rows_ok: 155
  rows_negative: 257
  compile_failures: 167
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.442e-08
```
