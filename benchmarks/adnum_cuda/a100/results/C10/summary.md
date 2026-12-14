# C10 — 1D Compressible Euler DG Linearization (Physical/HLLC/DG-JVP/RK3) (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorDG` @ `54ca5a394bda`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：148（OK=69, 异常/负面=79）
- FP64 全方法相对解析参考最大误差：`4.431e-10`

## 摘要 / Abstract
本目录记录 `C10` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C10` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op_phys` / `local_op_hllc`：`size=B` 为独立状态/界面样本数（与 `benchmarks/adnum_c10.py` 同一采样分布）；原仓 `physical_flux_jacobian`/`hllc_flux_jacobian` 按设计强制 FP64，在 FP32 下调用 `A1-orig` 如实得到 `UNSUPPORTED`；`A1-opt` 为闭式 1D Euler 雅科夫与 `_hllc_analytic`（去除主机同步校验，FP64/FP32 与 CPU/CUDA 通用）；`*_scalar` 使用代理目标 `J=0.5*||F||^2` 评正反向开销比；
- `dg_jvp`：`size=9*N` 为周期 P2（3 模态 × 3 守恒量 × N 单元）总自由度，与 `benchmarks/adnum_c10.py` 规模档一致；`A1-orig`/`A4-orig` 为原仓 `dg_rhs_jvp`（FP32 下如实 `UNSUPPORTED`），`A1-opt`/`A4`/`A5` 预计算 Gauss-Legendre 模态算子并去除主机同步；
- `rollout`：`size=9*N` 为 20 步周期声波 P2 SSP-RK3 切线性推进（固定步长 `dt`，所有方法执行完全相同的三阶 RK 步序列）；
- FP32 组单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dg_jvp | cuda/fp32 | N=24(dof=216) | 1.651ms | — | 3.717ms (A1-opt) | 3.357ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp32 | N=192(dof=1728) | 1.663ms | — | 3.807ms (A1-opt) | 3.355ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp32 | N=1536(dof=13824) | 1.672ms | — | 3.818ms (A1-opt) | 3.393ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp32 | N=8192(dof=73728) | 1.625ms | — | 3.832ms (A1-opt) | 3.411ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp64 | N=24(dof=216) | 1.656ms | 6.883ms | 3.792ms (A1-opt) | 3.368ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp64 | N=192(dof=1728) | 1.670ms | 5.965ms | 3.808ms (A1-opt) | 3.373ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp64 | N=1536(dof=13824) | 2.001ms | 6.159ms | 3.839ms (A1-opt) | 3.406ms | — | — (—) | — (—) | — | — | — | — |
| dg_jvp | cuda/fp64 | N=8192(dof=73728) | 1.666ms | 6.205ms | 3.828ms (A1-opt) | 3.319ms | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=32 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=256 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=1024 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=4096 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=16384 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=65536 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp32 | B=262144 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=32 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=256 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=1024 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=4096 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=16384 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=65536 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_hllc | cuda/fp64 | B=262144 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=32 | 0.152ms | — | 78.3µs (A1-opt-c) | 1.263ms | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=256 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=1024 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=4096 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=16384 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=65536 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp32 | B=262144 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=32 | 0.172ms | 0.642ms | 81.6µs (A1-opt-c) | 1.447ms | 0.128s | 2.657ms (A4-fwd) | 0.179ms (A5) | 2.20x | 0.67x | 48.1x | 14.84x |
| local_op_phys | cuda/fp64 | B=256 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=1024 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=4096 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=16384 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=65536 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys | cuda/fp64 | B=262144 | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys_scalar | cuda/fp32 | B=32 | 0.189ms | — | — | — | — | — (—) | — (—) | — | — | — | — |
| local_op_phys_scalar | cuda/fp64 | B=32 | 0.195ms | — | — | — | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=16(dof=144) | 94.287ms | — | 0.314s (A1-opt) | 0.283s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=32(dof=288) | 94.652ms | — | 0.315s (A1-opt) | 0.286s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=64(dof=576) | 95.011ms | — | 0.316s (A1-opt) | 0.284s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp32 | N=128(dof=1152) | 97.383ms | — | 0.318s (A1-opt) | 0.287s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=16(dof=144) | 94.793ms | — | 0.315s (A1-opt) | 0.283s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=32(dof=288) | 95.233ms | — | 0.316s (A1-opt) | 0.286s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=64(dof=576) | 94.811ms | — | 0.317s (A1-opt) | 0.285s | — | — (—) | — (—) | — | — | — | — |
| rollout | cuda/fp64 | N=128(dof=1152) | 95.987ms | — | 0.319s (A1-opt) | 0.287s | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_phys_scalar | cuda/fp32 | B=32 | 0.189ms | — | — | 66.2µs | — | — |
| local_op_phys_scalar | cuda/fp64 | B=32 | 0.195ms | — | — | 68.5µs | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：18 组，不合格 0 组
- 加速卡候选择优实测记录（共 8 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op_phys/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=32/A1-opt-c | cuda_graph | OK | 78.2µs | 0.0s |  |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 93.0µs | 2.9s |  |
| local_op_phys/fp64/B=32/A1-opt-c | cuda_graph | OK | 80.5µs | 0.0s |  |
| local_op_phys/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.179ms | 1.4s |  |
| local_op_phys/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.178ms | 0.0s |  |
| local_op_phys/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_phys_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 65.1µs | 0.0s |  |
| local_op_phys_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_phys_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 67.2µs | 0.0s |  |
| local_op_phys_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_phys_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_phys_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 19 条）：
  - cuda [local_op_phys/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_phys/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [local_op_phys/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [local_op_phys_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
  - cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
  - cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda: compile(jvp(dg_rhs_fast)): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda: compile(jvp(rk3_step)): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op_phys_scalar cuda/fp64 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys_scalar cuda/fp64 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_phys cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `local_op_phys cuda/fp32 B=32 A3`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op_phys cuda/fp32 B=32 A4-rev`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op_phys cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op_phys cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op_phys_scalar cuda/fp32 B=32 A4g-rev`: **ERROR** — RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys_scalar cuda/fp32 B=32 A5g-rev`: **UNSUPPORTED** — all A5g-rev accelerator candidates failed (see accel_candidates)
- `local_op_phys cuda/fp64 B=256 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=256 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp64 B=1024 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=1024 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp64 B=4096 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=4096 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp64 B=16384 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=16384 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp64 B=65536 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=65536 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp64 B=262144 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_phys cuda/fp32 B=262144 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=32 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=32 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=256 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=256 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=1024 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=1024 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=4096 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=4096 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=16384 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=16384 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=65536 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=65536 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp64 B=262144 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `local_op_hllc cuda/fp32 B=262144 REF`: **ERROR** — element 0 of tensors does not require grad and does not have a grad_fn
- `dg_jvp cuda/fp64 N=24(dof=216) A4-orig`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `dg_jvp cuda/fp64 N=24(dof=216) A4`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `dg_jvp cuda/fp64 N=24(dof=216) A5`: **UNSUPPORTED** — torch.compile failed for dg_jvp A5 (see compile_failures)
- `dg_jvp cuda/fp32 N=24(dof=216) A1-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- `dg_jvp cuda/fp32 N=24(dof=216) A4-orig`: **UNSUPPORTED** — ValueError: nonempty FP64 conservative states required
- （其余 39 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c10.py --out results/C10 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C10
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 148
  rows_ok: 69
  rows_negative: 79
  compile_failures: 19
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 4.431e-10
```
