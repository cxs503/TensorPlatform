# C04 — J2 平面应力弹塑性回映映射一致切线 AD（TensorFEM） (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `7d401fb3b42e`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：392（OK=167, 异常/负面=225）
- FP64 全方法相对解析参考最大误差：`5.488e-07`

## 摘要 / Abstract
本目录记录 `C04` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C04` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c04.py`：`J2PlaneStressMaterial(E=210000, ν=0.3, σ_y=250, H=2000)`，局部算子考察塑性主导（`scale=0.008`）与纯弹性（`scale=0.0001`）两档；求解器为 10 步单轴加载-卸载（`peak=0.012`）并对照闭式解析解。
- `local_op` 与 `local_op_elastic`：单批次 `B` 个高斯点的 3D 径向回映映射 Voigt 6×6 一致切线（与原仓 `j2_ad_tangent` 微分同一算子；`eps_zz` 预收敛至平面应力状态，塑性档将极少数落在屈服面 `|σ_eq-σ_y|<30 MPa` 折点邻域的样本推离折点，避免中心差分跨折点误报）。`A0` 为 Voigt 3D 径向回映应力，`A1-orig` 为原仓 `_return_3d + _tangent_3d`（含 `torch.nonzero` 索引），`A1-opt` 为无分支 `torch.where` 融合 Voigt 6×6 闭式切线（无主机同步、无 3×3 拆装），`A3-orig` 为原仓 `j2_ad_tangent`，`A4-rev`/`A4-fwd`/`A5` 为框架结构化与编译 AD。
- `assembly` 与 `solver`：`size` 为 Q4 单元数 `E=n²`（自由度 `2(n+1)²`，高斯点 `4n²`），默认 5 档 `n ∈ {1, 2, 4, 8, 16}`（前 3 档与示例一致）。原仓 `gauss_response`/`solve_step` 本身纯 PyTorch 设备无关，仅 `solve_step` 默认 `fext=None` 漏传 `device=u.device`，薄适配器在 CUDA 显式传入设备端零 `fext`；设备端 `A1-opt/A2/A4/A5` 复现原仓完全相同的平面应力内层 Newton（`max_iter=40`）、Schur 凝聚、全局 Newton 判据（`max|r[free]|/scale ≤ tol`、`max_iter=40`、6 步减半线搜索），参考解取原仓 `analytic` CPU FP64 终态 `(u, α)`。
- FP32 组：平面应力内层容差与全局 Newton 容差放宽为 `1e-4`（不替代 FP64 主线）；原仓 `gauss_response` 内部 `plane_stress_return` 硬编码默认 `tol=1e-11*σ_y`，在 FP32 下不可达故会跑满 40 步内迭代；另 PyTorch 2.11 `jacfwd` 在 FP32 输入下会将 `torch.where` 切线提升为 FP64，设备端适配器将其显式转回目标 `dtype`。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | n=1(E=1,dof=8) | — | 54.817ms | 5.361ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=2(E=4,dof=18) | — | 55.614ms | 5.357ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=4(E=16,dof=50) | — | 55.008ms | 5.377ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp32 | n=8(E=64,dof=162) | — | 78.736ms | 7.936ms (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=1(E=1,dof=8) | — | 7.843ms | 8.065ms (A1-opt) | 37.473ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=2(E=4,dof=18) | — | 8.018ms | 8.101ms (A1-opt) | 37.468ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=4(E=16,dof=50) | — | 7.930ms | 8.137ms (A1-opt) | 37.938ms | — | — (—) | — (—) | — | — | — | — |
| assembly | cuda/fp64 | n=8(E=64,dof=162) | — | 7.881ms | 8.090ms (A1-opt) | 37.743ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=32 | 0.529ms | 1.468ms | 0.230ms (A1-opt-c) | 6.703ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=256 | 0.530ms | 1.466ms | 0.253ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=1024 | 0.533ms | 1.484ms | 0.257ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=4096 | 0.533ms | 1.445ms | 0.270ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=16384 | 0.538ms | 1.498ms | 0.289ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=65536 | 0.534ms | 1.599ms | 0.380ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp32 | B=262144 | 0.814ms | 2.842ms | 0.972ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=32 | 0.559ms | 1.625ms | 0.154ms (A1-opt-c) | 7.428ms | 0.263s | 7.263ms (A4-rev) | — (—) | 47.31x | 8.28x | 36.3x | — |
| local_op | cuda/fp64 | B=256 | 0.517ms | 1.472ms | 0.266ms (A1-opt-c) | 6.781ms | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=1024 | 0.523ms | 1.466ms | 0.280ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=4096 | 0.527ms | 1.441ms | 0.292ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=16384 | 0.533ms | 1.467ms | 0.198ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=65536 | 1.512ms | 4.192ms | 0.325ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op | cuda/fp64 | B=262144 | 0.582ms | 3.820ms | 1.045ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=32 | 0.526ms | 1.230ms | 0.143ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=256 | 0.531ms | 1.006ms | 0.254ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=1024 | 0.532ms | 0.988ms | 0.261ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=4096 | 0.528ms | 1.009ms | 0.273ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=16384 | 0.543ms | 1.035ms | 0.293ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=65536 | 0.772ms | 1.009ms | 0.381ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp32 | B=262144 | 0.569ms | 1.350ms | 0.715ms (A1-opt-c) | — | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=32 | 0.504ms | 0.999ms | 0.143ms (A1-opt-c) | 6.690ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=256 | 0.522ms | 0.928ms | 0.268ms (A1-opt-c) | 6.784ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=1024 | 0.526ms | 1.003ms | 0.283ms (A1-opt-c) | 6.842ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=4096 | 0.537ms | 0.992ms | 0.297ms (A1-opt-c) | 6.818ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=16384 | 0.537ms | 1.003ms | 0.332ms (A1-opt-c) | 6.864ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=65536 | 1.517ms | 0.998ms | 0.454ms (A1-opt-c) | 6.903ms | — | — (—) | — (—) | — | — | — | — |
| local_op_elastic | cuda/fp64 | B=262144 | 0.580ms | 1.855ms | 1.328ms (A1-opt-c) | 8.272ms | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=1(E=1,dof=8) | — | 2.219s | 0.269s (A1-opt) | 11.701s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=2(E=4,dof=18) | — | 4.756s | 0.460s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=4(E=16,dof=50) | — | 5.709s | 0.635s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=8(E=64,dof=162) | — | 14.724s | 1.333s (A1-opt) | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=1(E=1,dof=8) | — | 0.570s | 0.596s (A1-opt) | 2.723s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=2(E=4,dof=18) | — | 0.840s | 0.865s (A1-opt) | 4.333s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=4(E=16,dof=50) | — | 0.960s | 0.990s (A1-opt) | 4.457s | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | n=8(E=64,dof=162) | — | 1.479s | 1.658s (A1-opt) | 11.071s | — | — (—) | — (—) | — | — | — | — |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：14 组，不合格 0 组
- 加速卡候选择优实测记录（共 56 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.242ms | 0.3s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.973ms | 0.0s |  |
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
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.235ms | 6.3s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.157ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.046ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.210ms | 2.8s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.474ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.264ms | 0.4s |  |
| local_op_elastic/fp32/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.716ms | 0.0s |  |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp32/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.143ms | 0.0s |  |
| local_op_elastic/fp64/B=262144/A1-opt-c | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.324ms | 0.0s |  |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=32/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacrev), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacrev), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op_elastic/fp64/B=262144/A5 | compile(vmap(jacfwd), dynamic) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 196 条）：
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
- `local_op cuda/fp64 B=32 A5`: **ERROR** — TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=32 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=32 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=32 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.184e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=256 A3`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=256 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=256 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=1024 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=3.167e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=1024 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=1024 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp32 B=1024 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp64 B=4096 A2`: **FAIL_ACC** — rel_err=2.886e-06 > tol=1.0e-06
- `local_op cuda/fp64 B=4096 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp64 B=4096 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=4096 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp64 B=4096 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- `local_op cuda/fp64 B=4096 A5`: **UNSUPPORTED** — all A5 accelerator candidates failed (see accel_candidates)
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=3.168e-01 > tol=1.0e-01
- `local_op cuda/fp32 B=4096 A3-orig`: **UNSUPPORTED** — NotImplementedError: Cannot access storage of TensorWrapper
- `local_op cuda/fp32 B=4096 A3`: **ERROR** — subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=4096 A4-rev`: **ERROR** — RuntimeError: Cannot access data pointer of Tensor that doesn't have storage
- `local_op cuda/fp32 B=4096 A4-fwd`: **ERROR** — RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a b
- （其余 185 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c04.py --out results/C04 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C04
  hardware: A100-PCIE-40GB_CUDA
  status: DONE-WITH-NEGATIVE
  rows_total: 392
  rows_ok: 167
  rows_negative: 225
  compile_failures: 196
  ref_check_failed: 0
  fp64_fail_acc_rows: 5
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 5.488e-07
```
