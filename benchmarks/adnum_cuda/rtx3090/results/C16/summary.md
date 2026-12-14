# C16 — Coupled Elastic-Gate WCSPH Linearization & Implicit Midpoint GMRES (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorSPH` @ `4b926dbb985f`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：354（OK=288, 异常/负面=54）
- FP64 全方法相对解析参考最大误差：`2.854e-09`

## 摘要 / Abstract
本目录记录 `C16` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C16` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定耦合系统 `n=8`，size=`n8_B=` 方向向量批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，$B>2048$ 在 32GB 主机 CPU 内存下易触发 OOM）：沿用 `examples/adnum_c16.py` 几何与 `q_b = q + 1e-4*d` 协议；`A1-orig` 逐方向调用原仓 `CoupledGate.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（复用同一 Wendland C2 + Tait 压力与弹性杆公式，代数消去 `grad W` 中 `r/r` 零除项以兼容 FP32）；`A3/A4/A5` 为逐样本/vmap/compile 的 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为显式构造完整雅可比再乘向量的矩阵对照。
- `local_jvp_scalar`：自然物理总势能 `E_pot(q)=E_pressure(map(q))+E_rod(q_rod)` 及其解析梯度 `A1g-opt=-F(q)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=34/61/139/249` 广义节点、粒子云 `36/64/144/256` 触及原仓 256 上限）：8 步隐式中心点法轨迹（`T=0.04, dt=0.005`）；设备端薄适配器 `coupled_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 `scipy.sparse.linalg.gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=20`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收；按 `rtol_eff=rtol*min(||b||,1)` 抵消 `gmres_torch` 的 `max(||b||,1)` 下限）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。
- 已知边界：单系统 `solver` 每次 GMRES 仅 68–496 自由度，CUDA 易受内核启动延迟主导出现性能反转；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cpu/fp32 | n8_B=8 | 74.087ms | — | 0.139s (A1-opt) | 0.153s | 0.202s | 0.231s (A4) | — (—) | 1.66x | 1.66x | 0.9x | — |
| local_jvp | cpu/fp32 | n8_B=32 | 0.201s | — | 0.338s (A1-opt) | 0.431s | 0.729s | 0.561s (A4) | — (—) | 1.66x | 1.66x | 1.3x | — |
| local_jvp | cpu/fp32 | n8_B=128 | 0.216s | — | 0.348s (A1-opt) | 0.405s | 3.382s | 0.583s (A4) | — (—) | 1.68x | 1.68x | 5.8x | — |
| local_jvp | cpu/fp32 | n8_B=512 | 0.261s | — | 75.528ms (A1-opt) | 0.547s | 11.139s | 0.742s (A4) | — (—) | 9.83x | 9.83x | 15.0x | — |
| local_jvp | cpu/fp32 | n8_B=2048 | 0.479s | — | 1.027s (A1-opt) | 1.038s | 48.918s | 1.461s (A4) | — (—) | 1.42x | 1.42x | 33.5x | — |
| local_jvp | cpu/fp64 | n8_B=8 | 78.501ms | 0.407s | 0.141s (A1-opt) | 0.147s | 0.169s | 0.228s (A4) | — (—) | 1.61x | 1.61x | 0.7x | — |
| local_jvp | cpu/fp64 | n8_B=32 | 0.204s | 1.672s | 0.378s (A1-opt) | 0.407s | 0.699s | 0.573s (A4) | — (—) | 1.52x | 1.52x | 1.2x | — |
| local_jvp | cpu/fp64 | n8_B=128 | 20.818ms | 6.814s | 0.367s (A1-opt) | 0.421s | 3.095s | 0.595s (A4) | — (—) | 1.62x | 1.62x | 5.2x | — |
| local_jvp | cpu/fp64 | n8_B=512 | 0.300s | — | 0.531s (A1-opt) | 0.620s | 12.373s | 0.781s (A4) | — (—) | 1.47x | 1.47x | 15.8x | — |
| local_jvp | cpu/fp64 | n8_B=2048 | 0.724s | — | 1.337s (A1-opt) | 1.309s | 48.440s | 1.997s (A4) | — (—) | 1.49x | 1.49x | 24.3x | — |
| local_jvp | cuda/fp32 | n8_B=8 | 2.928ms | — | 0.249ms (A1-opt-c) | 2.853ms | 0.101s | 13.934ms (A4) | 0.405ms (A5) | 1.63x | 0.14x | 7.3x | 34.44x |
| local_jvp | cuda/fp32 | n8_B=32 | 1.296ms | — | 0.287ms (A1-opt-c) | 2.853ms | 0.389s | 14.371ms (A4) | 0.414ms (A5) | 1.44x | 0.19x | 27.1x | 34.70x |
| local_jvp | cuda/fp32 | n8_B=128 | 3.777ms | — | 0.429ms (A1-opt-c) | 5.342ms | 1.574s | 14.591ms (A4) | 0.681ms (A5) | 1.59x | 0.31x | 107.9x | 21.44x |
| local_jvp | cuda/fp32 | n8_B=512 | 1.831ms | — | 0.424ms (A1-opt-c) | 2.981ms | 6.341s | 14.859ms (A4) | 0.677ms (A5) | 1.60x | 0.30x | 426.7x | 21.94x |
| local_jvp | cuda/fp32 | n8_B=2048 | 3.713ms | — | 1.116ms (A1-opt-c) | 7.640ms | 25.055s | 14.728ms (A4) | 1.140ms (A5) | 1.02x | 0.17x | 1701.1x | 12.92x |
| local_jvp | cuda/fp64 | n8_B=8 | 2.288ms | — | 0.331ms (A1-opt-c) | 2.861ms | 94.532ms | 12.892ms (A4-Jrev) | 0.509ms (A5) | 1.54x | 0.24x | 7.3x | 25.32x |
| local_jvp | cuda/fp64 | n8_B=32 | 1.323ms | — | 0.399ms (A1-opt-c) | 2.894ms | 0.383s | 13.889ms (A4) | 0.631ms (A5) | 1.58x | 0.21x | 27.6x | 22.01x |
| local_jvp | cuda/fp64 | n8_B=128 | 1.345ms | — | 0.494ms (A1-opt-c) | 2.930ms | 1.681s | 14.365ms (A4) | 0.761ms (A5) | 1.54x | 0.34x | 117.0x | 18.87x |
| local_jvp | cuda/fp64 | n8_B=512 | 2.129ms | — | 1.374ms (A1-opt-c) | 4.581ms | 6.488s | 14.751ms (A4) | 1.650ms (A5) | 1.20x | 0.43x | 439.9x | 8.94x |
| local_jvp | cuda/fp64 | n8_B=2048 | 7.698ms | — | 4.708ms (A1-opt-c) | 15.680ms | 25.208s | 22.618ms (A4) | 5.619ms (A5) | 1.19x | 0.41x | 1114.5x | 4.03x |
| local_jvp_scalar | cpu/fp32 | n8_B=8 | 62.985ms | — | 76.023ms (A1g-opt) | — | — | 0.128s (A4g-rev) | — (—) | 1.68x | 1.68x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=32 | 0.176s | — | 0.204s (A1g-opt) | — | — | 0.413s (A4g-rev) | — (—) | 2.02x | 2.02x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=128 | 0.171s | — | 0.212s (A1g-opt) | — | — | 0.416s (A4g-rev) | — (—) | 1.96x | 1.96x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=512 | 53.011ms | — | 0.233s (A1g-opt) | — | — | 0.532s (A4g-rev) | — (—) | 2.28x | 2.28x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=2048 | 0.495s | — | 0.458s (A1g-opt) | — | — | 1.064s (A4g-rev) | — (—) | 2.32x | 2.32x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=8 | 59.992ms | — | 73.024ms (A1g-opt) | — | — | 0.126s (A4g-rev) | — (—) | 1.73x | 1.73x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=32 | 0.205s | — | 0.224s (A1g-opt) | — | — | 0.368s (A4g-rev) | — (—) | 1.64x | 1.64x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=128 | 0.178s | — | 0.199s (A1g-opt) | — | — | 0.434s (A4g-rev) | — (—) | 2.18x | 2.18x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=512 | 80.304ms | — | 0.306s (A1g-opt) | — | — | 0.560s (A4g-rev) | — (—) | 1.83x | 1.83x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=2048 | 0.719s | — | 0.747s (A1g-opt) | — | — | 1.517s (A4g-rev) | — (—) | 2.03x | 2.03x | — | — |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 1.079ms | — | 0.147ms (A1g-opt-c) | — | — | 5.900ms (A4g-rev) | 0.340ms (A5g-rev) | 2.31x | 0.27x | — | 17.33x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 1.083ms | — | 0.164ms (A1g-opt-c) | — | — | 6.371ms (A4g-rev) | 0.378ms (A5g-rev) | 2.31x | 0.30x | — | 16.84x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 1.101ms | — | 0.267ms (A1g-opt-c) | — | — | 8.712ms (A4g-rev) | 0.589ms (A5g-rev) | 2.21x | 0.43x | — | 14.78x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 1.104ms | — | 0.291ms (A1g-opt-c) | — | — | 6.886ms (A4g-rev) | 1.495ms (A5g-rev) | 5.13x | 1.12x | — | 4.61x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 3.153ms | — | 0.336ms (A1g-opt-c) | — | — | 7.658ms (A4g-rev) | 1.187ms (A5g-rev) | 3.53x | 0.32x | — | 6.45x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 1.082ms | — | 0.192ms (A1g-opt-c) | — | — | 7.748ms (A4g-rev) | 0.456ms (A5g-rev) | 2.37x | 0.35x | — | 16.98x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 1.088ms | — | 0.254ms (A1g-opt-c) | — | — | 5.134ms (A4g-rev) | 0.592ms (A5g-rev) | 2.33x | 0.45x | — | 8.67x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 1.107ms | — | 0.354ms (A1g-opt-c) | — | — | 5.455ms (A4g-rev) | 1.176ms (A5g-rev) | 3.32x | 0.89x | — | 4.64x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.841ms | — | 0.833ms (A1g-opt-c) | — | — | 8.734ms (A4g-rev) | 1.632ms (A5g-rev) | 1.96x | 0.76x | — | 5.35x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 6.430ms | — | 2.780ms (A1g-opt-c) | — | — | 15.610ms (A4g-rev) | 4.191ms (A5g-rev) | 1.51x | 0.54x | — | 3.72x |
| solver | cpu/fp32 | n=6(N=34,cloud=36) | — | — | 0.207s (A1-opt) | 0.210s | — | 0.234s (A4) | — (—) | 1.13x | 1.13x | — | — |
| solver | cpu/fp32 | n=8(N=61,cloud=64) | — | — | 0.191s (A1-opt) | 0.209s | — | 0.212s (A4) | — (—) | 1.11x | 1.11x | — | — |
| solver | cpu/fp32 | n=12(N=139,cloud=144) | — | — | 1.120s (A1-opt) | 1.221s | — | 1.107s (A4) | — (—) | 0.99x | 0.99x | — | — |
| solver | cpu/fp32 | n=16(N=249,cloud=256) | — | — | 3.528s (A1-opt) | 3.522s | — | 3.529s (A4) | — (—) | 1.00x | 1.00x | — | — |
| solver | cpu/fp64 | n=6(N=34,cloud=36) | — | 0.153s | 14.066s (A1-opt) | — | 0.691s | 6.615s (A4) | — (—) | 0.47x | 0.47x | 0.1x | — |
| solver | cpu/fp64 | n=8(N=61,cloud=64) | — | 3.288s | 4.101s (A1-opt) | 7.578s | 3.915s | 6.898s (A4) | — (—) | 1.68x | 1.68x | 0.6x | — |
| solver | cpu/fp64 | n=12(N=139,cloud=144) | — | 7.287s | — | — | 7.495s | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | n=16(N=249,cloud=256) | — | 15.645s | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp32 | n=6(N=34,cloud=36) | — | — | 22.208ms (A1-opt-c) | 22.565ms | — | 22.323ms (A4) | 27.150ms (A5) | 1.01x | 0.98x | — | 0.82x |
| solver | cuda/fp32 | n=8(N=61,cloud=64) | — | — | 22.140ms (A1-opt-c) | 22.458ms | — | 22.206ms (A4) | 22.393ms (A5) | 1.00x | 0.99x | — | 0.99x |
| solver | cuda/fp32 | n=12(N=139,cloud=144) | — | — | 22.502ms (A1-opt-c) | 22.547ms | — | 22.489ms (A4) | 23.772ms (A5) | 1.00x | 0.99x | — | 0.95x |
| solver | cuda/fp32 | n=16(N=249,cloud=256) | — | — | 23.470ms (A1-opt) | 24.944ms | — | 23.061ms (A4) | 24.119ms (A5) | 0.98x | 0.98x | — | 0.96x |
| solver | cuda/fp64 | n=6(N=34,cloud=36) | — | — | 0.532s (A1-opt-c) | 0.982s | — | 3.715s (A4) | 0.508s (A5) | 0.95x | 0.57x | — | 7.31x |
| solver | cuda/fp64 | n=8(N=61,cloud=64) | — | — | 0.511s (A1-opt-c) | 0.973s | — | 3.567s (A4) | 0.502s (A5) | 0.98x | 0.55x | — | 7.11x |
| solver | cuda/fp64 | n=12(N=139,cloud=144) | — | — | 0.537s (A1-opt-c) | 1.029s | — | 3.770s (A4) | 0.537s (A5) | 1.00x | 0.57x | — | 7.02x |
| solver | cuda/fp64 | n=16(N=249,cloud=256) | — | — | 0.539s (A1-opt-c) | 1.046s | — | 3.917s (A4) | 0.550s (A5) | 1.02x | 0.58x | — | 7.12x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | n8_B=8 | 62.985ms | 0.128s | 2.03x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=32 | 0.176s | 0.413s | 2.35x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=128 | 0.171s | 0.416s | 2.43x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=512 | 53.011ms | 0.532s | 10.03x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=2048 | 0.495s | 1.064s | 2.15x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=8 | 59.992ms | 0.126s | 2.10x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=32 | 0.205s | 0.368s | 1.80x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=128 | 0.178s | 0.434s | 2.44x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=512 | 80.304ms | 0.560s | 6.98x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=2048 | 0.719s | 1.517s | 2.11x | — | — | — |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 1.079ms | 5.900ms | 5.47x | 0.128ms | 0.340ms | 2.66x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 1.083ms | 6.371ms | 5.88x | 0.141ms | 0.378ms | 2.69x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 1.101ms | 8.712ms | 7.91x | 0.212ms | 0.589ms | 2.78x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 1.104ms | 6.886ms | 6.24x | 0.210ms | 1.495ms | 7.12x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 3.153ms | 7.658ms | 2.43x | 0.214ms | 1.187ms | 5.54x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 1.082ms | 7.748ms | 7.16x | 0.187ms | 0.456ms | 2.43x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 1.088ms | 5.134ms | 4.72x | 0.201ms | 0.592ms | 2.94x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 1.107ms | 5.455ms | 4.93x | 0.222ms | 1.176ms | 5.31x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.841ms | 8.734ms | 4.74x | 0.393ms | 1.632ms | 4.16x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 6.430ms | 15.610ms | 2.43x | 1.098ms | 4.191ms | 3.82x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_jvp | fp32 | n8_B=8 | 0.139s | 0.249ms | 558.89x | 0.231s | 0.405ms | 571.30x | 343.59x | no |
| local_jvp | fp32 | n8_B=32 | 0.338s | 0.287ms | 1175.91x | 0.561s | 0.414ms | 1355.88x | 815.75x | no |
| local_jvp | fp32 | n8_B=128 | 0.348s | 0.429ms | 811.21x | 0.583s | 0.681ms | 857.21x | 511.27x | no |
| local_jvp | fp32 | n8_B=512 | 75.528ms | 0.424ms | 178.13x | 0.742s | 0.677ms | 1095.99x | 111.54x | no |
| local_jvp | fp32 | n8_B=2048 | 1.027s | 1.116ms | 920.25x | 1.461s | 1.140ms | 1282.06x | 900.68x | no |
| local_jvp | fp64 | n8_B=8 | 0.141s | 0.331ms | 426.21x | 0.228s | 0.509ms | 447.37x | 277.10x | no |
| local_jvp | fp64 | n8_B=32 | 0.378s | 0.399ms | 948.24x | 0.573s | 0.631ms | 907.52x | 598.86x | no |
| local_jvp | fp64 | n8_B=128 | 0.367s | 0.494ms | 742.62x | 0.595s | 0.761ms | 782.02x | 482.28x | no |
| local_jvp | fp64 | n8_B=512 | 0.531s | 1.374ms | 386.56x | 0.781s | 1.650ms | 473.36x | 321.91x | no |
| local_jvp | fp64 | n8_B=2048 | 1.337s | 4.708ms | 283.95x | 1.997s | 5.619ms | 355.44x | 237.93x | no |
| local_jvp_scalar | fp32 | n8_B=8 | 76.023ms | 0.147ms | 516.01x | 0.128s | 0.340ms | 376.01x | 223.27x | no |
| local_jvp_scalar | fp32 | n8_B=32 | 0.204s | 0.164ms | 1243.77x | 0.413s | 0.378ms | 1090.88x | 539.14x | no |
| local_jvp_scalar | fp32 | n8_B=128 | 0.212s | 0.267ms | 793.14x | 0.416s | 0.589ms | 705.78x | 359.63x | no |
| local_jvp_scalar | fp32 | n8_B=512 | 0.233s | 0.291ms | 800.00x | 0.532s | 1.495ms | 355.50x | 155.81x | no |
| local_jvp_scalar | fp32 | n8_B=2048 | 0.458s | 0.336ms | 1361.96x | 1.064s | 1.187ms | 896.34x | 385.82x | no |
| local_jvp_scalar | fp64 | n8_B=8 | 73.024ms | 0.192ms | 379.61x | 0.126s | 0.456ms | 276.18x | 160.06x | no |
| local_jvp_scalar | fp64 | n8_B=32 | 0.224s | 0.254ms | 880.90x | 0.368s | 0.592ms | 621.48x | 378.35x | no |
| local_jvp_scalar | fp64 | n8_B=128 | 0.199s | 0.354ms | 562.24x | 0.434s | 1.176ms | 368.95x | 169.26x | no |
| local_jvp_scalar | fp64 | n8_B=512 | 0.306s | 0.833ms | 367.93x | 0.560s | 1.632ms | 343.52x | 187.82x | no |
| local_jvp_scalar | fp64 | n8_B=2048 | 0.747s | 2.780ms | 268.70x | 1.517s | 4.191ms | 361.97x | 178.23x | no |
| solver | fp32 | n=6(N=34,cloud=36) | 0.207s | 22.208ms | 9.31x | 0.234s | 22.323ms | 10.47x | 9.27x | no |
| solver | fp32 | n=8(N=61,cloud=64) | 0.191s | 22.140ms | 8.64x | 0.212s | 22.206ms | 9.55x | 8.62x | no |
| solver | fp32 | n=12(N=139,cloud=144) | 1.120s | 22.502ms | 49.77x | 1.107s | 22.489ms | 49.24x | 49.80x | no |
| solver | fp32 | n=16(N=249,cloud=256) | 3.528s | 23.470ms | 150.32x | 3.529s | 23.061ms | 153.02x | 152.99x | no |
| solver | fp64 | n=6(N=34,cloud=36) | 14.066s | 0.532s | 26.42x | 6.615s | 0.508s | 13.01x | 27.67x | no |
| solver | fp64 | n=8(N=61,cloud=64) | 4.101s | 0.511s | 8.02x | 6.898s | 0.502s | 13.75x | 8.18x | no |
| solver | fp64 | n=12(N=139,cloud=144) | — | 0.537s | — | — | 0.537s | — | — | no |
| solver | fp64 | n=16(N=249,cloud=256) | — | 0.539s | — | — | 0.550s | — | — | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：9 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.373ms | 0.4s |  |
| local_jvp/fp32/n8_B=8/A1-opt-c | cuda_graph | OK | 0.248ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 1.116ms | 7.4s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | cuda_graph | OK | 6.455ms | 0.0s |  |
| local_jvp/fp32/n8_B=8/A5 | torch.compile(static) | OK | 0.620ms | 0.6s |  |
| local_jvp/fp32/n8_B=8/A5 | cuda_graph | OK | 0.403ms | 0.1s |  |
| local_jvp/fp32/n8_B=2048/A5 | torch.compile(static) | OK | 1.117ms | 7.5s |  |
| local_jvp/fp32/n8_B=2048/A5 | cuda_graph | OK | 10.374ms | 0.1s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | torch.compile(static) | OK | 0.878ms | 0.8s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | cuda_graph | OK | 2.943ms | 0.1s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | torch.compile(static) | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp32/n8_B=2048/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp32/n8_B=2048/A5-Jrev | torch.compile(dynamic) | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.875ms | 8.3s |  |
| local_jvp/fp64/n8_B=8/A1-opt-c | cuda_graph | OK | 0.329ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 4.746ms | 8.2s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | cuda_graph | OK | 13.431ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5 | torch.compile(static) | OK | 0.713ms | 0.7s |  |
| local_jvp/fp64/n8_B=8/A5 | cuda_graph | OK | 0.508ms | 0.1s |  |
| local_jvp/fp64/n8_B=2048/A5 | torch.compile(static) | OK | 5.769ms | 8.0s |  |
| local_jvp/fp64/n8_B=2048/A5 | cuda_graph | OK | 21.517ms | 0.2s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | torch.compile(static) | OK | 3.914ms | 1.2s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | cuda_graph | OK | 5.922ms | 0.1s |  |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(static) | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=2048/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(dynamic) | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | torch.compile(static) | OK | 0.182ms | 0.2s |  |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | cuda_graph | OK | 0.124ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.197ms | 4.4s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | cuda_graph | OK | 3.063ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.259ms | 0.2s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.146ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.329ms | 3.4s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | cuda_graph | OK | 3.549ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.815ms | 0.3s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.339ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.175ms | 7.3s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 7.070ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | torch.compile(static) | OK | 0.222ms | 0.2s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | cuda_graph | OK | 0.194ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | torch.compile(static) | OK | 1.096ms | 4.8s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | cuda_graph | OK | 6.229ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.412ms | 0.2s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.190ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 2.836ms | 4.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | cuda_graph | OK | 7.347ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.253ms | 0.3s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.454ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 4.502ms | 8.3s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 14.880ms | 0.1s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 6 条）：
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] torch.compile(dynamic): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(dynamic): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `local_jvp cpu/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cpu/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cpu/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cpu/fp64 n8_B=512 A1-orig`: **TIMEOUT** — single probe 26.73s > max_single=15s
- `local_jvp cpu/fp64 n8_B=512 A4-Jrev`: **TIMEOUT** — full Jacobian vmap(jacrev) then matvec (matrix-form contrast)
- `local_jvp cpu/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cpu/fp64 n8_B=2048 A1-orig`: **TIMEOUT** — single probe 93.51s > max_single=15s
- `local_jvp cpu/fp64 n8_B=2048 A4-Jrev`: **OOM** — host RAM OOM guard: vmap(jacrev) B=2048 d_in=122 d_out=122 bare_jac=243.9MB
- `local_jvp cpu/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cpu/fp32 n8_B=2048 A4-Jrev`: **OOM** — host RAM OOM guard: vmap(jacrev) B=2048 d_in=122 d_out=122 bare_jac=121.9MB
- `local_jvp cuda/fp64 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp64 n8_B=2048 A4-Jrev`: **ERROR** — RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `local_jvp cuda/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `local_jvp cuda/fp32 n8_B=2048 A4-Jrev`: **ERROR** — RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `solver cpu/fp64 n=6(N=34,cloud=36) A2`: **TIMEOUT** — single probe 20.47s > max_single=15s
- `solver cpu/fp32 n=6(N=34,cloud=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cpu/fp32 n=6(N=34,cloud=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=6(N=34,cloud=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=6(N=34,cloud=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=6(N=34,cloud=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=6(N=34,cloud=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cpu/fp32 n=8(N=61,cloud=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cpu/fp32 n=8(N=61,cloud=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=8(N=61,cloud=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp64 n=8(N=61,cloud=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=8(N=61,cloud=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cuda/fp32 n=8(N=61,cloud=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cpu/fp64 n=12(N=139,cloud=144) A1-opt`: **TIMEOUT** — single probe 50.70s > max_single=15s
- `solver cpu/fp64 n=12(N=139,cloud=144) A2`: **TIMEOUT** — single probe 103.36s > max_single=15s
- `solver cpu/fp64 n=12(N=139,cloud=144) A4`: **TIMEOUT** — single probe 72.53s > max_single=15s
- `solver cpu/fp32 n=12(N=139,cloud=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- `solver cpu/fp32 n=12(N=139,cloud=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 coupled positions required
- （其余 14 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c16.py --out results/C16 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 8 32 128 512 2048
```

```text
TEST_RESULT:
  case: C16
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 354
  rows_ok: 288
  rows_negative: 54
  compile_failures: 6
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.854e-09
```
