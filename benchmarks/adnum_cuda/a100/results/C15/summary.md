# C15 — Bond-Break Event Sensitivity & Implicit Event-Time Differentiation (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorDEM` @ `aaab03322b07`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：324（OK=155, 异常/负面=169）
- FP64 全方法相对解析参考最大误差：`5.537e-09`

## 摘要 / Abstract
本目录记录 `C15` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C15` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（size=`B=` 键参数批量，默认 32..524288）：沿用 `examples/adnum_c15.py` `BondEventModel(m=0.5, L0=1.0, T=0.45)` 与 seed=42，奇偶样本分别位于断裂分支 (`ratio∈[0.25,0.70]`) 与未断分支 (`ratio∈[1.25,1.70]`)，远离 grazing 奇点。
- `A0`：无主机同步的闭式事件流 `(x(T), v(T), E_rel, tau)`；`A1-orig`：原仓 `BondEventModel.jacobian(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt`：去 `_check`/去 grazing 同步的设备无关解析 4×3 雅可比；`A3-orig`：原仓 `backend='ad'`（CPU FP64 only）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。
- `local_op_scalar`：自然标量终态位移 `x(T)`（显式依赖断裂事件时间 `tau`）及其直接解析梯度 `A1g-opt`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`B=` 批量，默认 64..16384）：完整事件驱动求解器，通过 8 步 Newton 数值求根解事件方程 `(v/w)sin(w*tau)-L0*eps=0`（不依赖 `asin` 闭式公式，在 `[0.25,0.70]` 上二次收敛至 FP64 机器精度），对比 `A1-opt`（Newton 求根 + 隐函数定理 IFT 解析灵敏度）、`A2`（中心差分穿求根器）、`A4-rev/fwd` 与 `A5`（AD 穿透展开 Newton 迭代），以原仓 `A1-orig` CPU FP64 为参考。
- 负对照实测（B=256 CPU FP64，与 `examples/adnum_c15.py` 一致）：冻结事件时间 `backend='frozen'` 雅可比相对误差 `1.000e+00`（漏掉事件时间灵敏度即 O(1) 错解）；半隐式 Euler 离散采样 `sampled` 随步数 16/64/256/1024 相对误差 `16:5.59e-02, 64:1.42e-02, 256:3.55e-03, 1024:8.89e-04`。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op | cuda/fp32 | B=32 | 0.327ms | — | 0.141ms (A1-opt-c) | 2.256ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.334ms | — | 0.253ms (A1-opt-c) | 2.299ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.333ms | — | 0.260ms (A1-opt-c) | 2.287ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.334ms | — | 0.158ms (A1-opt-c) | 2.255ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.329ms | — | 0.303ms (A1-opt-c) | 2.283ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.335ms | — | 0.403ms (A1-opt-c) | 2.288ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.330ms | — | 0.799ms (A1-opt-c) | 2.352ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.348ms | — | 0.142ms (A1-opt-c) | 2.471ms | 0.180s | 4.108ms (A4-fwd) | — (—) | 28.93x | 5.06x | 43.7x | — |
| local_op | cuda/fp64 | B=256 | 0.334ms | — | 0.269ms (A1-opt-c) | 2.287ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.330ms | — | 0.171ms (A1-opt-c) | 2.272ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.330ms | — | 0.299ms (A1-opt-c) | 2.261ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.336ms | — | 0.324ms (A1-opt-c) | 2.399ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 0.333ms | — | 0.451ms (A1-opt-c) | 3.307ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.346ms | — | 0.964ms (A1-opt-c) | 2.547ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.276ms | — | 0.119ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.279ms | — | 0.214ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.276ms | — | 0.214ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.277ms | — | 0.225ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.271ms | — | 0.145ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.282ms | — | 0.161ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.283ms | — | 0.365ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.276ms | — | 0.202ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.277ms | — | 0.228ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.275ms | — | 0.244ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.276ms | — | 0.254ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.274ms | — | 0.261ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.280ms | — | 0.175ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.279ms | — | 0.480ms (A1g-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | B=64 | 0.834ms | — | 0.449ms (A1-opt-c) | 5.307ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | B=256 | 0.815ms | — | 0.508ms (A1-opt-c) | 5.321ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | B=1024 | 0.845ms | — | 0.542ms (A1-opt-c) | 5.334ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | B=4096 | 0.845ms | — | 0.566ms (A1-opt-c) | 5.344ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | B=16384 | 0.840ms | — | 0.359ms (A1-opt-c) | 5.328ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | B=64 | 1.103ms | — | 0.282ms (A1-opt-c) | 5.257ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | B=256 | 0.832ms | — | 0.548ms (A1-opt-c) | 5.333ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | B=1024 | 0.838ms | — | 0.611ms (A1-opt-c) | 5.280ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | B=4096 | 0.832ms | — | 0.647ms (A1-opt-c) | 5.274ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | B=16384 | 0.846ms | — | 0.683ms (A1-opt-c) | 5.258ms | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.276ms | — | — | 95.7µs | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.279ms | — | — | 0.104ms | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.276ms | — | — | 70.9µs | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.277ms | — | — | 0.111ms | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.271ms | — | — | 0.118ms | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.282ms | — | — | 0.137ms | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.283ms | — | — | 0.165ms | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.276ms | — | — | 0.101ms | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.277ms | — | — | 74.0µs | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.275ms | — | — | 0.123ms | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.276ms | — | — | 0.130ms | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.274ms | — | — | 0.134ms | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.280ms | — | — | 0.155ms | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 0.279ms | — | — | 0.213ms | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：12 组，不合格 0 组
- 加速卡候选择优实测记录（共 90 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.141ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.794ms | 0.0s |  |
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
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.126ms | 4.9s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.138ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 0.965ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.168ms | 2.5s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.291ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 95.0µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.164ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.125ms | 0.2s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.366ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 99.4µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.213ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.201ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.476ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A1-opt-c | cuda_graph | OK | 0.449ms | 0.0s |  |
| solver/fp32/B=16384/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A1-opt-c | cuda_graph | OK | 0.359ms | 0.0s |  |
| solver/fp32/B=64/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp32/B=64/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp32/B=64/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp32/B=16384/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp32/B=16384/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A1-opt-c | cuda_graph | OK | 0.281ms | 0.0s |  |
| solver/fp64/B=16384/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A1-opt-c | cuda_graph | OK | 0.676ms | 0.0s |  |
| solver/fp64/B=64/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp64/B=64/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp64/B=64/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp64/B=16384/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp64/B=16384/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 233 条）：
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
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=32 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=32 A5`: **ERROR** — TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=32 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=256 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp32 B=256 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp32 B=256 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_scalar cuda/fp64 B=1024 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_scalar cuda/fp64 B=1024 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper
- （其余 129 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c15.py --out results/C15 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C15
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 324
  rows_ok: 155
  rows_negative: 169
  compile_failures: 233
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 5.537e-09
```
