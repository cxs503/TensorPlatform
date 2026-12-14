# C17 — Periodic WCSPH Implicit Pressure Operator & Midpoint GMRES (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorSPH` @ `55adf778e3ca`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：356（OK=296, 异常/负面=48）
- FP64 全方法相对解析参考最大误差：`2.817e-08`

## 摘要 / Abstract
本目录记录 `C17` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C17` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定晶格 `n=8` 共 `64` 粒子，size=`n8_B=` 方向批量，默认 8..2048；因单样本含 $N(N-1)/2$ 粒子对，避免在 32GB CPU 主机上超出可用内存）：沿用 `examples/adnum_c17.py` 参数 `h=1.3/n, rho0=1, c0=1, gamma=7` 与 `x_b=x+1e-4*v`；`A1-orig` 逐方向调用原仓 `PeriodicPressure.action(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零同步向量化批量解析方向导数（代数消去 `grad W` 中 `r/r` 零除项以安全支持 FP32）；`A3/A4/A5` 为 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为完整雅可比矩阵对照。
- `local_jvp_scalar`：自然物理内能 `E_int(x)=Σ m_a e(rho_a)` 及其解析梯度 `A1g-opt=-m·F(x)`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`n=` 网格档位，默认 `6, 8, 12, 16`，对应 `N=36/64/144/256` 粒子）：4 步隐式中心点法轨迹（`T=0.04, dt=0.01`）；设备端薄适配器 `pressure_step_dev` 绕过原仓 CPU/FP64 校验并用 `ab.gmres_torch` 替代 scipy `gmres`，严格保持同一外层 Newton max-norm 判据（FP64 `tol=1e-11`, `max_iterations=15`, 12 步回溯）与内层 GMRES 判据（`rtol=1e-9, atol=1e-14, restart=30, maxit=300` 及显式真残差验收，按 `rtol_eff=rtol*min(||b||,1)` 精确匹配 scipy 容差）；FP32 独立放宽至 Newton `1e-4` / GMRES `rtol=1e-4, atol=1e-6`。
- 已知边界：单系统 `solver` 每次 GMRES 仅 72–512 自由度，CUDA 易受内核启动延迟主导；原仓 `A1-orig`/`A3-orig` 在 CUDA 与 FP32 均诚实报 UNSUPPORTED。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cpu/fp32 | n8_B=8 | 75.992ms | — | 0.144s (A1-opt) | 0.139s | 0.134s | 0.195s (A4) | — (—) | 1.35x | 1.35x | 0.7x | — |
| local_jvp | cpu/fp32 | n8_B=32 | 2.150ms | — | 4.071ms (A1-opt) | 4.359ms | 0.541s | 0.463s (A4) | — (—) | 113.64x | 113.64x | 1.2x | — |
| local_jvp | cpu/fp32 | n8_B=128 | 0.197s | — | 0.335s (A1-opt) | 10.321ms | 2.493s | 0.542s (A4) | — (—) | 1.62x | 1.62x | 4.6x | — |
| local_jvp | cpu/fp32 | n8_B=512 | 74.909ms | — | 59.786ms (A1-opt) | 0.474s | 9.543s | 0.634s (A4) | — (—) | 10.60x | 10.60x | 15.1x | — |
| local_jvp | cpu/fp32 | n8_B=2048 | 0.380s | — | 0.856s (A1-opt) | 0.776s | 37.432s | 1.129s (A4) | — (—) | 1.32x | 1.32x | 33.2x | — |
| local_jvp | cpu/fp64 | n8_B=8 | 80.004ms | 0.356s | 3.697ms (A1-opt) | 3.452ms | 96.880ms | 0.190s (A4) | — (—) | 51.27x | 51.27x | 0.5x | — |
| local_jvp | cpu/fp64 | n8_B=32 | 2.978ms | 88.710ms | 0.344s (A1-opt) | 0.381s | 0.653s | 18.450ms (A4) | — (—) | 0.05x | 0.05x | 35.4x | — |
| local_jvp | cpu/fp64 | n8_B=128 | 0.200s | 6.065s | 0.351s (A1-opt) | 42.138ms | 2.196s | 0.545s (A4) | — (—) | 1.55x | 1.55x | 4.0x | — |
| local_jvp | cpu/fp64 | n8_B=512 | 76.633ms | — | 0.399s (A1-opt) | 0.604s | 5.941s | 0.674s (A4) | — (—) | 1.69x | 1.69x | 8.8x | — |
| local_jvp | cpu/fp64 | n8_B=2048 | 0.651s | — | 1.305s (A1-opt) | 1.367s | 38.157s | 1.828s (A4) | — (—) | 1.40x | 1.40x | 20.9x | — |
| local_jvp | cuda/fp32 | n8_B=8 | 0.555ms | — | 0.180ms (A1-opt-c) | 1.379ms | 61.611ms | 4.929ms (A4-Jrev) | 0.196ms (A5) | 1.09x | 0.19x | 12.5x | 25.15x |
| local_jvp | cuda/fp32 | n8_B=32 | 0.543ms | — | 0.149ms (A1-opt-c) | 1.385ms | 0.249s | 8.775ms (A4) | 0.191ms (A5) | 1.28x | 0.19x | 28.4x | 46.01x |
| local_jvp | cuda/fp32 | n8_B=128 | 0.545ms | — | 0.147ms (A1-opt-c) | 1.385ms | 0.992s | 8.859ms (A4) | 0.268ms (A5) | 1.82x | 0.26x | 111.9x | 33.00x |
| local_jvp | cuda/fp32 | n8_B=512 | 0.964ms | — | 0.165ms (A1-opt-c) | 2.178ms | 3.919s | 8.999ms (A4) | 0.199ms (A5) | 1.21x | 0.11x | 435.5x | 45.15x |
| local_jvp | cuda/fp32 | n8_B=2048 | 3.511ms | — | 0.364ms (A1-opt-c) | 7.298ms | 16.163s | 10.865ms (A4) | 0.478ms (A5) | 1.31x | 0.07x | 1487.6x | 22.75x |
| local_jvp | cuda/fp64 | n8_B=8 | 0.552ms | — | 0.148ms (A1-opt-c) | 1.452ms | 63.501ms | 7.596ms (A4-Jrev) | 0.188ms (A5) | 1.27x | 0.18x | 8.4x | 40.44x |
| local_jvp | cuda/fp64 | n8_B=32 | 0.542ms | — | 0.190ms (A1-opt-c) | 1.401ms | 0.250s | 8.640ms (A4) | 0.241ms (A5) | 1.27x | 0.24x | 28.9x | 35.79x |
| local_jvp | cuda/fp64 | n8_B=128 | 0.547ms | — | 0.468ms (A1-opt-c) | 1.392ms | 1.007s | 8.769ms (A4) | 0.543ms (A5) | 1.16x | 0.48x | 114.9x | 16.14x |
| local_jvp | cuda/fp64 | n8_B=512 | 1.913ms | — | 1.469ms (A1-opt-c) | 4.099ms | 3.919s | 8.920ms (A4) | 1.723ms (A5) | 1.17x | 0.49x | 439.4x | 5.18x |
| local_jvp | cuda/fp64 | n8_B=2048 | 7.368ms | — | 4.873ms (A1-opt-c) | 14.771ms | 15.631s | 21.654ms (A4) | 6.365ms (A5) | 1.31x | 0.47x | 721.9x | 3.40x |
| local_jvp_scalar | cpu/fp32 | n8_B=8 | 66.950ms | — | 83.922ms (A1g-opt) | — | — | 0.136s (A4g-rev) | — (—) | 1.62x | 1.62x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=32 | 1.505ms | — | 5.959ms (A1g-opt) | — | — | 0.379s (A4g-rev) | — (—) | 63.61x | 63.61x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=128 | 4.141ms | — | 0.190s (A1g-opt) | — | — | 0.360s (A4g-rev) | — (—) | 1.90x | 1.90x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=512 | 25.783ms | — | 0.228s (A1g-opt) | — | — | 0.399s (A4g-rev) | — (—) | 1.75x | 1.75x | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=2048 | 0.292s | — | 0.429s (A1g-opt) | — | — | 0.935s (A4g-rev) | — (—) | 2.18x | 2.18x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=8 | 63.989ms | — | 78.801ms (A1g-opt) | — | — | 0.134s (A4g-rev) | — (—) | 1.70x | 1.70x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=32 | 0.177s | — | 61.724ms (A1g-opt) | — | — | 6.865ms (A4g-rev) | — (—) | 0.11x | 0.11x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=128 | 0.194s | — | 0.210s (A1g-opt) | — | — | 0.401s (A4g-rev) | — (—) | 1.90x | 1.90x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=512 | 0.218s | — | 0.267s (A1g-opt) | — | — | 0.498s (A4g-rev) | — (—) | 1.87x | 1.87x | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=2048 | 0.647s | — | 0.641s (A1g-opt) | — | — | 1.306s (A4g-rev) | — (—) | 2.04x | 2.04x | — | — |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.624ms | — | 94.1µs (A1g-opt-c) | — | — | 2.185ms (A4g-rev) | 0.182ms (A5g-rev) | 1.94x | 0.32x | — | 11.99x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 0.625ms | — | 0.109ms (A1g-opt-c) | — | — | 3.386ms (A4g-rev) | 0.209ms (A5g-rev) | 1.91x | 0.36x | — | 16.18x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.637ms | — | 0.136ms (A1g-opt-c) | — | — | 2.347ms (A4g-rev) | 0.409ms (A5g-rev) | 3.02x | 0.72x | — | 5.73x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.856ms | — | 0.186ms (A1g-opt-c) | — | — | 3.270ms (A4g-rev) | 0.946ms (A5g-rev) | 5.08x | 0.96x | — | 3.46x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 3.030ms | — | 0.271ms (A1g-opt-c) | — | — | 7.041ms (A4g-rev) | 0.963ms (A5g-rev) | 3.55x | 0.27x | — | 7.31x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.624ms | — | 0.134ms (A1g-opt-c) | — | — | 3.443ms (A4g-rev) | 0.274ms (A5g-rev) | 2.04x | 0.48x | — | 12.55x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.631ms | — | 0.141ms (A1g-opt-c) | — | — | 3.214ms (A4g-rev) | 0.398ms (A5g-rev) | 2.83x | 0.70x | — | 8.08x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 0.632ms | — | 0.257ms (A1g-opt-c) | — | — | 3.278ms (A4g-rev) | 0.676ms (A5g-rev) | 2.63x | 1.19x | — | 4.85x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.682ms | — | 0.757ms (A1g-opt-c) | — | — | 3.949ms (A4g-rev) | 1.618ms (A5g-rev) | 2.14x | 0.84x | — | 2.44x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 6.423ms | — | 2.239ms (A1g-opt-c) | — | — | 14.827ms (A4g-rev) | 4.075ms (A5g-rev) | 1.82x | 0.55x | — | 3.64x |
| solver | cpu/fp32 | n=6(N=36) | — | — | 46.034ms (A1-opt) | 4.802ms | — | 0.103s (A4) | — (—) | 2.24x | 2.24x | — | — |
| solver | cpu/fp32 | n=8(N=64) | — | — | 27.678ms (A1-opt) | 6.514ms | — | 97.959ms (A4) | — (—) | 3.54x | 3.54x | — | — |
| solver | cpu/fp32 | n=12(N=144) | — | — | 9.132ms (A1-opt) | 16.408ms | — | 0.212s (A4) | — (—) | 23.25x | 23.25x | — | — |
| solver | cpu/fp32 | n=16(N=256) | — | — | 1.720s (A1-opt) | 80.349ms | — | 1.655s (A4) | — (—) | 0.96x | 0.96x | — | — |
| solver | cpu/fp64 | n=6(N=36) | — | 43.983ms | 2.336s (A1-opt) | 6.107s | 0.157s | 2.799s (A4) | — (—) | 1.20x | 1.20x | 0.1x | — |
| solver | cpu/fp64 | n=8(N=64) | — | 1.115s | 3.276s (A1-opt) | 1.808s | 1.376s | 2.849s (A4) | — (—) | 0.87x | 0.87x | 0.5x | — |
| solver | cpu/fp64 | n=12(N=144) | — | 0.119s | 0.934s (A1-opt) | 22.318s | 2.342s | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | n=16(N=256) | — | 2.305s | — | 13.916s | 8.367s | 13.219s (A4) | — (—) | — | — | 0.6x | — |
| solver | cuda/fp32 | n=6(N=36) | — | — | 4.737ms (A1-opt) | 4.696ms | — | 4.750ms (A4) | 4.837ms (A5) | 1.00x | 1.00x | — | 0.98x |
| solver | cuda/fp32 | n=8(N=64) | — | — | 4.810ms (A1-opt-c) | 4.781ms | — | 4.844ms (A4) | 4.776ms (A5) | 0.99x | 0.99x | — | 1.01x |
| solver | cuda/fp32 | n=12(N=144) | — | — | 4.720ms (A1-opt-c) | 4.742ms | — | 4.771ms (A4) | 4.898ms (A5) | 1.01x | 0.99x | — | 0.97x |
| solver | cuda/fp32 | n=16(N=256) | — | — | 4.763ms (A1-opt) | 4.744ms | — | 4.798ms (A4) | 4.750ms (A5) | 1.00x | 1.00x | — | 1.01x |
| solver | cuda/fp64 | n=6(N=36) | — | — | 0.177s (A1-opt-c) | 0.280s | — | 1.183s (A4) | 0.165s (A5) | 0.93x | 0.62x | — | 7.17x |
| solver | cuda/fp64 | n=8(N=64) | — | — | 51.491ms (A1-opt-c) | 0.140s | — | 0.477s (A4) | 0.164s (A5) | 3.19x | 1.88x | — | 2.90x |
| solver | cuda/fp64 | n=12(N=144) | — | — | 0.179s (A1-opt-c) | 0.283s | — | 1.183s (A4) | 0.177s (A5) | 0.99x | 0.67x | — | 6.70x |
| solver | cuda/fp64 | n=16(N=256) | — | — | 0.179s (A1-opt-c) | 0.279s | — | 1.168s (A4) | 0.169s (A5) | 0.95x | 0.64x | — | 6.90x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | n8_B=8 | 66.950ms | 0.136s | 2.03x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=32 | 1.505ms | 0.379s | 251.91x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=128 | 4.141ms | 0.360s | 87.05x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=512 | 25.783ms | 0.399s | 15.48x | — | — | — |
| local_jvp_scalar | cpu/fp32 | n8_B=2048 | 0.292s | 0.935s | 3.20x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=8 | 63.989ms | 0.134s | 2.09x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=32 | 0.177s | 6.865ms | 0.04x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=128 | 0.194s | 0.401s | 2.07x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=512 | 0.218s | 0.498s | 2.29x | — | — | — |
| local_jvp_scalar | cpu/fp64 | n8_B=2048 | 0.647s | 1.306s | 2.02x | — | — | — |
| local_jvp_scalar | cuda/fp32 | n8_B=8 | 0.624ms | 2.185ms | 3.50x | 92.3µs | 0.182ms | 1.97x |
| local_jvp_scalar | cuda/fp32 | n8_B=32 | 0.625ms | 3.386ms | 5.42x | 0.105ms | 0.209ms | 1.99x |
| local_jvp_scalar | cuda/fp32 | n8_B=128 | 0.637ms | 2.347ms | 3.69x | 0.131ms | 0.409ms | 3.13x |
| local_jvp_scalar | cuda/fp32 | n8_B=512 | 0.856ms | 3.270ms | 3.82x | 0.132ms | 0.946ms | 7.16x |
| local_jvp_scalar | cuda/fp32 | n8_B=2048 | 3.030ms | 7.041ms | 2.32x | 0.132ms | 0.963ms | 7.31x |
| local_jvp_scalar | cuda/fp64 | n8_B=8 | 0.624ms | 3.443ms | 5.51x | 0.125ms | 0.274ms | 2.19x |
| local_jvp_scalar | cuda/fp64 | n8_B=32 | 0.631ms | 3.214ms | 5.09x | 0.133ms | 0.398ms | 2.99x |
| local_jvp_scalar | cuda/fp64 | n8_B=128 | 0.632ms | 3.278ms | 5.19x | 0.140ms | 0.676ms | 4.82x |
| local_jvp_scalar | cuda/fp64 | n8_B=512 | 1.682ms | 3.949ms | 2.35x | 0.283ms | 1.618ms | 5.72x |
| local_jvp_scalar | cuda/fp64 | n8_B=2048 | 6.423ms | 14.827ms | 2.31x | 0.996ms | 4.075ms | 4.09x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_jvp | fp32 | n8_B=8 | 0.144s | 0.180ms | 798.95x | 0.195s | 0.196ms | 995.14x | 734.88x | no |
| local_jvp | fp32 | n8_B=32 | 4.071ms | 0.149ms | 27.38x | 0.463s | 0.191ms | 2425.47x | 21.34x | no |
| local_jvp | fp32 | n8_B=128 | 0.335s | 0.147ms | 2272.61x | 0.542s | 0.268ms | 2019.03x | 1247.01x | no |
| local_jvp | fp32 | n8_B=512 | 59.786ms | 0.165ms | 362.38x | 0.634s | 0.199ms | 3180.07x | 299.92x | no |
| local_jvp | fp32 | n8_B=2048 | 0.856s | 0.364ms | 2353.59x | 1.129s | 0.478ms | 2363.04x | 1792.49x | no |
| local_jvp | fp64 | n8_B=8 | 3.697ms | 0.148ms | 25.03x | 0.190s | 0.188ms | 1009.13x | 19.68x | no |
| local_jvp | fp64 | n8_B=32 | 0.344s | 0.190ms | 1811.30x | 18.450ms | 0.241ms | 76.42x | 1424.59x | no |
| local_jvp | fp64 | n8_B=128 | 0.351s | 0.468ms | 749.67x | 0.545s | 0.543ms | 1002.41x | 645.79x | no |
| local_jvp | fp64 | n8_B=512 | 0.399s | 1.469ms | 271.50x | 0.674s | 1.723ms | 391.05x | 231.60x | no |
| local_jvp | fp64 | n8_B=2048 | 1.305s | 4.873ms | 267.85x | 1.828s | 6.365ms | 287.23x | 205.05x | no |
| local_jvp_scalar | fp32 | n8_B=8 | 83.922ms | 94.1µs | 891.90x | 0.136s | 0.182ms | 746.07x | 460.51x | no |
| local_jvp_scalar | fp32 | n8_B=32 | 5.959ms | 0.109ms | 54.50x | 0.379s | 0.209ms | 1811.46x | 28.48x | no |
| local_jvp_scalar | fp32 | n8_B=128 | 0.190s | 0.136ms | 1396.23x | 0.360s | 0.409ms | 880.33x | 462.97x | no |
| local_jvp_scalar | fp32 | n8_B=512 | 0.228s | 0.186ms | 1223.79x | 0.399s | 0.946ms | 421.58x | 240.90x | no |
| local_jvp_scalar | fp32 | n8_B=2048 | 0.429s | 0.271ms | 1581.77x | 0.935s | 0.963ms | 971.02x | 445.65x | no |
| local_jvp_scalar | fp64 | n8_B=8 | 78.801ms | 0.134ms | 586.83x | 0.134s | 0.274ms | 487.32x | 287.31x | no |
| local_jvp_scalar | fp64 | n8_B=32 | 61.724ms | 0.141ms | 439.00x | 6.865ms | 0.398ms | 17.25x | 155.13x | no |
| local_jvp_scalar | fp64 | n8_B=128 | 0.210s | 0.257ms | 818.97x | 0.401s | 0.676ms | 592.40x | 311.18x | no |
| local_jvp_scalar | fp64 | n8_B=512 | 0.267s | 0.757ms | 352.38x | 0.498s | 1.618ms | 307.98x | 164.95x | no |
| local_jvp_scalar | fp64 | n8_B=2048 | 0.641s | 2.239ms | 286.27x | 1.306s | 4.075ms | 320.45x | 157.26x | no |
| solver | fp32 | n=6(N=36) | 46.034ms | 4.737ms | 9.72x | 0.103s | 4.750ms | 21.68x | 9.69x | no |
| solver | fp32 | n=8(N=64) | 27.678ms | 4.810ms | 5.75x | 97.959ms | 4.776ms | 20.51x | 5.80x | no |
| solver | fp32 | n=12(N=144) | 9.132ms | 4.720ms | 1.93x | 0.212s | 4.771ms | 44.49x | 1.91x | no |
| solver | fp32 | n=16(N=256) | 1.720s | 4.763ms | 361.15x | 1.655s | 4.750ms | 348.43x | 362.12x | no |
| solver | fp64 | n=6(N=36) | 2.336s | 0.177s | 13.21x | 2.799s | 0.165s | 16.97x | 14.17x | no |
| solver | fp64 | n=8(N=64) | 3.276s | 51.491ms | 63.62x | 2.849s | 0.164s | 17.32x | 19.92x | no |
| solver | fp64 | n=12(N=144) | 0.934s | 0.179s | 5.22x | — | 0.177s | — | 5.29x | no |
| solver | fp64 | n=16(N=256) | — | 0.179s | — | 13.219s | 0.169s | 78.01x | — | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：9 组，不合格 0 组
- 加速卡候选择优实测记录（共 60 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.131ms | 0.2s |  |
| local_jvp/fp32/n8_B=8/A1-opt-c | cuda_graph | OK | 0.161ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 0.375ms | 3.3s |  |
| local_jvp/fp32/n8_B=2048/A1-opt-c | cuda_graph | OK | 6.412ms | 0.0s |  |
| local_jvp/fp32/n8_B=8/A5 | torch.compile(static) | OK | 0.183ms | 0.4s |  |
| local_jvp/fp32/n8_B=8/A5 | cuda_graph | OK | 0.227ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A5 | torch.compile(static) | OK | 0.477ms | 4.4s |  |
| local_jvp/fp32/n8_B=2048/A5 | cuda_graph | OK | 10.129ms | 0.1s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | torch.compile(static) | OK | 0.399ms | 0.5s |  |
| local_jvp/fp32/n8_B=8/A5-Jrev | cuda_graph | OK | 2.710ms | 0.0s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | torch.compile(static) | OK | 0.109s | 60.0s |  |
| local_jvp/fp32/n8_B=2048/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=8/A1-opt-c | torch.compile(static) | OK | 0.140ms | 2.8s |  |
| local_jvp/fp64/n8_B=8/A1-opt-c | cuda_graph | OK | 0.229ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | torch.compile(static) | OK | 4.763ms | 0.2s |  |
| local_jvp/fp64/n8_B=2048/A1-opt-c | cuda_graph | OK | 13.107ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5 | torch.compile(static) | OK | 0.180ms | 0.4s |  |
| local_jvp/fp64/n8_B=8/A5 | cuda_graph | OK | 0.310ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A5 | torch.compile(static) | OK | 6.374ms | 0.4s |  |
| local_jvp/fp64/n8_B=2048/A5 | cuda_graph | OK | 21.087ms | 0.1s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | torch.compile(static) | OK | 2.943ms | 0.6s |  |
| local_jvp/fp64/n8_B=8/A5-Jrev | cuda_graph | OK | 5.711ms | 0.0s |  |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(static) | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=2048/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at " |
| local_jvp/fp64/n8_B=2048/A5-Jrev | torch.compile(dynamic) | OK | 0.558s | 261.1s |  |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | torch.compile(static) | OK | 0.116ms | 0.1s |  |
| local_jvp_scalar/fp32/n8_B=8/A0g-c | cuda_graph | OK | 92.8µs | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | torch.compile(static) | OK | 0.122ms | 1.1s |  |
| local_jvp_scalar/fp32/n8_B=2048/A0g-c | cuda_graph | OK | 2.995ms | 1.8s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.123ms | 0.1s |  |
| local_jvp_scalar/fp32/n8_B=8/A1g-opt-c | cuda_graph | OK | 99.4µs | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 0.268ms | 2.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A1g-opt-c | cuda_graph | OK | 3.465ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.686ms | 0.2s |  |
| local_jvp_scalar/fp32/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.179ms | 0.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.052ms | 3.0s |  |
| local_jvp_scalar/fp32/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 6.847ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | torch.compile(static) | OK | 0.120ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A0g-c | cuda_graph | OK | 0.144ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | torch.compile(static) | OK | 1.024ms | 3.5s |  |
| local_jvp_scalar/fp64/n8_B=2048/A0g-c | cuda_graph | OK | 6.264ms | 2.4s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | torch.compile(static) | OK | 0.123ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A1g-opt-c | cuda_graph | OK | 0.130ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | torch.compile(static) | OK | 2.546ms | 2.4s |  |
| local_jvp_scalar/fp64/n8_B=2048/A1g-opt-c | cuda_graph | OK | 7.209ms | 0.1s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.952ms | 0.2s |  |
| local_jvp_scalar/fp64/n8_B=8/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.272ms | 0.0s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | torch.compile(static)+autograd.grad | OK | 4.160ms | 3.4s |  |
| local_jvp_scalar/fp64/n8_B=2048/A5g-rev | cuda_graph(fwd+bwd) | OK | 14.483ms | 0.1s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 3 条）：
  - cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
  - cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `local_jvp cpu/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=8 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cpu/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cpu/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=128 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cpu/fp64 n8_B=512 A1-orig`: **TIMEOUT** — single probe 18.45s > max_single=15s
- `local_jvp cpu/fp64 n8_B=512 A4-Jrev`: **TIMEOUT** — full Jacobian vmap(jacrev) then matvec (matrix-form contrast)
- `local_jvp cpu/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=512 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cpu/fp64 n8_B=2048 A1-orig`: **TIMEOUT** — single probe 38.71s > max_single=15s
- `local_jvp cpu/fp64 n8_B=2048 A4-Jrev`: **OOM** — host RAM OOM guard: vmap(jacrev) B=2048 d_in=128 d_out=128 bare_jac=268.4MB
- `local_jvp cpu/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cpu/fp32 n8_B=2048 A4-Jrev`: **OOM** — host RAM OOM guard: vmap(jacrev) B=2048 d_in=128 d_out=128 bare_jac=134.2MB
- `local_jvp cuda/fp64 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp64 n8_B=2048 A4-Jrev`: **ERROR** — RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `local_jvp cuda/fp32 n8_B=2048 A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `local_jvp cuda/fp32 n8_B=2048 A4-Jrev`: **ERROR** — RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. 
- `solver cpu/fp32 n=6(N=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cpu/fp32 n=6(N=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=6(N=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=6(N=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=6(N=36) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=6(N=36) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cpu/fp32 n=8(N=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cpu/fp32 n=8(N=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=8(N=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=8(N=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=8(N=64) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=8(N=64) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cpu/fp64 n=12(N=144) A4`: **TIMEOUT** — single probe 16.68s > max_single=15s
- `solver cpu/fp32 n=12(N=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cpu/fp32 n=12(N=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=12(N=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp64 n=12(N=144) A3-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- `solver cuda/fp32 n=12(N=144) A1-orig`: **UNSUPPORTED** — ValueError: finite CPU FP64 positions (N,2) required
- （其余 8 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c17.py --out results/C17 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 8 32 128 512 2048
```

```text
TEST_RESULT:
  case: C17
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 356
  rows_ok: 296
  rows_negative: 48
  compile_failures: 3
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.817e-08
```
