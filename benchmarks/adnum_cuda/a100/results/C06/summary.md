# C06 — 相场脆性断裂非对称耦合切线 AD（TensorFEM） (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorFEM` @ `2346ecd07554`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：384（OK=300, 异常/负面=74）
- FP64 全方法相对解析参考最大误差：`1.077e-12`

## 摘要 / Abstract
本目录记录 `C06` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C06` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- 物理设置沿用 `examples/adnum_c06.py`：二维 Q4 相场脆性断裂 `E=1000, ν=0.3, Gc=0.001, l=0.1, k_res=1e-6`，组装采用含 1/7 空洞单元与主/被动混合历史场的 `mixed_state`；求解器采用 7 步加载-卸载-再加载路径并核验均匀场损伤/应力解析解。
- `local_op`：单批次 `B` 个 12-DOF 单元 `[u(8), d(4)]` 的非对称切线 `∂r/∂q (B,12,12)`（`seed=42`，叠加 `0.002*xy` 拉伸偏置使所有高斯点避开 `tr(e)=0` 非光滑折点，确保 A2 中心差分与 ref-check 可稳定验证，同时保留主/被动历史场与空洞单元）。`A0` 为原仓 `element_response`，`A1-orig` 复刻原仓 CPU FP64 解析分块组装公式（CUDA/FP32 如实记 UNSUPPORTED），`A1-opt` 为消除 `cplus/cminus` 4D 中间张量的融合闭式切线，`A3-orig` 为原仓 `element_jacobian(backend='ad')`，`A4-rev`/`A4-fwd`/`A5` 为结构化与编译 AD。
- `local_op_scalar`：因历史场 `drive=max(H,ψ+)` 使完整残差非变分（`K_du ≠ K_ud^T`），标量目标取自由能泛函 `Π(u,d)`。
- `assembly` 与 `solver`：`size` 为单元数 `E=n²`（总自由度 `3(n+1)²`），默认 5 档 `n ∈ {4, 8, 16, 24, 32}`（前 3 档与示例一致）。原仓 `assemble`/`PhaseFieldSolver` 使用 numpy/scipy `splu`（仅 CPU FP64）；设备端求解器复现原仓判据（`‖R_free‖₂ ≤ tol*ref` 或 `< abs_floor*max(1,ref)`、`max_iter=30`、6 步减半线搜索、损伤截断 `[0,1]` 与历史场更新），参考解取原仓 `analytic` 后端 CPU FP64 终态 `(u, d)`。
- FP32 组：求解器容差放宽为 `tol=1e-4, abs_floor=1e-5`（不替代 FP64 主线）。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | n=4(E=16,dof=75) | — | — | 1.886ms (A1-opt-c) | 31.121ms | — | 13.171ms (A4-rev) | 1.789ms (A5) | 0.95x | 0.81x | — | 7.36x |
| assembly | cuda/fp32 | n=8(E=64,dof=243) | — | — | 1.853ms (A1-opt-c) | — | — | 14.292ms (A4-rev) | 1.673ms (A5) | 0.90x | 0.76x | — | 8.54x |
| assembly | cuda/fp32 | n=16(E=256,dof=867) | — | — | 1.870ms (A1-opt-c) | — | — | 13.071ms (A4-rev) | 1.693ms (A5) | 0.91x | 0.75x | — | 7.72x |
| assembly | cuda/fp32 | n=24(E=576,dof=1875) | — | — | 1.894ms (A1-opt-c) | — | — | 13.459ms (A4-rev) | 1.798ms (A5) | 0.95x | 0.29x | — | 7.48x |
| assembly | cuda/fp32 | n=32(E=1024,dof=3267) | — | — | 1.883ms (A1-opt-c) | — | — | 13.384ms (A4-rev) | 2.028ms (A5) | 1.08x | 0.89x | — | 6.60x |
| assembly | cuda/fp64 | n=4(E=16,dof=75) | — | — | 1.826ms (A1-opt-c) | 31.451ms | — | 13.062ms (A4-rev) | 1.618ms (A5) | 0.89x | 0.72x | — | 8.07x |
| assembly | cuda/fp64 | n=8(E=64,dof=243) | — | — | 1.666ms (A1-opt-c) | — | — | 13.284ms (A4-rev) | 2.104ms (A5) | 1.26x | 0.91x | — | 6.31x |
| assembly | cuda/fp64 | n=16(E=256,dof=867) | — | — | 1.888ms (A1-opt-c) | — | — | 13.015ms (A4-rev) | 1.966ms (A5) | 1.04x | 0.84x | — | 6.62x |
| assembly | cuda/fp64 | n=24(E=576,dof=1875) | — | — | 1.730ms (A1-opt-c) | — | — | 13.367ms (A4-rev) | 4.685ms (A5) | 2.71x | 2.00x | — | 2.85x |
| assembly | cuda/fp64 | n=32(E=1024,dof=3267) | — | — | 1.926ms (A1-opt-c) | — | — | 14.360ms (A4-rev) | 2.020ms (A5) | 1.05x | 0.86x | — | 7.11x |
| local_op | cuda/fp32 | B=32 | 1.167ms | — | 0.424ms (A1-opt-c) | — | 0.440s | 11.622ms (A4-rev) | 0.442ms (A5) | 1.04x | 0.22x | 37.8x | 26.30x |
| local_op | cuda/fp32 | B=256 | 1.190ms | — | 0.412ms (A1-opt-c) | — | 3.527s | 11.671ms (A4-rev) | 0.712ms (A5) | 1.73x | 0.35x | 302.2x | 16.39x |
| local_op | cuda/fp32 | B=1024 | 1.169ms | — | 0.351ms (A1-opt-c) | — | 15.953s | 9.108ms (A4-rev) | 0.599ms (A5) | 1.71x | 0.19x | 1751.6x | 15.21x |
| local_op | cuda/fp32 | B=4096 | 3.262ms | — | 0.580ms (A1-opt-c) | — | 56.231s | 14.985ms (A4-rev) | 1.388ms (A5) | 2.39x | 0.69x | 3752.5x | 10.80x |
| local_op | cuda/fp32 | B=16384 | 3.347ms | — | 1.745ms (A1-opt-c) | — | 228.141s | 17.845ms (A4-rev) | 4.900ms (A5) | 2.81x | 2.09x | 12784.6x | 3.64x |
| local_op | cuda/fp32 | B=65536 | 3.202ms | — | 3.737ms (A1-opt-c) | — | 906.898s | 23.995ms (A4-rev) | 11.751ms (A5) | 3.14x | 1.21x | 37796.0x | 2.04x |
| local_op | cuda/fp32 | B=262144 | 11.283ms | — | 14.659ms (A1-opt-c) | — | 3613.098s | 79.204ms (A4-rev) | 46.420ms (A5) | 3.17x | 1.41x | 45617.6x | 1.71x |
| local_op | cuda/fp64 | B=32 | 1.152ms | — | 0.393ms (A1-opt-c) | 28.590ms | 0.433s | 12.052ms (A4-rev) | 0.433ms (A5) | 1.10x | 0.22x | 35.9x | 27.84x |
| local_op | cuda/fp64 | B=256 | 1.172ms | — | 0.492ms (A1-opt-c) | 29.269ms | 3.511s | 12.159ms (A4-rev) | 0.760ms (A5) | 1.54x | 0.37x | 288.8x | 15.99x |
| local_op | cuda/fp64 | B=1024 | 1.169ms | — | 1.351ms (A1-opt-c) | 28.882ms | 14.092s | 13.052ms (A4-rev) | 0.581ms (A5) | 0.43x | 0.28x | 1079.6x | 22.45x |
| local_op | cuda/fp64 | B=4096 | 1.169ms | — | 1.627ms (A1-opt-c) | 29.131ms | 56.628s | 12.457ms (A4-rev) | 1.511ms (A5) | 0.93x | 0.52x | 4546.1x | 8.24x |
| local_op | cuda/fp64 | B=16384 | 1.250ms | — | 4.774ms (A1-opt-c) | 30.242ms | 226.427s | 12.939ms (A4-rev) | 3.471ms (A5) | 0.73x | 0.49x | 17500.0x | 3.73x |
| local_op | cuda/fp64 | B=65536 | 3.386ms | — | 12.509ms (A1-opt-c) | 49.586ms | 902.333s | 33.119ms (A4-rev) | 13.358ms (A5) | 1.07x | 0.52x | 27244.8x | 2.48x |
| local_op | cuda/fp64 | B=262144 | 12.394ms | — | 49.607ms (A1-opt-c) | 0.196s | 3617.562s | 84.643ms (A4-rev) | 52.761ms (A5) | 1.06x | 0.90x | 42739.2x | 1.60x |
| local_op_scalar | cuda/fp32 | B=32 | 0.633ms | — | 0.235ms (A1g-opt-c) | — | — | 3.989ms (A4g-rev) | 0.341ms (A5g-rev) | 1.45x | 0.35x | — | 11.71x |
| local_op_scalar | cuda/fp32 | B=256 | 0.651ms | — | 0.229ms (A1g-opt-c) | — | — | 3.788ms (A4g-rev) | 0.299ms (A5g-rev) | 1.31x | 0.31x | — | 12.68x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.654ms | — | 0.222ms (A1g-opt-c) | — | — | 2.659ms (A4g-rev) | 0.238ms (A5g-rev) | 1.07x | 0.25x | — | 11.16x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.865ms | — | 0.296ms (A1g-opt-c) | — | — | 3.842ms (A4g-rev) | 0.437ms (A5g-rev) | 1.48x | 0.44x | — | 8.78x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.653ms | — | 0.606ms (A1g-opt-c) | — | — | 3.791ms (A4g-rev) | 0.522ms (A5g-rev) | 0.86x | 0.52x | — | 7.26x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.666ms | — | 1.634ms (A1g-opt) | — | — | 3.891ms (A4g-rev) | 1.111ms (A5g-rev) | 0.68x | 0.68x | — | 3.50x |
| local_op_scalar | cuda/fp32 | B=262144 | 2.167ms | — | 4.621ms (A1g-opt-c) | — | — | 4.993ms (A4g-rev) | 3.416ms (A5g-rev) | 0.74x | 0.41x | — | 1.46x |
| local_op_scalar | cuda/fp64 | B=32 | 0.588ms | — | 0.242ms (A1g-opt-c) | — | — | 3.767ms (A4g-rev) | 0.364ms (A5g-rev) | 1.50x | 0.38x | — | 10.35x |
| local_op_scalar | cuda/fp64 | B=256 | 0.620ms | — | 0.265ms (A1g-opt-c) | — | — | 3.736ms (A4g-rev) | 0.316ms (A5g-rev) | 1.19x | 0.33x | — | 11.82x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.643ms | — | 0.295ms (A1g-opt-c) | — | — | 3.877ms (A4g-rev) | 0.419ms (A5g-rev) | 1.42x | 0.43x | — | 9.25x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.652ms | — | 0.359ms (A1g-opt-c) | — | — | 3.766ms (A4g-rev) | 0.471ms (A5g-rev) | 1.31x | 0.49x | — | 7.99x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.643ms | — | 0.593ms (A1g-opt-c) | — | — | 4.090ms (A4g-rev) | 0.587ms (A5g-rev) | 0.99x | 0.51x | — | 6.97x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.668ms | — | 1.283ms (A1g-opt-c) | — | — | 3.972ms (A4g-rev) | 1.749ms (A5g-rev) | 1.36x | 0.68x | — | 2.27x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.688ms | — | 5.031ms (A1g-opt-c) | — | — | 6.139ms (A4g-rev) | 2.828ms (A5g-rev) | 0.56x | 0.30x | — | 2.17x |
| solver | cuda/fp32 | n=4(E=16,dof=75) | — | — | 38.133ms (A1-opt-c) | — | — | 0.247s (A4-fwd) | 38.350ms (A5) | 1.01x | 0.68x | — | 6.45x |
| solver | cuda/fp32 | n=8(E=64,dof=243) | — | — | 41.158ms (A1-opt-c) | — | — | 0.252s (A4-fwd) | 38.945ms (A5) | 0.95x | 0.69x | — | 6.48x |
| solver | cuda/fp32 | n=16(E=256,dof=867) | — | — | 48.613ms (A1-opt-c) | — | — | 0.260s (A4-rev) | 46.358ms (A5) | 0.95x | 0.67x | — | 5.62x |
| solver | cuda/fp32 | n=24(E=576,dof=1875) | — | — | 64.827ms (A1-opt-c) | — | — | 0.263s (A4-rev) | 63.649ms (A5) | 0.98x | 0.77x | — | 4.14x |
| solver | cuda/fp32 | n=32(E=1024,dof=3267) | — | — | 97.297ms (A1-opt-c) | — | — | 0.273s (A4-rev) | 98.530ms (A5) | 1.01x | 0.85x | — | 2.77x |
| solver | cuda/fp64 | n=4(E=16,dof=75) | — | — | 37.824ms (A1-opt-c) | 0.526s | — | 0.244s (A4-fwd) | 38.449ms (A5) | 1.02x | 0.67x | — | 6.34x |
| solver | cuda/fp64 | n=8(E=64,dof=243) | — | — | 40.113ms (A1-opt-c) | 0.533s | — | 0.246s (A4-fwd) | 41.300ms (A5) | 1.03x | 0.69x | — | 5.96x |
| solver | cuda/fp64 | n=16(E=256,dof=867) | — | — | 49.374ms (A1-opt-c) | 0.567s | — | 0.260s (A4-rev) | 53.503ms (A5) | 1.08x | 0.75x | — | 4.86x |
| solver | cuda/fp64 | n=24(E=576,dof=1875) | — | — | 68.715ms (A1-opt-c) | 0.614s | — | 0.265s (A4-rev) | 72.356ms (A5) | 1.05x | 0.80x | — | 3.67x |
| solver | cuda/fp64 | n=32(E=1024,dof=3267) | — | — | 0.107s (A1-opt-c) | 0.660s | — | 0.273s (A4-rev) | 0.109s (A5) | 1.02x | 0.86x | — | 2.51x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cuda/fp32 | B=32 | 0.633ms | 3.989ms | 6.30x | 0.177ms | 0.341ms | 1.93x |
| local_op_scalar | cuda/fp32 | B=256 | 0.651ms | 3.788ms | 5.82x | 0.185ms | 0.299ms | 1.61x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.654ms | 2.659ms | 4.06x | 0.136ms | 0.238ms | 1.75x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.865ms | 3.842ms | 4.44x | 0.195ms | 0.437ms | 2.24x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.653ms | 3.791ms | 5.80x | 0.198ms | 0.522ms | 2.64x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.666ms | 3.891ms | 5.84x | 0.528ms | 1.111ms | 2.10x |
| local_op_scalar | cuda/fp32 | B=262144 | 2.167ms | 4.993ms | 2.30x | 1.403ms | 3.416ms | 2.43x |
| local_op_scalar | cuda/fp64 | B=32 | 0.588ms | 3.767ms | 6.41x | 0.178ms | 0.364ms | 2.04x |
| local_op_scalar | cuda/fp64 | B=256 | 0.620ms | 3.736ms | 6.02x | 0.196ms | 0.316ms | 1.61x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.643ms | 3.877ms | 6.03x | 0.170ms | 0.419ms | 2.47x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.652ms | 3.766ms | 5.77x | 0.185ms | 0.471ms | 2.55x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.643ms | 4.090ms | 6.36x | 0.208ms | 0.587ms | 2.83x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.668ms | 3.972ms | 5.95x | 0.590ms | 1.749ms | 2.97x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.688ms | 6.139ms | 3.64x | 1.610ms | 2.828ms | 1.76x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 90 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| asm_a1/fp32/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.421ms | 2.6s |  |
| asm_a1/fp32/n=16(E=256,dof=867) | cuda_graph | OK | 0.439ms | 0.0s |  |
| asm_a1/fp32/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.422ms | 2.9s |  |
| asm_a1/fp32/n=24(E=576,dof=1875) | cuda_graph | OK | 0.558ms | 0.0s |  |
| asm_a1/fp32/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.413ms | 2.7s |  |
| asm_a1/fp32/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.615ms | 0.0s |  |
| asm_a1/fp32/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.421ms | 2.4s |  |
| asm_a1/fp32/n=4(E=16,dof=75) | cuda_graph | OK | 0.441ms | 0.0s |  |
| asm_a1/fp32/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.417ms | 2.8s |  |
| asm_a1/fp32/n=8(E=64,dof=243) | cuda_graph | OK | 0.558ms | 0.0s |  |
| asm_a1/fp64/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.420ms | 2.8s |  |
| asm_a1/fp64/n=16(E=256,dof=867) | cuda_graph | OK | 0.612ms | 0.0s |  |
| asm_a1/fp64/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.438ms | 3.1s |  |
| asm_a1/fp64/n=24(E=576,dof=1875) | cuda_graph | OK | 0.428ms | 0.0s |  |
| asm_a1/fp64/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.432ms | 2.9s |  |
| asm_a1/fp64/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.543ms | 0.0s |  |
| asm_a1/fp64/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.404ms | 2.5s |  |
| asm_a1/fp64/n=4(E=16,dof=75) | cuda_graph | OK | 0.478ms | 0.0s |  |
| asm_a1/fp64/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.416ms | 2.7s |  |
| asm_a1/fp64/n=8(E=64,dof=243) | cuda_graph | OK | 0.392ms | 0.0s |  |
| asm_a5_rev/fp32/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.547ms | 3.7s |  |
| asm_a5_rev/fp32/n=16(E=256,dof=867) | cuda_graph | OK | 0.422ms | 0.0s |  |
| asm_a5_rev/fp32/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.590ms | 4.4s |  |
| asm_a5_rev/fp32/n=24(E=576,dof=1875) | cuda_graph | OK | 0.504ms | 0.0s |  |
| asm_a5_rev/fp32/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.579ms | 4.4s |  |
| asm_a5_rev/fp32/n=32(E=1024,dof=3267) | cuda_graph | OK | 1.139ms | 0.1s |  |
| asm_a5_rev/fp32/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.571ms | 4.4s |  |
| asm_a5_rev/fp32/n=4(E=16,dof=75) | cuda_graph | OK | 0.515ms | 0.0s |  |
| asm_a5_rev/fp32/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.572ms | 4.2s |  |
| asm_a5_rev/fp32/n=8(E=64,dof=243) | cuda_graph | OK | 0.396ms | 0.0s |  |
| asm_a5_rev/fp64/n=16(E=256,dof=867) | torch.compile(static) | OK | 0.553ms | 3.5s |  |
| asm_a5_rev/fp64/n=16(E=256,dof=867) | cuda_graph | OK | 0.666ms | 0.0s |  |
| asm_a5_rev/fp64/n=24(E=576,dof=1875) | torch.compile(static) | OK | 0.579ms | 4.6s |  |
| asm_a5_rev/fp64/n=24(E=576,dof=1875) | cuda_graph | OK | 0.596ms | 0.0s |  |
| asm_a5_rev/fp64/n=32(E=1024,dof=3267) | torch.compile(static) | OK | 0.576ms | 3.9s |  |
| asm_a5_rev/fp64/n=32(E=1024,dof=3267) | cuda_graph | OK | 0.599ms | 0.0s |  |
| asm_a5_rev/fp64/n=4(E=16,dof=75) | torch.compile(static) | OK | 0.581ms | 4.8s |  |
| asm_a5_rev/fp64/n=4(E=16,dof=75) | cuda_graph | OK | 0.370ms | 0.0s |  |
| asm_a5_rev/fp64/n=8(E=64,dof=243) | torch.compile(static) | OK | 0.697ms | 4.9s |  |
| asm_a5_rev/fp64/n=8(E=64,dof=243) | cuda_graph | OK | 0.414ms | 0.0s |  |
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.414ms | 2.4s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.429ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 14.800ms | 2.7s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 21.960ms | 0.1s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.541ms | 3.9s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.438ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.567ms | 0.1s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 46.390ms | 4.9s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 77.776ms | 0.7s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 95.390ms | 0.4s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.441ms | 5.5s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.393ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 49.616ms | 2.6s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 59.010ms | 0.7s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.553ms | 4.0s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.433ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.564ms | 0.1s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 52.748ms | 4.6s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 84.067ms | 0.4s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.117s | 0.8s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.221ms | 1.5s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.177ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 1.384ms | 3.4s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 1.529ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.362ms | 1.2s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.233ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 4.622ms | 1.5s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 5.150ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.076ms | 1.7s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.214ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 4.083ms | 2.8s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 3.417ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.217ms | 1.8s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.177ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 1.602ms | 3.7s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 2.212ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.351ms | 1.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.313ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 5.028ms | 1.7s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 6.388ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.155ms | 1.7s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.427ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.960ms | 2.8s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 4.509ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 14 条）：
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=32 A2`: **FAIL_ACC** — rel_err=1.071e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=256 A2`: **FAIL_ACC** — rel_err=1.131e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=1024 A2`: **FAIL_ACC** — rel_err=1.181e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=4096 A2`: **FAIL_ACC** — rel_err=1.138e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.238e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=65536 A2`: **FAIL_ACC** — rel_err=1.166e-01 > tol=1.0e-01
- `local_op cuda/fp64 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: repo analytic phase-field assembly requires CPU float64
- `local_op cuda/fp32 B=262144 A2`: **FAIL_ACC** — rel_err=1.240e-01 > tol=1.0e-01
- `assembly cuda/fp64 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(analytic) requires CPU float64
- `assembly cuda/fp64 n=4(E=16,dof=75) A3-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(ad) requires CPU float64
- `solver cuda/fp64 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(analytic) requires CPU float64
- `solver cuda/fp64 n=4(E=16,dof=75) A3-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(ad) requires CPU float64
- `assembly cuda/fp32 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(analytic) requires CPU float64
- `assembly cuda/fp32 n=4(E=16,dof=75) A3-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(ad) requires CPU float64
- `solver cuda/fp32 n=4(E=16,dof=75) A1-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(analytic) requires CPU float64
- `solver cuda/fp32 n=4(E=16,dof=75) A2`: **NO_CONVERGE** — RuntimeError: phase-field Newton did not converge at amp=0.0016
- `solver cuda/fp32 n=4(E=16,dof=75) A3-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(ad) requires CPU float64
- `assembly cuda/fp64 n=8(E=64,dof=243) A1-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(analytic) requires CPU float64
- `assembly cuda/fp64 n=8(E=64,dof=243) A2`: **FAIL_ACC** — rel_err=6.164e-03 > tol=1.0e-06
- `assembly cuda/fp64 n=8(E=64,dof=243) A3-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(ad) requires CPU float64
- `solver cuda/fp64 n=8(E=64,dof=243) A1-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(analytic) requires CPU float64
- `solver cuda/fp64 n=8(E=64,dof=243) A3-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(ad) requires CPU float64
- `assembly cuda/fp32 n=8(E=64,dof=243) A1-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(analytic) requires CPU float64
- `assembly cuda/fp32 n=8(E=64,dof=243) A2`: **FAIL_ACC** — rel_err=1.125e-01 > tol=1.0e-01
- `assembly cuda/fp32 n=8(E=64,dof=243) A3-orig`: **UNSUPPORTED** — ValueError: repo phase_field assemble(ad) requires CPU float64
- `solver cuda/fp32 n=8(E=64,dof=243) A1-orig`: **UNSUPPORTED** — ValueError: repo PhaseFieldSolver(analytic) requires CPU float64
- `solver cuda/fp32 n=8(E=64,dof=243) A2`: **NO_CONVERGE** — RuntimeError: phase-field Newton did not converge at amp=0.0012
- （其余 34 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c06.py --out results/C06 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C06
  hardware: A100-PCIE-40GB_CUDA
  status: DONE-WITH-NEGATIVE
  rows_total: 384
  rows_ok: 300
  rows_negative: 74
  compile_failures: 14
  ref_check_failed: 0
  fp64_fail_acc_rows: 4
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 1.077e-12
```
