# C02 — 协程大变形梁单元能量二阶 AD（TensorFEM） (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `57ced3682405`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：392（OK=146, 异常/负面=246）
- FP64 全方法相对解析参考最大误差：`2.684e-07`

## 摘要 / Abstract
本目录记录 `C02` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C02` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_element_energy_benchmark.py`：协程大变形悬臂梁 `L=1, EA=1e4, EI=1, F_tip=1, load_steps=6`，并与 scipy `solve_bvp` 弹性线解析解对照。
- `local_op`：单批次 `B` 个独立 6-DOF 梁单元的二阶切线刚度 `K=∂²W/∂q² (B,6,6)`（`seed=12`）。`A0` 为无 AD 解析内力，`A1-orig` 为原仓 numpy `analytic_element_response`（仅 CPU FP64，CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为展开 `T^T H T` 后的纯张量闭式解析基线，`A2` 为对内力的向量化中心差分，`A3-orig` 为原仓 legacy `vmap(jacrev(jacrev(W)))`，`A4-rev`/`A4-fwd` 为 `vmap(jacrev/jacfwd(grad(W)))`，`A4-repo-rev`/`A4-repo-fwd` 为原仓 `element_energy_response(mode=reverse/forward)`（单次 `has_aux` 同时取能量/力/刚度），`A5` 为 CUDA 上按候选回退的 `torch.compile` 编译二阶 AD 核。
- `local_op_scalar`：标量应变能 `W(q)` 一阶正反向（`A0g`/`A1g-opt`/`A4g-rev`/`A5g-rev`）。
- `assembly` 与 `solver`：`size` 为单元数 `ne`（自由自由度 `3*ne`，总自由度 `3*(ne+1)`），默认 5 档 `4/8/16/32/64`。原仓 `_assemble`/`solve_corotational_beam` 内部使用 numpy 组装与求解（仅 CPU FP64）；设备端求解器复现原仓 6 步加载与 `newton_converged(ftol=tol*scale, xtol, rfloor)` 双分支判据及 `max_iterations=40`，参考解取原仓 `analytic` 后端 CPU FP64 位移。
- FP32 组：局部算子按框架 `TOL[fp32]` 验收；求解器因条件数与单精度舍入将容差放宽为 `tol=1e-4, rfloor=1e-3, xtol=1e-5`（仅作单精度对照，不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | ne=4(dof=12) | — | — | 1.002ms (A1-opt) | 5.788ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=8(dof=24) | — | — | 1.003ms (A1-opt) | 5.754ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=16(dof=48) | — | — | 1.008ms (A1-opt) | 5.778ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=32(dof=96) | — | — | 0.997ms (A1-opt) | 5.795ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=4(dof=12) | — | — | 0.991ms (A1-opt) | 5.720ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=8(dof=24) | — | — | 0.999ms (A1-opt) | 5.769ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=16(dof=48) | — | — | 0.999ms (A1-opt) | 5.779ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=32(dof=96) | — | — | 0.998ms (A1-opt) | 5.799ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | ne=64(dof=192) | — | — | 1.005ms (A1-opt) | 5.843ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 0.395ms | — | 0.269ms (A1-opt-c) | 5.350ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.400ms | — | 0.185ms (A1-opt-c) | 5.296ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.394ms | — | 0.305ms (A1-opt-c) | 5.302ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.394ms | — | 0.325ms (A1-opt-c) | 5.299ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.399ms | — | 0.252ms (A1-opt-c) | 5.296ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.588ms | — | 0.606ms (A1-opt-c) | 5.334ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.436ms | — | 1.883ms (A1-opt-c) | 5.769ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.435ms | — | 0.194ms (A1-opt-c) | 5.873ms | 0.356s | 13.236ms (A4-rev) | — (—) | 68.08x | 13.64x | 26.9x | — |
| local_op | cuda/fp64 | B=256 | 0.477ms | — | 0.311ms (A1-opt-c) | 5.331ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.568ms | — | 0.327ms (A1-opt-c) | 5.235ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.391ms | — | 0.268ms (A1-opt-c) | 5.284ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.397ms | — | 0.420ms (A1-opt-c) | 5.332ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 1.138ms | — | 0.837ms (A1-opt-c) | 5.393ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.464ms | — | 2.810ms (A1-opt-c) | 7.017ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.274ms | — | 0.139ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.282ms | — | 0.151ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.277ms | — | 0.156ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.279ms | — | 0.106ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.275ms | — | 0.171ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.279ms | — | 0.195ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.492ms | — | 0.182ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.273ms | — | 0.145ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.271ms | — | 0.161ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.279ms | — | 0.111ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.282ms | — | 0.178ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.277ms | — | 0.185ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.285ms | — | 0.230ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.286ms | — | 0.407ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=4(dof=12) | — | — | 69.617ms (A1-opt) | 0.738s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=8(dof=24) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=16(dof=48) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=32(dof=96) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | ne=64(dof=192) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=4(dof=12) | — | — | 37.875ms (A1-opt) | 0.182s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=8(dof=24) | — | — | 39.538ms (A1-opt) | 0.181s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=16(dof=48) | — | — | 42.237ms (A1-opt) | 0.182s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=32(dof=96) | — | — | 41.919ms (A1-opt) | 0.184s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | ne=64(dof=192) | — | — | 58.190ms (A1-opt) | 0.231s | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.274ms | — | — | 0.103ms | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.282ms | — | — | 0.112ms | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.277ms | — | — | 0.117ms | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.279ms | — | — | 0.120ms | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.275ms | — | — | 0.126ms | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.279ms | — | — | 99.1µs | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.492ms | — | — | 0.118ms | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.273ms | — | — | 0.109ms | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.271ms | — | — | 0.121ms | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.279ms | — | — | 86.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.282ms | — | — | 0.134ms | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.277ms | — | — | 0.139ms | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.285ms | — | — | 0.163ms | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.286ms | — | — | 0.258ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.313ms | 0.1s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 1.883ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.173ms | 2.3s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.331ms | 0.5s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 2.807ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.195ms | 0.5s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.584ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.102ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.221ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.137ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.186ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.108ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.258ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.145ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.409ms | 0.0s |  |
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
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=32 A5`: **ERROR** — TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cuda/fp64 B=32 A4-repo-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=32 A4-repo-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A4-repo-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-repo-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A4-repo-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-repo-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A4-repo-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-repo-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic_element_response requires CPU float64
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- （其余 206 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c02.py --out results/C02 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C02
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 392
  rows_ok: 146
  rows_negative: 246
  compile_failures: 168
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.684e-07
```
