# C20 — Nonlinear Added-Mass FSI Coupling & Monolithic Newton (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorPhysics` @ `33c1fafba429`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：248（OK=105, 异常/负面=143）
- FP64 全方法相对解析参考最大误差：`8.271e-11`

## 摘要 / Abstract
本目录记录 `C20` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C20` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（固定 `n=16` 即 `2n=32` 耦合 DOF，`beta=2.0, dt=0.025`，size=`n16_B=` 状态批量，默认 32..32768）：`A1-orig`/`A3-orig` 逐样本调用原仓 `AddedMassSystem.jacobian`（CPU FP64 only，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步批量解析 `(2n)×(2n)` 雅可比组装；`A4-rev/fwd` 与 `A5` 为 `vmap(jacrev/jacfwd)` 与 CUDA 编译版。
- `local_op_scalar`：自然标量残差能量 `0.5||R(z)||_2^2` 及其 `O(n^2)` 直接解析梯度 `A1g-opt = J^T R`（不显式组装稠密雅可比），与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 自由度档位，默认 `4, 16, 64, 128`，对应 `2n=8/32/128/256` 耦合未知数，`beta=2.0`，8 步至 `T=0.2`）：设备端整体牛顿求解器 `monolithic_step_dev` 严格保持原仓同一残差、L2 收敛判据（FP64 `tol=1e-10`, `max_iterations=80`, 12 步减半回溯及终态残差校验）；FP32 独立放宽至 `tol=1e-3, fd_step=2e-3`（不替代 FP64 验收）；原仓 `A1-orig`/`A3-orig` 在 CUDA/FP32 均诚实报 UNSUPPORTED。
- `coupling_regime`（CPU FP64，`n=16`，`beta=0.2, 2.0, 12.0`）：复现 `examples/adnum_c20.py` 的强附加质量耦合发散边界——无松弛分区法 `part-none` 在 `beta>=2.0` 触发 `CouplingFailure`，适配层将其诚实映射为 `NO_CONVERGE`（绝不伪造成功）；加速分区法 `part-aitken`/`part-iqn-ils` 以更高迭代开销收敛，而整体牛顿 `A1-opt`/`A4-rev` 全程稳定收敛至机器精度。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op | cuda/fp32 | n16_B=32 | 0.179ms | — | 0.277ms (A1-opt) | 14.434ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | n16_B=256 | 0.177ms | — | 0.274ms (A1-opt) | 14.543ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | n16_B=1024 | 0.178ms | — | 0.273ms (A1-opt) | 14.700ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | n16_B=4096 | 0.179ms | — | 0.280ms (A1-opt) | 14.716ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | n16_B=16384 | 0.182ms | — | 0.365ms (A1-opt) | 16.741ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | n16_B=32768 | 0.180ms | — | 0.544ms (A1-opt) | 19.922ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | n16_B=32 | 0.197ms | — | 0.147ms (A1-opt-c) | 16.376ms | 93.332ms | 3.046ms (A4-rev) | 0.142ms (A5) | 0.97x | 0.48x | 30.6x | 21.39x |
| local_op | cuda/fp64 | n16_B=256 | 0.175ms | — | 0.281ms (A1-opt) | 17.226ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | n16_B=1024 | 0.212ms | — | 0.279ms (A1-opt) | 14.501ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | n16_B=4096 | 0.180ms | — | 0.279ms (A1-opt) | 15.036ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | n16_B=16384 | 0.181ms | — | 0.398ms (A1-opt) | 17.654ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | n16_B=32768 | 0.204ms | — | 0.730ms (A1-opt) | 20.430ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=32 | 0.231ms | — | 0.105ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=256 | 0.230ms | — | 67.6µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=1024 | 0.228ms | — | 0.113ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=4096 | 0.229ms | — | 0.124ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=16384 | 0.225ms | — | 0.148ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | n16_B=32768 | 0.234ms | — | 0.193ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=32 | 0.227ms | — | 68.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=256 | 0.222ms | — | 0.112ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=1024 | 0.223ms | — | 0.115ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=4096 | 0.609ms | — | 83.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=16384 | 0.234ms | — | 0.181ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | n16_B=32768 | 0.279ms | — | 0.256ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=4(2n=8,b=2.0) | — | — | 9.455ms (A1-opt) | 10.723ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=16(2n=32,b=2.0) | — | — | 10.140ms (A1-opt) | 11.532ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=64(2n=128,b=2.0) | — | — | 12.945ms (A1-opt) | 14.331ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=128(2n=256,b=2.0) | — | — | 17.265ms (A1-opt) | 17.298ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=4(2n=8,b=2.0) | — | — | 15.110ms (A1-opt) | 17.889ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=16(2n=32,b=2.0) | — | — | 17.142ms (A1-opt) | 19.852ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=64(2n=128,b=2.0) | — | — | 23.057ms (A1-opt) | 24.108ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=128(2n=256,b=2.0) | — | — | 32.390ms (A1-opt) | 26.888ms | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | n16_B=32 | 0.231ms | — | — | 86.1µs | — | — |
| local_op_scalar | cuda/fp32 | n16_B=256 | 0.230ms | — | — | 90.3µs | — | — |
| local_op_scalar | cuda/fp32 | n16_B=1024 | 0.228ms | — | — | 93.4µs | — | — |
| local_op_scalar | cuda/fp32 | n16_B=4096 | 0.229ms | — | — | 0.101ms | — | — |
| local_op_scalar | cuda/fp32 | n16_B=16384 | 0.225ms | — | — | 78.8µs | — | — |
| local_op_scalar | cuda/fp32 | n16_B=32768 | 0.234ms | — | — | 0.167ms | — | — |
| local_op_scalar | cuda/fp64 | n16_B=32 | 0.227ms | — | — | 58.0µs | — | — |
| local_op_scalar | cuda/fp64 | n16_B=256 | 0.222ms | — | — | 92.5µs | — | — |
| local_op_scalar | cuda/fp64 | n16_B=1024 | 0.223ms | — | — | 95.7µs | — | — |
| local_op_scalar | cuda/fp64 | n16_B=4096 | 0.609ms | — | — | 71.9µs | — | — |
| local_op_scalar | cuda/fp64 | n16_B=16384 | 0.234ms | — | — | 0.150ms | — | — |
| local_op_scalar | cuda/fp64 | n16_B=32768 | 0.279ms | — | — | 0.139ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：10 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/n16_B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/n16_B=32/A1-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp32/n16_B=32768/A1-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/n16_B=32768/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32/A1-opt-c | torch.compile(static) | OK | 0.131ms | 3.9s |  |
| local_op/fp64/n16_B=32/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/n16_B=32768/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32768/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/n16_B=32768/A1-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32/A5 | compile(vmap(jacrev), static) | OK | 0.208ms | 1.5s |  |
| local_op/fp64/n16_B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 89.9µs | 0.0s |  |
| local_op/fp64/n16_B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32768/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32768/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/n16_B=32768/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32/A0g-c | cuda_graph | OK | 85.2µs | 0.0s |  |
| local_op_scalar/fp32/n16_B=32768/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32768/A0g-c | cuda_graph | OK | 0.166ms | 0.0s |  |
| local_op_scalar/fp32/n16_B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32/A1g-opt-c | cuda_graph | OK | 0.103ms | 0.0s |  |
| local_op_scalar/fp32/n16_B=32768/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32768/A1g-opt-c | cuda_graph | OK | 0.193ms | 0.0s |  |
| local_op_scalar/fp32/n16_B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/n16_B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32768/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/n16_B=32768/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/n16_B=32768/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32/A0g-c | cuda_graph | OK | 56.5µs | 0.2s |  |
| local_op_scalar/fp64/n16_B=32768/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32768/A0g-c | cuda_graph | OK | 0.139ms | 0.0s |  |
| local_op_scalar/fp64/n16_B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32/A1g-opt-c | cuda_graph | OK | 67.1µs | 0.0s |  |
| local_op_scalar/fp64/n16_B=32768/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32768/A1g-opt-c | cuda_graph | OK | 0.254ms | 0.0s |  |
| local_op_scalar/fp64/n16_B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/n16_B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32768/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/n16_B=32768/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/n16_B=32768/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 165 条）：
  - cuda [local_op/fp32/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=1024/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/n16_B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=16384/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/n16_B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=256/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/n16_B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_op/fp32/n16_B=32/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/n16_B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cuda/fp64 n16_B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=32 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op_scalar cuda/fp64 n16_B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 n16_B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 n16_B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32 A1-opt-c`: **UNSUPPORTED** — all A1-opt-c accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 n16_B=32 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=32 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 n16_B=32 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 n16_B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 n16_B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 n16_B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 n16_B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 n16_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=256 A1-opt-c`: **UNSUPPORTED** — all A1-opt-c accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 n16_B=256 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 n16_B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 n16_B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 n16_B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 n16_B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 n16_B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 n16_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=256 A1-opt-c`: **UNSUPPORTED** — all A1-opt-c accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 n16_B=256 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp32 n16_B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 n16_B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 n16_B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 n16_B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 n16_B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 n16_B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 n16_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=1024 A1-opt-c`: **UNSUPPORTED** — all A1-opt-c accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 n16_B=1024 A3-orig`: **UNSUPPORTED** — ValueError: repo AddedMassSystem.jacobian is CPU FP64 only
- `local_op cuda/fp64 n16_B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 n16_B=1024 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 n16_B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 n16_B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 n16_B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 n16_B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- （其余 103 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c20.py --out results/C20 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 32768
```

```text
TEST_RESULT:
  case: C20
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 248
  rows_ok: 105
  rows_negative: 143
  compile_failures: 165
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 8.271e-11
```
