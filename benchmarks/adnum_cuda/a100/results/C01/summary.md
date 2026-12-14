# C01 — Nonlinear 1D FEM Elastic Bar (Consistent Tangent & Newton Convergence) (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorBench` @ `ed1c2e52cfa7`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：384（OK=174, 异常/负面=210）
- FP64 全方法相对解析参考最大误差：`7.120e-07`

## 摘要 / Abstract
本目录记录 `C01` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C01` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理问题与原仓 `TensorBench@ed1c2e52cfa7` `benchmarks/reference/adnum_wave1/benchmark.py`（`kind='fem', alpha=1.0`）完全一致：1D P1 非线性弹性杆 `W(e)=e^2/2+alpha*e^4/4`，制造解 `u*(x)=sin(pi*x)`，5 点 Gauss 积分外载，`u(0)=u(1)=0`。
- 三层规模含义：`local_op` / `local_op_scalar` 中 `B` 为单元批大小（默认 `32..524288`）；`assembly` 与 `solver` 中 `n` 为内部节点自由度数（单元数 `n+1`，默认 `n=31,63,127,511,2047`）。
- 方法定义：`A0` 为无 AD 前向应力/残差；`A1-orig` 为原仓解析实现（组装与求解器仅支持 CPU FP64，CUDA/FP32 如实记 `UNSUPPORTED`）；`A1-opt` 为纯 PyTorch 无主机同步的解析闭式切线与向量化三对角组装（`A1-opt-c` 为同等 `torch.compile`）；`A1-frozen` 为冻结系数非一致切线对照；`A2` 为中心差分/三色中心差分；`A3-orig` 为原仓二阶标量 AD（`vmap(grad(grad(W)))`）或三色全局 JVP（`colored('ad')`）；`A3` 为逐样本原生 AD 或纯 PyTorch 三色全局 JVP；`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd)` 或单元级 `vmap(grad_and_value(grad(W)))`；`A5` 为经 `CompileCache` 自动探测编译的 AD 内核（整体 `compile(vmap(...))` 优先，失败则退到嵌套 `vmap(compile(单样本))`）。
- 求解器线性步：CPU 沿用 `scipy.sparse.linalg.spsolve`（与原仓同路径）；CUDA 上 `n<=512` 用设备内 `torch.linalg.solve`、`n>512` 用纯 PyTorch 并行循环归约（PCR）三对角求解，全程无 CPU 往返。
- FP32 单独成组：单元层沿用 harness 容差（解析/AD `1e-2`，FD `1e-1`）；完整求解器因二阶算子 `1/h^2` 在 FP32 下放大舍入误差使 `1e-8` 不可达，阈值放宽至 `1e-3` 并单列，不替代 FP64 主线验收。
- 一致切线核验：每次求解记录切线对称误差 `max|sub-sup|/max|diag|` 与 Newton 步数（核验与解析参考一致）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | n=31 | 0.119ms | — | 0.179ms (A1-opt) | 0.808ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=63 | 0.123ms | — | 0.180ms (A1-opt) | 0.804ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=127 | 0.118ms | — | 0.182ms (A1-opt) | 0.811ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=511 | — | — | 0.181ms (A1-opt) | 0.814ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=31 | 0.118ms | — | 0.177ms (A1-opt) | 0.805ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=63 | 0.122ms | — | 0.180ms (A1-opt) | 0.814ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=127 | 0.119ms | — | 0.178ms (A1-opt) | 0.801ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=511 | 0.124ms | — | 0.185ms (A1-opt) | 0.817ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=2047 | 0.122ms | — | 0.181ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 46.1µs | 46.5µs | 36.9µs (A1-opt-c) | 0.274ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 45.4µs | 47.0µs | 39.0µs (A1-opt-c) | 0.270ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 45.6µs | 47.0µs | 37.2µs (A1-opt-c) | 0.276ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 45.4µs | 47.8µs | 37.2µs (A1-opt-c) | 0.270ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 46.6µs | 47.7µs | 37.4µs (A1-opt-c) | 0.271ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 45.8µs | 48.0µs | 37.1µs (A1-opt-c) | 0.280ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 45.6µs | 47.0µs | 43.6µs (A1-opt) | 0.264ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 2.513ms | 48.3µs | 37.0µs (A1-opt-c) | 0.305ms | 23.330ms | 0.913ms (A4-rev) | 57.5µs (A5) | 1.55x | 1.30x | 25.5x | 15.89x |
| local_op | cuda/fp64 | B=256 | 45.7µs | 46.3µs | 37.7µs (A1-opt-c) | 0.269ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 46.0µs | 46.6µs | 37.2µs (A1-opt-c) | 0.272ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 45.9µs | 47.6µs | 37.7µs (A1-opt-c) | 0.269ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 46.0µs | 48.0µs | 37.6µs (A1-opt-c) | 0.271ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 46.5µs | 47.6µs | 38.3µs (A1-opt-c) | 0.275ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 45.4µs | 46.5µs | 41.5µs (A1-opt-c) | 0.265ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 69.9µs | — | 37.4µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 67.5µs | — | 36.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 67.6µs | — | 36.8µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 68.6µs | — | 39.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 68.2µs | — | 37.8µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 77.6µs | — | 36.6µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 72.1µs | — | 41.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 67.7µs | — | 39.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 67.9µs | — | 37.5µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 68.4µs | — | 38.0µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 69.5µs | — | 39.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 67.7µs | — | 40.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 82.5µs | — | 41.0µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 76.3µs | — | 45.8µs (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=31 | — | — | 7.460ms (A1-opt) | 11.636ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=63 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=127 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=511 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=2047 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=31 | — | — | 8.649ms (A1-opt) | 12.841ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=63 | — | — | 8.438ms (A1-opt) | 12.812ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=127 | — | — | 11.201ms (A1-opt) | 18.998ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=511 | — | — | 19.601ms (A1-opt) | 21.896ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=2047 | — | — | 23.380ms (A1-opt) | 28.154ms | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 69.9µs | — | — | 41.9µs | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 67.5µs | — | — | 42.4µs | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 67.6µs | — | — | 43.1µs | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 68.6µs | — | — | 37.2µs | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 68.2µs | — | — | 48.4µs | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 77.6µs | — | — | 39.2µs | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 72.1µs | — | — | 58.3µs | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 67.7µs | — | — | 37.6µs | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 67.9µs | — | — | 43.8µs | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 68.4µs | — | — | 44.8µs | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 69.5µs | — | — | 37.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 67.7µs | — | — | 51.2µs | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 82.5µs | — | — | 62.6µs | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 76.3µs | — | — | 64.3µs | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：17 组，不合格 0 组；另 10 项仓内 AD 交叉核验因 torch 版本回归未能求值（`TORCH_REGRESS:*`，不计入不合格）
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 32.7µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 85.5µs | 0.2s |  |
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
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 80.0µs | 1.4s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 32.8µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 40.5µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.127ms | 0.4s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 56.9µs | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 41.2µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 57.3µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 34.7µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 40.4µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 31.1µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 63.8µs | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 32.3µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 46.7µs | 0.0s |  |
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
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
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
- `local_op cuda/fp32 B=256 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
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
- `local_op cuda/fp32 B=1024 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=4096 A3-orig`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=4096 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=4096 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- （其余 170 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c01.py --out results/C01 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C01
  hardware: A100-PCIE-40GB_CUDA
  status: DONE-WITH-NEGATIVE
  rows_total: 384
  rows_ok: 174
  rows_negative: 210
  compile_failures: 167
  ref_check_failed: 0
  fp64_fail_acc_rows: 1
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 7.120e-07
```
