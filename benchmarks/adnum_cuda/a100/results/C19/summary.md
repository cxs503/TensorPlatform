# C19 — 一维热力耦合非线性单元与全耦合求解 AD（TensorFEM） (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `67245e91722d`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：364（OK=170, 异常/负面=194）
- FP64 全方法相对解析参考最大误差：`2.049e-12`

## 摘要 / Abstract
本目录记录 `C19` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C19` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c19.py`：`Material(E=1000, α=0.02, c=2, T_ref=10, k=0.1, nonlin=4)`，局部算子 `dt=0.01, h=1/64, q~0.02N(0,1) (seed=42), old=0.9q`；求解器为 8 步制造解全耦合隐式步进（`final=0.1, dt=0.0125`），附制造解误差与离散能量平衡核验。
- `local_op`：单批次 `B` 个 4-DOF 单元 `[u0,u1,θ0,θ1]` 的 4×4 非对称雅可比。`A0` 为原仓 `element_residual`，`A1-orig` 为原仓 `element_jacobian(backend='analytic')`，`A1-opt` 为消除 `_basis` 重复分配与矩阵拼接开销的闭式解析基线，`A2` 为中心差分，`A3-orig` 为原仓 `element_jacobian(backend='ad')`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。
- `local_op_scalar`：因热力耦合完整残差非变分（`K_ut ≠ K_tu^T` 且导热非线性），标量目标取热弹性力学势能 `W_mech(u,θ) = h(½Eε² − βθ̄ε)`（一阶梯度与力学残差及耦合项解析一致）。
- `assembly` 与 `solver`：`size` 为单元数 `nc`（总自由度 `2(nc+1)`，自由自由度 `2(nc-1)`），默认 5 档 `16/32/64/128/256`。原仓 `ThermoelasticLine` 强校验 CPU FP64 与 scipy `spsolve`（CUDA/FP32 如实记 UNSUPPORTED）；设备端求解器复现原仓全耦合 Newton（`max|r[free]| ≤ tol`、`max_iterations=30`、12 步减半线搜索且保持 `T_ref+θ>0`），参考解取原仓 `analytic` 全耦合 CPU FP64 终态。
- FP32 组：求解器容差放宽为 `tol=1e-4`（不替代 FP64 验收主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | nc=16(dof=34) | — | — | 1.134ms (A1-opt) | 5.003ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | nc=32(dof=66) | — | — | 1.117ms (A1-opt) | 4.987ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | nc=64(dof=130) | — | — | 1.143ms (A1-opt) | 5.083ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | nc=128(dof=258) | — | — | 1.146ms (A1-opt) | 5.026ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | nc=256(dof=514) | — | — | 1.611ms (A1-opt) | 5.059ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | nc=16(dof=34) | — | — | 1.119ms (A1-opt) | 5.012ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | nc=32(dof=66) | — | — | 1.145ms (A1-opt) | 5.057ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | nc=64(dof=130) | — | — | 1.146ms (A1-opt) | 5.090ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | nc=128(dof=258) | — | — | 1.139ms (A1-opt) | 5.161ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | nc=256(dof=514) | — | — | 1.147ms (A1-opt) | 5.112ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 0.505ms | 0.497ms | 0.158ms (A1-opt-c) | 4.350ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.510ms | 0.517ms | 0.177ms (A1-opt-c) | 4.379ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.496ms | 0.511ms | 0.174ms (A1-opt-c) | 4.407ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.515ms | 0.537ms | 0.180ms (A1-opt-c) | 4.431ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.498ms | 0.519ms | 0.196ms (A1-opt-c) | 4.402ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.503ms | 0.522ms | 0.246ms (A1-opt-c) | 6.218ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.575ms | 0.644ms | 0.471ms (A1-opt-c) | 5.019ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.552ms | 0.592ms | 0.121ms (A1-opt-c) | 4.980ms | 0.212s | 3.903ms (A4-rev) | — (—) | 32.13x | 7.89x | 54.3x | — |
| local_op | cuda/fp64 | B=256 | 0.511ms | 0.512ms | 0.178ms (A1-opt-c) | 4.520ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.505ms | 0.518ms | 0.187ms (A1-opt-c) | 4.429ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.507ms | 0.523ms | 0.196ms (A1-opt-c) | 5.280ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.518ms | 0.535ms | 0.212ms (A1-opt-c) | 4.487ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 1.400ms | 0.541ms | 0.171ms (A1-opt-c) | 4.699ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.872ms | 0.871ms | 0.634ms (A1-opt-c) | 5.111ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.124ms | — | 51.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.124ms | — | 69.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.124ms | — | 71.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.125ms | — | 72.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.125ms | — | 75.7µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.134ms | — | 86.6µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.129ms | — | 0.139ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.122ms | — | 68.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.124ms | — | 72.1µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.126ms | — | 74.0µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.125ms | — | 76.8µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.126ms | — | 80.2µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.137ms | — | 92.9µs (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.130ms | — | 0.168ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | nc=16(dof=34) | — | — | 21.615ms (A1-opt) | 52.920ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | nc=32(dof=66) | — | — | 23.433ms (A1-opt) | 53.465ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | nc=64(dof=130) | — | — | 25.507ms (A1-opt) | 55.401ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | nc=128(dof=258) | — | — | 37.800ms (A1-opt) | 79.248ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | nc=256(dof=514) | — | — | 35.655ms (A1-opt) | 62.345ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | nc=16(dof=34) | — | — | 40.503ms (A1-opt) | 0.102s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | nc=32(dof=66) | — | — | 41.666ms (A1-opt) | 0.104s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | nc=64(dof=130) | — | — | 44.231ms (A1-opt) | 0.107s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | nc=128(dof=258) | — | — | 47.448ms (A1-opt) | 0.110s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | nc=256(dof=514) | — | — | 75.416ms (A1-opt) | 0.162s | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.124ms | — | — | 65.1µs | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.124ms | — | — | 67.5µs | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.124ms | — | — | 67.8µs | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.125ms | — | — | 54.2µs | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.125ms | — | — | 74.9µs | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.134ms | — | — | 87.6µs | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.129ms | — | — | 68.8µs | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.122ms | — | — | 66.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.124ms | — | — | 70.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.126ms | — | — | 72.9µs | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.125ms | — | — | 75.5µs | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.126ms | — | — | 80.1µs | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.137ms | — | — | 94.6µs | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.130ms | — | — | 0.139ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.161ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.469ms | 0.0s |  |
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
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.107ms | 3.9s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.163ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.609ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.353ms | 2.0s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 64.1µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 67.0µs | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 51.0µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.138ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 65.6µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.138ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 67.1µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.175ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 169 条）：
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
- `local_op cuda/fp64 B=32 A5`: **ERROR** — TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=1024 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=4096 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=4096 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- （其余 154 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c19.py --out results/C19 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C19
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 364
  rows_ok: 170
  rows_negative: 194
  compile_failures: 169
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.049e-12
```
