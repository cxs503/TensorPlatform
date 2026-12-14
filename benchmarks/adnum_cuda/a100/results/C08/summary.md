# C08 — 1D Implicit Burgers DG (Colored-Seed Assembly vs Matrix-Free GMRES) (A100-PCIE-40GB CUDA 实测)

- 仓库与固定提交：`TensorDG` @ `222292e5ff34`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：336（OK=282, 异常/负面=44）
- FP64 全方法相对解析参考最大误差：`2.647e-10`

## 摘要 / Abstract
本目录记录 `C08` 在真实 A100-PCIE-40GB（sm_80，FP64 峰值约 9.7 TFLOP/s，FP32 约 19.5 TFLOP/s，TF32 已关闭）CUDA 上的 A0–A5 实测（本 lane 未跑 CPU 基线）。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C08` on an NVIDIA A100-PCIE-40GB (sm_80, FP64 peak ≈ 9.7 TFLOP/s, FP32 ≈ 19.5 TFLOP/s, TF32 disabled); this lane is CUDA-only (no CPU baseline). FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为 3-单元 P2 Burgers 模板样本数（打包输入 `(B,9)` -> 中心单元残差 `(B,3)`），评测 A0–A5 方向导数、全雅科夫矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||R||^2` 正反向开销比；
- `assembly` vs `matfree_action`：`size=3*N` 为 P2 模态自由度（`N=48/384/3072/12288`，与 `benchmarks/adnum_c08.py` 一致）；`assembly` 对比 5 色×3 模态彩色种子稀疏块三对角组装，`matfree_action` 对比单次矩阵无关 JVP 作用；原仓 `BurgersImplicitOperator.jacobian` 依赖 CPU FP64 与 scipy CSR，在 CUDA 与 FP32 下如实记 `UNSUPPORTED`；
- `solver_direct` vs `solver_matfree`：`size=3*N`，完整 Crank-Nicolson 隐式 Burgers（`final_time=0.1, nsteps=round(0.1*N^1.5/0.25)`），保留矩阵形式直接求解与矩阵无关块 Jacobi 预处理 GMRES 双路径；原仓 scipy 路径在 CUDA/FP32 下如实 `UNSUPPORTED`；
- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-11`、上限 15 步、12 次折半线搜索；右预处理 Givens GMRES(min(40,3N)) 判据 `||b-Ax||_2 <= max(1e-10*||b||_2, 1e-13)`，最多 20 次重启，块对角解析 LU 预处理）；FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-5, atol=1e-6` 并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cuda/fp32 | N=48(dof=144) | — | — | 0.687ms (A1-opt) | 1.276ms | — | 4.618ms (A4) | 0.420ms (A5) | 0.61x | 0.61x | — | 10.99x |
| assembly | cuda/fp32 | N=384(dof=1152) | — | — | 0.695ms (A1-opt) | 1.253ms | — | 4.666ms (A4) | 0.439ms (A5) | 0.63x | 0.63x | — | 10.63x |
| assembly | cuda/fp32 | N=3072(dof=9216) | — | — | 0.704ms (A1-opt) | 2.811ms | — | 7.413ms (A4) | 0.441ms (A5) | 0.63x | 0.63x | — | 16.80x |
| assembly | cuda/fp32 | N=12288(dof=36864) | — | — | 0.707ms (A1-opt) | 1.297ms | — | 4.808ms (A4) | 0.522ms (A5) | 0.74x | 0.74x | — | 9.21x |
| assembly | cuda/fp64 | N=48(dof=144) | — | — | 0.696ms (A1-opt) | 1.273ms | — | 4.572ms (A4) | 0.429ms (A5) | 0.62x | 0.62x | — | 10.65x |
| assembly | cuda/fp64 | N=384(dof=1152) | — | — | 0.718ms (A1-opt) | 1.274ms | — | 4.677ms (A4) | 0.441ms (A5) | 0.62x | 0.62x | — | 10.59x |
| assembly | cuda/fp64 | N=3072(dof=9216) | — | — | 0.705ms (A1-opt) | 1.285ms | — | 4.716ms (A4) | 0.455ms (A5) | 0.65x | 0.65x | — | 10.36x |
| assembly | cuda/fp64 | N=12288(dof=36864) | — | — | 0.716ms (A1-opt) | 1.305ms | — | 4.689ms (A4) | 0.447ms (A5) | 0.62x | 0.62x | — | 10.48x |
| local_jvp | cuda/fp32 | B=32 | 0.499ms | — | 0.245ms (A1-opt-c) | 1.249ms | 0.208s | 6.369ms (A4-Jrev) | 0.185ms (A5) | 0.75x | 0.19x | 32.6x | 34.40x |
| local_jvp | cuda/fp32 | B=256 | 0.507ms | — | 0.233ms (A1-opt-c) | 1.249ms | 1.642s | 4.041ms (A4-Jrev) | 0.185ms (A5) | 0.80x | 0.19x | 406.3x | 21.84x |
| local_jvp | cuda/fp32 | B=1024 | 0.511ms | — | 0.238ms (A1-opt-c) | 1.278ms | 6.754s | 6.476ms (A4-Jrev) | 0.192ms (A5) | 0.81x | 0.20x | 1042.8x | 33.74x |
| local_jvp | cuda/fp32 | B=4096 | 0.513ms | — | 0.170ms (A1-opt-c) | 1.280ms | 27.140s | 6.467ms (A4-Jrev) | 0.198ms (A5) | 1.16x | 0.20x | 4196.5x | 32.64x |
| local_jvp | cuda/fp32 | B=16384 | 0.618ms | — | 0.320ms (A1-opt-c) | — | 107.035s | 6.844ms (A4-Jrev) | 0.205ms (A5) | 0.64x | 0.11x | 15639.5x | 33.36x |
| local_jvp | cuda/fp32 | B=65536 | 0.517ms | — | 0.247ms (A1-opt-c) | 1.296ms | 434.123s | 6.808ms (A4-Jrev) | 0.196ms (A5) | 0.79x | 0.20x | 63766.8x | 34.73x |
| local_jvp | cuda/fp32 | B=262144 | 0.539ms | — | 0.322ms (A1-opt-c) | 1.332ms | 1708.859s | 6.777ms (A4-Jrev) | 0.213ms (A5) | 0.66x | 0.21x | 252170.2x | 31.78x |
| local_jvp | cuda/fp64 | B=32 | 0.497ms | — | 0.235ms (A1-opt-c) | 1.249ms | 0.202s | 5.661ms (A4-Jrev) | 0.184ms (A5) | 0.78x | 0.19x | 35.7x | 30.76x |
| local_jvp | cuda/fp64 | B=256 | 0.506ms | — | 0.182ms (A1-opt-c) | 1.243ms | 1.622s | 6.278ms (A4-Jrev) | 0.186ms (A5) | 1.02x | 0.19x | 258.4x | 33.84x |
| local_jvp | cuda/fp64 | B=1024 | 0.512ms | — | 0.237ms (A1-opt-c) | 1.275ms | 6.631s | 6.288ms (A4-Jrev) | 0.189ms (A5) | 0.80x | 0.19x | 1054.6x | 33.35x |
| local_jvp | cuda/fp64 | B=4096 | 0.513ms | — | 0.237ms (A1-opt-c) | 1.273ms | 26.669s | 6.462ms (A4-Jrev) | 0.190ms (A5) | 0.80x | 0.20x | 4126.7x | 34.09x |
| local_jvp | cuda/fp64 | B=16384 | 0.997ms | — | 0.214ms (A1-opt-c) | 1.284ms | 106.622s | 5.810ms (A4-Jrev) | 0.192ms (A5) | 0.90x | 0.07x | 18352.0x | 30.18x |
| local_jvp | cuda/fp64 | B=65536 | 0.511ms | — | 0.255ms (A1-opt-c) | 1.287ms | 425.547s | 7.913ms (A4) | 0.190ms (A5) | 0.75x | 0.19x | 53778.4x | 41.63x |
| local_jvp | cuda/fp64 | B=262144 | 0.683ms | — | 0.619ms (A1-opt-c) | — | 1708.750s | 7.414ms (A4-Jrev) | 0.521ms (A5) | 0.84x | 0.19x | 230479.7x | 14.22x |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.546ms | — | — | — | — | 3.950ms (A4g-rev) | 0.223ms (A5g-rev) | — | — | — | 17.74x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.554ms | — | — | — | — | 4.062ms (A4g-rev) | 0.397ms (A5g-rev) | — | — | — | 10.24x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.565ms | — | — | — | — | 4.011ms (A4g-rev) | 0.301ms (A5g-rev) | — | — | — | 13.31x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.563ms | — | — | — | — | 4.025ms (A4g-rev) | 0.318ms (A5g-rev) | — | — | — | 12.64x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.710ms | — | — | — | — | 1.963ms (A4g-rev) | 0.450ms (A5g-rev) | — | — | — | 4.37x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.571ms | — | — | — | — | 4.004ms (A4g-rev) | 0.465ms (A5g-rev) | — | — | — | 8.61x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 1.564ms | — | — | — | — | 4.033ms (A4g-rev) | 0.781ms (A5g-rev) | — | — | — | 5.17x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.556ms | — | — | — | — | 3.931ms (A4g-rev) | 0.379ms (A5g-rev) | — | — | — | 10.36x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.541ms | — | — | — | — | 3.966ms (A4g-rev) | 0.417ms (A5g-rev) | — | — | — | 9.51x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.564ms | — | — | — | — | 4.052ms (A4g-rev) | 0.432ms (A5g-rev) | — | — | — | 9.38x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.568ms | — | — | — | — | 4.008ms (A4g-rev) | 0.333ms (A5g-rev) | — | — | — | 12.03x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.555ms | — | — | — | — | 4.036ms (A4g-rev) | 0.392ms (A5g-rev) | — | — | — | 10.30x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.778ms | — | — | — | — | 4.534ms (A4g-rev) | 0.702ms (A5g-rev) | — | — | — | 6.46x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.764ms | — | — | — | — | 5.473ms (A4g-rev) | 1.296ms (A5g-rev) | — | — | — | 4.22x |
| matfree_action | cuda/fp32 | N=48(dof=144) | 0.375ms | — | 0.608ms (A1-opt) | 0.854ms | — | 4.122ms (A4) | 0.368ms (A5) | 0.61x | 0.61x | — | 11.19x |
| matfree_action | cuda/fp32 | N=384(dof=1152) | 0.378ms | — | 0.619ms (A1-opt) | 0.860ms | — | 4.156ms (A4) | 0.366ms (A5) | 0.59x | 0.59x | — | 11.36x |
| matfree_action | cuda/fp32 | N=3072(dof=9216) | 0.379ms | — | 0.622ms (A1-opt) | — | — | 4.294ms (A4) | 0.369ms (A5) | 0.59x | 0.59x | — | 11.63x |
| matfree_action | cuda/fp32 | N=12288(dof=36864) | 0.387ms | — | 0.618ms (A1-opt) | — | — | 4.187ms (A4) | 0.370ms (A5) | 0.60x | 0.60x | — | 11.33x |
| matfree_action | cuda/fp64 | N=48(dof=144) | 0.376ms | — | 0.610ms (A1-opt) | 0.848ms | — | 4.122ms (A4) | 0.365ms (A5) | 0.60x | 0.60x | — | 11.31x |
| matfree_action | cuda/fp64 | N=384(dof=1152) | 0.377ms | — | 0.622ms (A1-opt) | 0.863ms | — | 4.152ms (A4) | 0.366ms (A5) | 0.59x | 0.59x | — | 11.35x |
| matfree_action | cuda/fp64 | N=3072(dof=9216) | 0.381ms | — | 0.652ms (A1-opt) | 0.872ms | — | 4.266ms (A4) | 0.373ms (A5) | 0.57x | 0.57x | — | 11.45x |
| matfree_action | cuda/fp64 | N=12288(dof=36864) | 0.397ms | — | 0.633ms (A1-opt) | 0.886ms | — | 4.232ms (A4) | 0.381ms (A5) | 0.60x | 0.60x | — | 11.11x |
| solver_direct | cuda/fp32 | N=16(dof=48,steps=26) | — | — | 73.656ms (A1-opt) | — | — | 0.180s (A4) | 70.065ms (A5) | 0.95x | 0.95x | — | 2.56x |
| solver_direct | cuda/fp32 | N=32(dof=96,steps=72) | — | — | 0.211s (A1-opt) | — | — | 0.494s (A4) | 0.201s (A5) | 0.95x | 0.95x | — | 2.46x |
| solver_direct | cuda/fp32 | N=64(dof=192,steps=205) | — | — | 0.650s (A1-opt) | — | — | 1.529s (A4) | 0.621s (A5) | 0.95x | 0.95x | — | 2.46x |
| solver_direct | cuda/fp64 | N=16(dof=48,steps=26) | — | — | 0.126s (A1-opt) | — | — | 0.339s (A4) | 0.122s (A5) | 0.96x | 0.96x | — | 2.79x |
| solver_direct | cuda/fp64 | N=32(dof=96,steps=72) | — | — | 0.371s (A1-opt) | — | — | 0.952s (A4) | 0.353s (A5) | 0.95x | 0.95x | — | 2.69x |
| solver_direct | cuda/fp64 | N=64(dof=192,steps=205) | — | — | 1.153s (A1-opt) | — | — | 2.941s (A4) | 1.090s (A5) | 0.95x | 0.95x | — | 2.70x |
| solver_matfree | cuda/fp32 | N=16(dof=48,steps=26) | — | — | 0.194s (A1-opt) | 0.233s | — | 0.756s (A4) | 0.166s (A5) | 0.86x | 0.86x | — | 4.55x |
| solver_matfree | cuda/fp32 | N=32(dof=96,steps=72) | — | — | 0.469s (A1-opt) | 0.557s | — | 1.751s (A4) | 0.402s (A5) | 0.86x | 0.86x | — | 4.36x |
| solver_matfree | cuda/fp32 | N=64(dof=192,steps=205) | — | — | 1.355s (A1-opt) | 1.599s | — | 5.059s (A4) | 1.162s (A5) | 0.86x | 0.86x | — | 4.35x |
| solver_matfree | cuda/fp64 | N=16(dof=48,steps=26) | — | — | 0.498s (A1-opt) | 0.627s | — | 2.078s (A4) | 0.424s (A5) | 0.85x | 0.85x | — | 4.90x |
| solver_matfree | cuda/fp64 | N=32(dof=96,steps=72) | — | — | 1.269s (A1-opt) | 1.658s | — | 5.165s (A4) | 1.067s (A5) | 0.84x | 0.84x | — | 4.84x |
| solver_matfree | cuda/fp64 | N=64(dof=192,steps=205) | — | — | 3.167s (A1-opt) | 4.690s | — | 12.720s (A4) | 2.683s (A5) | 0.85x | 0.85x | — | 4.74x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cuda/fp32 | B=32 | 0.546ms | 3.950ms | 7.23x | 0.135ms | 0.223ms | 1.65x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.554ms | 4.062ms | 7.33x | 0.149ms | 0.397ms | 2.67x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.565ms | 4.011ms | 7.09x | 0.152ms | 0.301ms | 1.99x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.563ms | 4.025ms | 7.15x | 0.155ms | 0.318ms | 2.05x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.710ms | 1.963ms | 2.76x | 0.171ms | 0.450ms | 2.63x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.571ms | 4.004ms | 7.01x | 0.234ms | 0.465ms | 1.99x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 1.564ms | 4.033ms | 2.58x | 0.278ms | 0.781ms | 2.81x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.556ms | 3.931ms | 7.06x | 0.142ms | 0.379ms | 2.66x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.541ms | 3.966ms | 7.34x | 0.152ms | 0.417ms | 2.74x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.564ms | 4.052ms | 7.19x | 0.156ms | 0.432ms | 2.76x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.568ms | 4.008ms | 7.06x | 0.169ms | 0.333ms | 1.97x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.555ms | 4.036ms | 7.27x | 0.188ms | 0.392ms | 2.09x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 0.778ms | 4.534ms | 5.82x | 0.333ms | 0.702ms | 2.11x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 0.764ms | 5.473ms | 7.17x | 0.718ms | 1.296ms | 1.80x |

