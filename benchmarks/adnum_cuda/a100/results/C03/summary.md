# C03 — Compressible Neo-Hookean Finite-Strain TET4 (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `340929e596c4`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：292（OK=147, 异常/负面=145）
- FP64 全方法相对解析参考最大误差：`1.786e-10`

## 摘要 / Abstract
本目录记录 `C03` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C03` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `A1-orig` 为原仓 `neo_hookean_material_tangent(..., backend='analytic')`（含主机同步校检与 batched `linalg.inv`）；
- `A1-opt` 为闭式 3×3 伴随矩阵逆解析基线（同数学表达、无主机同步）；`A1-opt-c` 为同等静态形状 `torch.compile` / CUDA Graph 择优的公平解析基线；
- `A5-rev`/`A5-fwd` 为同一闭式伴随本构核 + 加速卡优化结构化 AD（逐档在静态形状 `compile(vmap(jac))` 与 `CUDA Graph` 捕获间按实测择优，全失败才退回动态编译；实际采用的配方记在各行 note 与 `accel_candidates`）；
- 完整求解器 FP32 组收敛阈值放宽至 `1e-3`（求解器以 max(首残差,1.0) 为尺度做相对判敛，FP32 下 `1e-5` 不可达）并单列，不替代 FP64（`1e-9`）主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | E=24(dof=60) | — | 2.777ms | 1.107ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | E=96(dof=204) | — | 2.904ms | 1.111ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | E=384(dof=780) | — | 2.883ms | 1.117ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | E=768(dof=1548) | — | 3.000ms | 1.100ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | E=24(dof=60) | — | 2.875ms | 1.110ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | E=96(dof=204) | — | 2.897ms | 1.061ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | E=384(dof=780) | — | 2.899ms | 1.111ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | E=768(dof=1548) | — | 3.444ms | 1.094ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 0.434ms | 0.591ms | 99.9µs (A1-opt-c) | 8.595ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.449ms | 0.611ms | 0.175ms (A1-opt-c) | 8.911ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.624ms | 0.794ms | 0.184ms (A1-opt-c) | 9.122ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.477ms | 0.643ms | 0.198ms (A1-opt-c) | 9.521ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.503ms | 0.652ms | 0.254ms (A1-opt-c) | 10.013ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.580ms | 0.867ms | 0.504ms (A1-opt-c) | 11.365ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.677ms | 1.427ms | 1.282ms (A1-opt) | 17.534ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.451ms | 0.609ms | 0.103ms (A1-opt-c) | 8.876ms | 0.185s | 4.088ms (A4-fwd) | — (—) | 39.74x | 7.12x | 45.1x | — |
| local_op | cuda/fp64 | B=256 | 0.449ms | 0.589ms | 0.185ms (A1-opt-c) | 8.818ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.462ms | 0.623ms | 0.124ms (A1-opt-c) | 8.928ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.475ms | 0.618ms | 0.218ms (A1-opt-c) | 9.280ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.532ms | 0.836ms | 0.298ms (A1-opt-c) | 9.785ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 0.575ms | 1.026ms | 0.706ms (A1-opt-c) | 10.456ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 1.062ms | 2.509ms | 2.182ms (A1-opt) | 23.015ms | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.452ms | — | 0.447ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.472ms | — | 0.462ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.488ms | — | 0.470ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.460ms | — | 0.452ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.524ms | — | 0.505ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.592ms | — | 0.588ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.847ms | — | 0.830ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.442ms | — | 0.440ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.466ms | — | 0.458ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.615ms | — | 0.613ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.492ms | — | 0.487ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.507ms | — | 0.505ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.567ms | — | 0.546ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 1.077ms | — | 1.056ms (A1g-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | E=24(dof=60) | — | 95.387ms | 43.345ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | E=96(dof=204) | — | 97.381ms | 45.276ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | E=288(dof=588) | — | 0.102s | 49.777ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | E=576(dof=1164) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | E=24(dof=60) | — | 0.132s | 60.250ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | E=96(dof=204) | — | 0.132s | 61.672ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | E=288(dof=588) | — | 0.140s | 68.001ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | E=576(dof=1164) | — | 0.152s | 78.657ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.452ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=256 | 0.472ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=1024 | 0.488ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=4096 | 0.460ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=16384 | 0.524ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=65536 | 0.592ms | — | — | — | — | — |
| local_op_scalar | cuda/fp32 | B=262144 | 0.847ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=32 | 0.442ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=256 | 0.466ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=1024 | 0.615ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=4096 | 0.492ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=16384 | 0.507ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=65536 | 0.567ms | — | — | — | — | — |
| local_op_scalar | cuda/fp64 | B=262144 | 1.077ms | — | — | — | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 130 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| assembly/fp32/E=24(dof=60)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 0.139ms | 0.0s |  |
| assembly/fp32/E=768(dof=1548)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=768(dof=1548)/A1-opt-c | cuda_graph | OK | 0.138ms | 0.1s |  |
| assembly/fp32/E=24(dof=60)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=24(dof=60)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| assembly/fp32/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| assembly/fp32/E=768(dof=1548)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=768(dof=1548)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| assembly/fp32/E=768(dof=1548)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=768(dof=1548)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| assembly/fp64/E=24(dof=60)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 0.142ms | 0.0s |  |
| assembly/fp64/E=768(dof=1548)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=768(dof=1548)/A1-opt-c | cuda_graph | OK | 0.197ms | 0.0s |  |
| assembly/fp64/E=24(dof=60)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=24(dof=60)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| assembly/fp64/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| assembly/fp64/E=768(dof=1548)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=768(dof=1548)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| assembly/fp64/E=768(dof=1548)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=768(dof=1548)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 99.3µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 1.502ms | 0.0s |  |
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
| local_op/fp32/B=32/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5-fwd | cuda_graph | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=32/A5-fwd | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5-fwd | cuda_graph | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp32/B=262144/A5-fwd | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5-rev | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5-rev | cuda_graph | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/B=32/A5-rev | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5-rev | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5-rev | cuda_graph | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp32/B=262144/A5-rev | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.110ms | 4.2s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.102ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 2.260ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 1.057ms | 2.7s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5-fwd | cuda_graph | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=32/A5-fwd | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5-fwd | cuda_graph | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5-fwd | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5-rev | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5-rev | cuda_graph | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=32/A5-rev | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5-rev | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5-rev | cuda_graph | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| local_op/fp64/B=262144/A5-rev | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(dynamic)+autograd.grad | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=24(dof=60)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 0.159ms | 0.0s |  |
| solver/fp32/E=576(dof=1164)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=576(dof=1164)/A1-opt-c | cuda_graph | OK | 0.156ms | 0.2s |  |
| solver/fp32/E=24(dof=60)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=24(dof=60)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp32/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp32/E=576(dof=1164)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=576(dof=1164)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp32/E=576(dof=1164)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=576(dof=1164)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp64/E=24(dof=60)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 0.162ms | 0.0s |  |
| solver/fp64/E=576(dof=1164)/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=576(dof=1164)/A1-opt-c | cuda_graph | OK | 0.117ms | 0.0s |  |
| solver/fp64/E=24(dof=60)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=24(dof=60)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp64/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| solver/fp64/E=576(dof=1164)/A5 | A5-rev[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=576(dof=1164)/A5 | A5-rev[cuda_graph] | FAIL | — | — | NotImplementedError: Cannot access storage of TensorWrapper |
| solver/fp64/E=576(dof=1164)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=576(dof=1164)/A5 | A5-fwd[cuda_graph] | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 384 条）：
  - cuda [assembly/fp32/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp32/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [assembly/fp32/E=384(dof=780)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp32/E=384(dof=780)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=384(dof=780)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [assembly/fp32/E=768(dof=1548)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp32/E=768(dof=1548)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=768(dof=1548)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [assembly/fp32/E=96(dof=204)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp32/E=96(dof=204)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=96(dof=204)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [assembly/fp64/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp64/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
  - cuda [assembly/fp64/E=384(dof=780)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to
  - cuda [assembly/fp64/E=384(dof=780)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=384(dof=780)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper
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
- （其余 105 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c03.py --out results/C03 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C03
  hardware: A100-PCIE-40GB_CUDA
  status: DONE-WITH-NEGATIVE
  rows_total: 292
  rows_ok: 147
  rows_negative: 145
  compile_failures: 384
  ref_check_failed: 0
  fp64_fail_acc_rows: 2
  fp64_fail_acc_methods: ['A3-orig']
  max_fp64_rel_err: 1.786e-10
```
