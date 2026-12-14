# C18 — Rankine BEM Added-Mass Shape Directional Derivative (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorBEM` @ `1f3e7cd75ddf`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：194（OK=179, 异常/负面=11）
- FP64 全方法相对解析参考最大误差：`2.491e-10`

## 摘要 / Abstract
本目录记录 `C18` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C18` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定椭球网格 `s=0`，`20` 面元 / `12` 顶点，`quadrature_order=6`，size=`s0_B=` 方向批量，默认 4..1024）：`A1-orig` 逐方向调用原仓 `added_mass_directional(..., backend='analytic')`（含 `TriangleMesh` 校验、主机同步及两次独立 `linalg.solve`，且硬编码 FP64，故 FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零主机同步全批量解析实现，对同一系统矩阵 `M = 0.5I - D` 仅做一次 `lu_factor` 并复用求解 `phi` 与 `dphi`；`A3/A4/A5` 为前向 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为通过 `jacrev` 求完整顶点形状梯度再与方向点乘。
- `local_jvp_scalar`：自然标量输出即附加质量 `m_00(V)` 自身，`A4g-rev`/`A5g-rev` 一次反向传播即得全部 `3V` 顶点形状梯度（原仓未提供手工全顶点解析梯度，故不设 `A1g-opt`）。
- `solver`（size=`s=` 网格细化档位，默认 `0, 1, 2`，对应 `20 / 80 / 320` 面元、`quadrature_order=6`）：对比 `A0`、`A1-orig`（原仓 `backend='analytic'`，FP64 可跑 CPU/CUDA，FP32 UNSUPPORTED）、`A1-opt`（LU 复用零同步）、`A1-opt-c`、`A2`（中心差分，FP64 `h=1e-5` / FP32 `h=2e-3`）、`A3-orig`（原仓 `backend='ad'`）、`A4`（无同步 `jvp`）、`A4-rev`（反向全顶点梯度点乘 `d`）与 `A5`。
- 已知边界：高阶 Gauss 求积与小规模 `20×20`~`320×320` 稠密 LU 求解在单网格 `s=0/1` 下 GPU 并发不足，批量 `local_jvp` 与 `s=2` 才逐步释放 GPU 并行度。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cuda/fp32 | s0_B=4 | 1.163ms | — | 0.731ms (A1-opt-c) | 2.567ms | 26.667ms | 7.583ms (A4) | 0.869ms (A5) | 1.19x | 0.37x | 3.5x | 8.72x |
| local_jvp | cuda/fp32 | s0_B=16 | 1.177ms | — | 1.965ms (A1-opt-c) | 2.467ms | 0.106s | 7.598ms (A4) | 0.879ms (A5) | 0.45x | 0.37x | 13.9x | 8.65x |
| local_jvp | cuda/fp32 | s0_B=64 | 3.043ms | — | 0.777ms (A1-opt-c) | 2.626ms | 0.421s | 7.575ms (A4) | 0.908ms (A5) | 1.17x | 0.39x | 55.6x | 8.34x |
| local_jvp | cuda/fp32 | s0_B=256 | 2.699ms | — | 0.882ms (A1-opt-c) | 4.108ms | 1.722s | 7.764ms (A4) | 1.120ms (A5-Jrev) | 1.27x | 0.32x | 221.8x | 6.93x |
| local_jvp | cuda/fp32 | s0_B=1024 | 4.818ms | — | 1.717ms (A1-opt-c) | 9.878ms | 6.766s | 14.473ms (A4-Jrev) | 1.990ms (A5) | 1.16x | 0.18x | 467.5x | 7.27x |
| local_jvp | cuda/fp64 | s0_B=4 | 1.181ms | 16.002ms | 0.730ms (A1-opt-c) | 2.508ms | 26.336ms | 7.559ms (A4) | 0.865ms (A5) | 1.19x | 0.37x | 3.5x | 8.73x |
| local_jvp | cuda/fp64 | s0_B=16 | 1.210ms | 63.228ms | 0.733ms (A1-opt-c) | 2.636ms | 0.106s | 7.589ms (A4) | 0.869ms (A5) | 1.19x | 0.37x | 13.9x | 8.74x |
| local_jvp | cuda/fp64 | s0_B=64 | 3.057ms | 0.251s | 0.813ms (A1-opt-c) | 2.843ms | 0.421s | 9.145ms (A4) | 0.929ms (A5) | 1.14x | 0.33x | 46.1x | 9.84x |
| local_jvp | cuda/fp64 | s0_B=256 | 2.309ms | 1.022s | 2.165ms (A1-opt-c) | 4.109ms | 1.714s | 9.851ms (A4) | 1.234ms (A5) | 0.57x | 0.23x | 174.0x | 7.98x |
| local_jvp | cuda/fp64 | s0_B=1024 | 6.159ms | 4.090s | 2.153ms (A1-opt-c) | 12.582ms | 6.888s | 17.997ms (A4-Jrev) | 2.432ms (A5) | 1.13x | 0.16x | 382.8x | 7.40x |
| local_jvp_scalar | cuda/fp32 | s0_B=4 | 1.143ms | — | — | — | — | 7.831ms (A4g-rev) | 2.573ms (A5g-rev) | — | — | — | 3.04x |
| local_jvp_scalar | cuda/fp32 | s0_B=16 | 1.131ms | — | — | — | — | 7.511ms (A4g-rev) | 2.611ms (A5g-rev) | — | — | — | 2.88x |
| local_jvp_scalar | cuda/fp32 | s0_B=64 | 1.184ms | — | — | — | — | 7.570ms (A4g-rev) | 2.680ms (A5g-rev) | — | — | — | 2.83x |
| local_jvp_scalar | cuda/fp32 | s0_B=256 | 3.145ms | — | — | — | — | 8.140ms (A4g-rev) | 2.726ms (A5g-rev) | — | — | — | 2.99x |
| local_jvp_scalar | cuda/fp32 | s0_B=1024 | 4.822ms | — | — | — | — | 12.938ms (A4g-rev) | 3.328ms (A5g-rev) | — | — | — | 3.89x |
| local_jvp_scalar | cuda/fp64 | s0_B=4 | 1.131ms | — | — | — | — | 7.703ms (A4g-rev) | 2.798ms (A5g-rev) | — | — | — | 2.75x |
| local_jvp_scalar | cuda/fp64 | s0_B=16 | 1.205ms | — | — | — | — | 7.498ms (A4g-rev) | 2.590ms (A5g-rev) | — | — | — | 2.90x |
| local_jvp_scalar | cuda/fp64 | s0_B=64 | 1.304ms | — | — | — | — | 7.416ms (A4g-rev) | 2.616ms (A5g-rev) | — | — | — | 2.84x |
| local_jvp_scalar | cuda/fp64 | s0_B=256 | 2.318ms | — | — | — | — | 10.238ms (A4g-rev) | 2.694ms (A5g-rev) | — | — | — | 3.80x |
| local_jvp_scalar | cuda/fp64 | s0_B=1024 | 6.178ms | — | — | — | — | 17.243ms (A4g-rev) | 4.269ms (A5g-rev) | — | — | — | 4.04x |
| solver | cuda/fp32 | s=0(P=20,V=12) | 1.183ms | — | 0.789ms (A1-opt-c) | 2.368ms | — | 6.782ms (A4) | 0.850ms (A5) | 1.08x | 0.36x | — | 7.98x |
| solver | cuda/fp32 | s=1(P=80,V=42) | 1.651ms | — | 0.859ms (A1-opt-c) | 3.304ms | — | 8.832ms (A4-rev) | 0.944ms (A5) | 1.10x | 0.32x | — | 9.35x |
| solver | cuda/fp32 | s=2(P=320,V=162) | 6.108ms | — | 1.498ms (A1-opt-c) | 7.419ms | — | 15.661ms (A4) | 1.666ms (A5) | 1.11x | 0.25x | — | 9.40x |
| solver | cuda/fp64 | s=0(P=20,V=12) | 1.167ms | 3.667ms | 0.786ms (A1-opt-c) | 2.356ms | 9.842ms | 6.655ms (A4) | 0.858ms (A5) | 1.09x | 0.37x | 1.5x | 7.76x |
| solver | cuda/fp64 | s=1(P=80,V=42) | 1.680ms | 5.933ms | 1.037ms (A1-opt-c) | 3.331ms | 16.818ms | 8.545ms (A4) | 0.946ms (A5) | 0.91x | 0.30x | 2.0x | 9.04x |
| solver | cuda/fp64 | s=2(P=320,V=162) | 4.237ms | 17.423ms | 1.639ms (A1-opt-c) | 8.513ms | 50.870ms | 15.581ms (A4) | 2.113ms (A5) | 1.29x | 0.36x | 3.3x | 7.37x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | s0_B=4 | 1.143ms | 7.831ms | 6.85x | 0.580ms | 2.573ms | 4.44x |
| local_jvp_scalar | cuda/fp32 | s0_B=16 | 1.131ms | 7.511ms | 6.64x | 0.521ms | 2.611ms | 5.01x |
| local_jvp_scalar | cuda/fp32 | s0_B=64 | 1.184ms | 7.570ms | 6.39x | 0.529ms | 2.680ms | 5.06x |
| local_jvp_scalar | cuda/fp32 | s0_B=256 | 3.145ms | 8.140ms | 2.59x | 0.551ms | 2.726ms | 4.95x |
| local_jvp_scalar | cuda/fp32 | s0_B=1024 | 4.822ms | 12.938ms | 2.68x | 0.691ms | 3.328ms | 4.81x |
| local_jvp_scalar | cuda/fp64 | s0_B=4 | 1.131ms | 7.703ms | 6.81x | 0.498ms | 2.798ms | 5.61x |
| local_jvp_scalar | cuda/fp64 | s0_B=16 | 1.205ms | 7.498ms | 6.22x | 0.496ms | 2.590ms | 5.22x |
| local_jvp_scalar | cuda/fp64 | s0_B=64 | 1.304ms | 7.416ms | 5.69x | 0.542ms | 2.616ms | 4.82x |
| local_jvp_scalar | cuda/fp64 | s0_B=256 | 2.318ms | 10.238ms | 4.42x | 0.568ms | 2.694ms | 4.74x |
| local_jvp_scalar | cuda/fp64 | s0_B=1024 | 6.178ms | 17.243ms | 2.79x | 1.103ms | 4.269ms | 3.87x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：8 组，不合格 0 组
- 加速卡候选择优实测记录（共 50 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/s0_B=4/A1-opt-c | torch.compile(static) | OK | 0.848ms | 4.7s |  |
| local_jvp/fp32/s0_B=4/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A1-opt-c | torch.compile(static) | OK | 1.403ms | 7.6s |  |
| local_jvp/fp32/s0_B=1024/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=4/A5 | torch.compile(static) | OK | 0.839ms | 7.3s |  |
| local_jvp/fp32/s0_B=4/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A5 | torch.compile(static) | OK | 1.591ms | 8.4s |  |
| local_jvp/fp32/s0_B=1024/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=4/A5-Jrev | torch.compile(static) | OK | 0.973ms | 7.9s |  |
| local_jvp/fp32/s0_B=4/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A5-Jrev | torch.compile(static) | OK | 1.902ms | 10.9s |  |
| local_jvp/fp32/s0_B=1024/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A1-opt-c | torch.compile(static) | OK | 0.829ms | 14.3s |  |
| local_jvp/fp64/s0_B=4/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A1-opt-c | torch.compile(static) | OK | 2.132ms | 9.4s |  |
| local_jvp/fp64/s0_B=1024/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A5 | torch.compile(static) | OK | 0.847ms | 8.5s |  |
| local_jvp/fp64/s0_B=4/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A5 | torch.compile(static) | OK | 2.410ms | 9.9s |  |
| local_jvp/fp64/s0_B=1024/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A5-Jrev | torch.compile(static) | OK | 0.988ms | 8.9s |  |
| local_jvp/fp64/s0_B=4/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A5-Jrev | torch.compile(static) | OK | 3.084ms | 12.0s |  |
| local_jvp/fp64/s0_B=1024/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=4/A0g-c | torch.compile(static) | OK | 0.483ms | 2.3s |  |
| local_jvp_scalar/fp32/s0_B=4/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=1024/A0g-c | torch.compile(static) | OK | 0.729ms | 4.0s |  |
| local_jvp_scalar/fp32/s0_B=1024/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=4/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.665ms | 7.4s |  |
| local_jvp_scalar/fp32/s0_B=4/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=1024/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.821ms | 8.9s |  |
| local_jvp_scalar/fp32/s0_B=1024/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=4/A0g-c | torch.compile(static) | OK | 0.486ms | 2.4s |  |
| local_jvp_scalar/fp64/s0_B=4/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=1024/A0g-c | torch.compile(static) | OK | 1.074ms | 4.9s |  |
| local_jvp_scalar/fp64/s0_B=1024/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=4/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.598ms | 8.2s |  |
| local_jvp_scalar/fp64/s0_B=4/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=1024/A5g-rev | torch.compile(static)+autograd.grad | OK | 3.781ms | 10.7s |  |
| local_jvp_scalar/fp64/s0_B=1024/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 50 条）：
  - cuda [local_jvp/fp32/s0_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=1024/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=1024/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=16/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=16/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=16/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=256/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=256/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=4/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=4/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=4/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=64/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=64/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp32/s0_B=64/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=1024/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=1024/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=16/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=16/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=16/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=256/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=256/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=4/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=4/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=4/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=64/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=64/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
  - cuda [local_jvp/fp64/s0_B=64/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.
- `local_jvp cuda/fp32 s0_B=4 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=16 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=64 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=0(P=20,V=12) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=0(P=20,V=12) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=1(P=80,V=42) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=1(P=80,V=42) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=2(P=320,V=162) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=2(P=320,V=162) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only

## 4. 一键复现命令
```bash
python scripts/run_c18.py --out results/C18 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 4 16 64 256 1024
```

```text
TEST_RESULT:
  case: C18
  hardware: A100-PCIE-40GB_CUDA
  status: DONE
  rows_total: 194
  rows_ok: 179
  rows_negative: 11
  compile_failures: 50
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.491e-10
```