## 2. 跨设备对照（本 lane 仅 CUDA，无 CPU 基线，故为空）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：11 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.215ms | 1.6s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.263ms | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.314ms | 1.5s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.810ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.184ms | 1.7s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 0.442ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.198ms | 2.7s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 1.423ms | 0.0s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.312ms | 3.3s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 0.284ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.772ms | 3.8s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 1.839ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.213ms | 2.3s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.258ms | 0.2s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 0.623ms | 1.5s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.116ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.171ms | 0.4s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 0.423ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.304ms | 2.3s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 1.901ms | 0.1s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.323ms | 0.4s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 0.406ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 0.982ms | 3.8s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 3.118ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.220ms | 0.7s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 0.134ms | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.257ms | 1.8s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.360ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.770ms | 1.9s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.221ms | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.071ms | 2.5s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.778ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.215ms | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.142ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.447ms | 2.4s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.657ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.226ms | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.378ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.015ms | 2.6s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 1.509ms | 0.0s |  |

- `local_jvp cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.640e-01 > tol=1.0e-01
- `local_jvp cuda/fp64 B=262144 A2`: **FAIL_ACC** — rel_err=2.305e-03 > tol=1.0e-06
- `assembly cuda/fp64 N=48(dof=144) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=48(dof=144) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=48(dof=144) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=48(dof=144) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=384(dof=1152) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=384(dof=1152) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=384(dof=1152) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=384(dof=1152) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=3072(dof=9216) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=3072(dof=9216) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=3072(dof=9216) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=3072(dof=9216) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cuda/fp32 N=3072(dof=9216) A2`: **FAIL_ACC** — rel_err=1.434e-01 > tol=1.0e-01
- `assembly cuda/fp64 N=12288(dof=36864) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=12288(dof=36864) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=12288(dof=36864) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=12288(dof=36864) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cuda/fp32 N=12288(dof=36864) A2`: **FAIL_ACC** — rel_err=1.032e-01 > tol=1.0e-01
- `solver_direct cuda/fp64 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp64 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp64 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp64 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_direct cuda/fp32 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp32 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp32 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp32 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_direct cuda/fp64 N=32(dof=96,steps=72) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp64 N=32(dof=96,steps=72) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp64 N=32(dof=96,steps=72) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp64 N=32(dof=96,steps=72) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_direct cuda/fp32 N=32(dof=96,steps=72) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp32 N=32(dof=96,steps=72) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp32 N=32(dof=96,steps=72) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp32 N=32(dof=96,steps=72) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_direct cuda/fp64 N=64(dof=192,steps=205) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp64 N=64(dof=192,steps=205) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp64 N=64(dof=192,steps=205) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp64 N=64(dof=192,steps=205) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- （其余 4 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c08.py --out results/C08 --devices cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C08
  hardware: A100-PCIE-40GB_CUDA
  status: DONE-WITH-NEGATIVE
  rows_total: 336
  rows_ok: 282
  rows_negative: 44
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 1
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 2.647e-10
```
