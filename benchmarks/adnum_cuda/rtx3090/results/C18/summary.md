# C18 — Rankine BEM Added-Mass Shape Directional Derivative (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorBEM` @ `1f3e7cd75ddf`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：326（OK=294, 异常/负面=24）
- FP64 全方法相对解析参考最大误差：`2.671e-10`

## 摘要 / Abstract
本目录记录 `C18` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C18` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`（固定椭球网格 `s=0`，`20` 面元 / `12` 顶点，`quadrature_order=6`，size=`s0_B=` 方向批量，默认 4..1024）：`A1-orig` 逐方向调用原仓 `added_mass_directional(..., backend='analytic')`（含 `TriangleMesh` 校验、主机同步及两次独立 `linalg.solve`，且硬编码 FP64，故 FP32 诚实报 UNSUPPORTED）；`A1-opt` 为零主机同步全批量解析实现，对同一系统矩阵 `M = 0.5I - D` 仅做一次 `lu_factor` 并复用求解 `phi` 与 `dphi`；`A3/A4/A5` 为前向 `torch.func.jvp`；`A4-Jrev`/`A5-Jrev` 为通过 `jacrev` 求完整顶点形状梯度再与方向点乘。
- `local_jvp_scalar`：自然标量输出即附加质量 `m_00(V)` 自身，`A4g-rev`/`A5g-rev` 一次反向传播即得全部 `3V` 顶点形状梯度（原仓未提供手工全顶点解析梯度，故不设 `A1g-opt`）。
- `solver`（size=`s=` 网格细化档位，默认 `0, 1, 2`，对应 `20 / 80 / 320` 面元、`quadrature_order=6`）：对比 `A0`、`A1-orig`（原仓 `backend='analytic'`，FP64 可跑 CPU/CUDA，FP32 UNSUPPORTED）、`A1-opt`（LU 复用零同步）、`A1-opt-c`、`A2`（中心差分，FP64 `h=1e-5` / FP32 `h=2e-3`）、`A3-orig`（原仓 `backend='ad'`）、`A4`（无同步 `jvp`）、`A4-rev`（反向全顶点梯度点乘 `d`）与 `A5`。
- 已知边界：高阶 Gauss 求积与小规模 `20×20`~`320×320` 稠密 LU 求解在单网格 `s=0/1` 下 GPU 并发不足，批量 `local_jvp` 与 `s=2` 才逐步释放 GPU 并行度。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jvp | cpu/fp32 | s0_B=4 | 99.046ms | — | 25.714ms (A1-opt) | 12.806ms | 0.359s | 0.338s (A4) | — (—) | 13.14x | 13.14x | 1.1x | — |
| local_jvp | cpu/fp32 | s0_B=16 | 0.111s | — | 0.279s (A1-opt) | 0.233s | 1.525s | 0.329s (A4-Jrev) | — (—) | 1.18x | 1.18x | 4.6x | — |
| local_jvp | cpu/fp32 | s0_B=64 | 92.754ms | — | 0.374s (A1-opt) | 0.361s | 6.498s | 0.420s (A4-Jrev) | — (—) | 1.12x | 1.12x | 15.5x | — |
| local_jvp | cpu/fp32 | s0_B=256 | 0.360s | — | 0.785s (A1-opt) | 0.699s | 25.763s | 0.861s (A4) | — (—) | 1.10x | 1.10x | 29.9x | — |
| local_jvp | cpu/fp32 | s0_B=1024 | 0.579s | — | 1.449s (A1-opt) | 1.296s | 103.856s | 1.645s (A4) | — (—) | 1.14x | 1.14x | 63.1x | — |
| local_jvp | cpu/fp64 | s0_B=4 | 0.111s | 0.388s | 0.276s (A1-opt) | 0.202s | 0.371s | 0.311s (A4-Jrev) | — (—) | 1.13x | 1.13x | 1.2x | — |
| local_jvp | cpu/fp64 | s0_B=16 | 0.122s | 1.534s | 0.316s (A1-opt) | 0.234s | 1.588s | 0.312s (A4-Jrev) | — (—) | 0.99x | 0.99x | 5.1x | — |
| local_jvp | cpu/fp64 | s0_B=64 | 0.177s | 6.484s | 0.468s (A1-opt) | 0.350s | 6.354s | 0.518s (A4-Jrev) | — (—) | 1.11x | 1.11x | 12.3x | — |
| local_jvp | cpu/fp64 | s0_B=256 | 0.403s | — | 0.993s (A1-opt) | 0.867s | 27.640s | 1.076s (A4) | — (—) | 1.08x | 1.08x | 25.7x | — |
| local_jvp | cpu/fp64 | s0_B=1024 | 0.802s | — | 2.208s (A1-opt) | 1.776s | 104.981s | 2.237s (A4-Jrev) | — (—) | 1.01x | 1.01x | 46.9x | — |
| local_jvp | cuda/fp32 | s0_B=4 | 3.640ms | — | 0.804ms (A1-opt-c) | 2.931ms | 33.113ms | 9.393ms (A4) | 0.950ms (A5) | 1.18x | 0.34x | 3.5x | 9.88x |
| local_jvp | cuda/fp32 | s0_B=16 | 1.327ms | — | 0.820ms (A1-opt-c) | 3.000ms | 0.137s | 9.634ms (A4) | 0.978ms (A5) | 1.19x | 0.35x | 14.2x | 9.85x |
| local_jvp | cuda/fp32 | s0_B=64 | 1.372ms | — | 0.869ms (A1-opt-c) | 3.052ms | 0.534s | 9.619ms (A4) | 1.055ms (A5) | 1.21x | 0.37x | 55.6x | 9.12x |
| local_jvp | cuda/fp32 | s0_B=256 | 2.317ms | — | 1.271ms (A1-opt-c) | 3.984ms | 2.128s | 9.758ms (A4) | 1.335ms (A5) | 1.05x | 0.29x | 218.1x | 7.31x |
| local_jvp | cuda/fp32 | s0_B=1024 | 4.558ms | — | 2.043ms (A1-opt-c) | 9.522ms | 8.328s | 16.815ms (A4) | 2.045ms (A5) | 1.00x | 0.17x | 495.3x | 8.22x |
| local_jvp | cuda/fp64 | s0_B=4 | 1.364ms | 18.645ms | 1.126ms (A1-opt-c) | 3.182ms | 33.334ms | 7.546ms (A4-Jrev) | 0.968ms (A5) | 0.86x | 0.27x | 4.4x | 7.80x |
| local_jvp | cuda/fp64 | s0_B=16 | 1.401ms | 78.205ms | 1.123ms (A1-opt-c) | 3.083ms | 0.151s | 9.559ms (A4-Jrev) | 0.967ms (A5) | 0.86x | 0.34x | 15.8x | 9.89x |
| local_jvp | cuda/fp64 | s0_B=64 | 1.845ms | 0.299s | 1.520ms (A1-opt-c) | 3.585ms | 0.521s | 9.295ms (A4) | 1.440ms (A5) | 0.95x | 0.41x | 56.1x | 6.45x |
| local_jvp | cuda/fp64 | s0_B=256 | 4.823ms | 1.270s | 2.755ms (A1-opt-c) | 7.202ms | 2.249s | 12.567ms (A4) | 3.574ms (A5) | 1.30x | 0.45x | 179.0x | 3.52x |
| local_jvp | cuda/fp64 | s0_B=1024 | 10.814ms | 4.808s | 7.051ms (A1-opt-c) | 21.517ms | 8.506s | 29.817ms (A4-Jrev) | 10.356ms (A5) | 1.47x | 0.42x | 285.3x | 2.88x |
| local_jvp_scalar | cpu/fp32 | s0_B=4 | 0.110s | — | — | — | — | 0.298s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=16 | 0.112s | — | — | — | — | 0.327s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=64 | 0.165s | — | — | — | — | 0.480s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=256 | 0.345s | — | — | — | — | 0.974s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=1024 | 0.615s | — | — | — | — | 1.761s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=4 | 0.110s | — | — | — | — | 0.341s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=16 | 0.110s | — | — | — | — | 0.305s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=64 | 0.172s | — | — | — | — | 82.084ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=256 | 0.375s | — | — | — | — | 1.107s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=1024 | 0.810s | — | — | — | — | 2.294s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cuda/fp32 | s0_B=4 | 1.331ms | — | — | — | — | 9.582ms (A4g-rev) | 2.643ms (A5g-rev) | — | — | — | 3.63x |
| local_jvp_scalar | cuda/fp32 | s0_B=16 | 1.368ms | — | — | — | — | 6.382ms (A4g-rev) | 3.018ms (A5g-rev) | — | — | — | 2.11x |
| local_jvp_scalar | cuda/fp32 | s0_B=64 | 1.503ms | — | — | — | — | 9.601ms (A4g-rev) | 2.007ms (A5g-rev) | — | — | — | 4.78x |
| local_jvp_scalar | cuda/fp32 | s0_B=256 | 1.853ms | — | — | — | — | 5.563ms (A4g-rev) | 3.250ms (A5g-rev) | — | — | — | 1.71x |
| local_jvp_scalar | cuda/fp32 | s0_B=1024 | 4.657ms | — | — | — | — | 14.695ms (A4g-rev) | 2.898ms (A5g-rev) | — | — | — | 5.07x |
| local_jvp_scalar | cuda/fp64 | s0_B=4 | 1.375ms | — | — | — | — | 8.705ms (A4g-rev) | 2.093ms (A5g-rev) | — | — | — | 4.16x |
| local_jvp_scalar | cuda/fp64 | s0_B=16 | 1.425ms | — | — | — | — | 8.806ms (A4g-rev) | 3.063ms (A5g-rev) | — | — | — | 2.87x |
| local_jvp_scalar | cuda/fp64 | s0_B=64 | 1.608ms | — | — | — | — | 8.824ms (A4g-rev) | 3.016ms (A5g-rev) | — | — | — | 2.93x |
| local_jvp_scalar | cuda/fp64 | s0_B=256 | 3.359ms | — | — | — | — | 10.874ms (A4g-rev) | 5.563ms (A5g-rev) | — | — | — | 1.95x |
| local_jvp_scalar | cuda/fp64 | s0_B=1024 | 9.893ms | — | — | — | — | 28.103ms (A4g-rev) | 14.036ms (A5g-rev) | — | — | — | 2.00x |
| solver | cpu/fp32 | s=0(P=20,V=12) | 36.007ms | — | 98.322ms (A1-opt) | 74.963ms | — | 93.415ms (A4) | — (—) | 0.95x | 0.95x | — | — |
| solver | cpu/fp32 | s=1(P=80,V=42) | 0.273s | — | 0.764s (A1-opt) | 0.554s | — | 0.772s (A4-rev) | — (—) | 1.01x | 1.01x | — | — |
| solver | cpu/fp32 | s=2(P=320,V=162) | 0.962s | — | 2.555s (A1-opt) | 2.100s | — | 3.148s (A4) | — (—) | 1.23x | 1.23x | — | — |
| solver | cpu/fp64 | s=0(P=20,V=12) | 37.015ms | 98.960ms | 99.612ms (A1-opt) | 79.370ms | 0.110s | 0.107s (A4) | — (—) | 1.07x | 1.07x | 1.0x | — |
| solver | cpu/fp64 | s=1(P=80,V=42) | 0.278s | 1.232s | 14.754ms (A1-opt) | 11.738ms | 34.926ms | 0.808s (A4-rev) | — (—) | 54.75x | 54.75x | 0.0x | — |
| solver | cpu/fp64 | s=2(P=320,V=162) | 1.037s | 5.105s | 2.656s (A1-opt) | 2.063s | 5.913s | 2.933s (A4-rev) | — (—) | 1.10x | 1.10x | 2.0x | — |
| solver | cuda/fp32 | s=0(P=20,V=12) | 1.317ms | — | 0.887ms (A1-opt-c) | 2.675ms | — | 8.145ms (A4) | 0.927ms (A5) | 1.05x | 0.34x | — | 8.78x |
| solver | cuda/fp32 | s=1(P=80,V=42) | 1.686ms | — | 0.983ms (A1-opt-c) | 3.451ms | — | 11.112ms (A4) | 1.086ms (A5) | 1.11x | 0.29x | — | 10.23x |
| solver | cuda/fp32 | s=2(P=320,V=162) | 3.306ms | — | 1.546ms (A1-opt-c) | 6.676ms | — | 18.576ms (A4) | 1.647ms (A5) | 1.07x | 0.24x | — | 11.28x |
| solver | cuda/fp64 | s=0(P=20,V=12) | 1.429ms | 4.496ms | 0.933ms (A1-opt-c) | 2.730ms | 12.452ms | 8.594ms (A4) | 0.970ms (A5) | 1.04x | 0.33x | 1.4x | 8.86x |
| solver | cuda/fp64 | s=1(P=80,V=42) | 1.761ms | 6.801ms | 1.003ms (A1-opt-c) | 3.633ms | 20.604ms | 10.909ms (A4) | 1.138ms (A5) | 1.13x | 0.31x | 1.9x | 9.59x |
| solver | cuda/fp64 | s=2(P=320,V=162) | 6.306ms | 21.574ms | 2.968ms (A1-opt-c) | 10.671ms | 64.308ms | 19.798ms (A4) | 4.798ms (A5) | 1.62x | 0.47x | 3.2x | 4.13x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | s0_B=4 | 0.110s | 0.298s | 2.71x | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=16 | 0.112s | 0.327s | 2.92x | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=64 | 0.165s | 0.480s | 2.90x | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=256 | 0.345s | 0.974s | 2.83x | — | — | — |
| local_jvp_scalar | cpu/fp32 | s0_B=1024 | 0.615s | 1.761s | 2.86x | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=4 | 0.110s | 0.341s | 3.10x | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=16 | 0.110s | 0.305s | 2.77x | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=64 | 0.172s | 82.084ms | 0.48x | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=256 | 0.375s | 1.107s | 2.95x | — | — | — |
| local_jvp_scalar | cpu/fp64 | s0_B=1024 | 0.810s | 2.294s | 2.83x | — | — | — |
| local_jvp_scalar | cuda/fp32 | s0_B=4 | 1.331ms | 9.582ms | 7.20x | 0.541ms | 2.643ms | 4.89x |
| local_jvp_scalar | cuda/fp32 | s0_B=16 | 1.368ms | 6.382ms | 4.66x | 0.562ms | 3.018ms | 5.37x |
| local_jvp_scalar | cuda/fp32 | s0_B=64 | 1.503ms | 9.601ms | 6.39x | 0.562ms | 2.007ms | 3.57x |
| local_jvp_scalar | cuda/fp32 | s0_B=256 | 1.853ms | 5.563ms | 3.00x | 0.565ms | 3.250ms | 5.75x |
| local_jvp_scalar | cuda/fp32 | s0_B=1024 | 4.657ms | 14.695ms | 3.16x | 0.966ms | 2.898ms | 3.00x |
| local_jvp_scalar | cuda/fp64 | s0_B=4 | 1.375ms | 8.705ms | 6.33x | 0.544ms | 2.093ms | 3.85x |
| local_jvp_scalar | cuda/fp64 | s0_B=16 | 1.425ms | 8.806ms | 6.18x | 0.536ms | 3.063ms | 5.72x |
| local_jvp_scalar | cuda/fp64 | s0_B=64 | 1.608ms | 8.824ms | 5.49x | 0.729ms | 3.016ms | 4.14x |
| local_jvp_scalar | cuda/fp64 | s0_B=256 | 3.359ms | 10.874ms | 3.24x | 1.652ms | 5.563ms | 3.37x |
| local_jvp_scalar | cuda/fp64 | s0_B=1024 | 9.893ms | 28.103ms | 2.84x | 5.276ms | 14.036ms | 2.66x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_jvp | fp32 | s0_B=4 | 25.714ms | 0.804ms | 31.97x | 0.338s | 0.950ms | 355.52x | 27.06x | no |
| local_jvp | fp32 | s0_B=16 | 0.279s | 0.820ms | 340.54x | 0.329s | 0.978ms | 336.38x | 285.51x | no |
| local_jvp | fp32 | s0_B=64 | 0.374s | 0.869ms | 430.37x | 0.420s | 1.055ms | 397.80x | 354.44x | no |
| local_jvp | fp32 | s0_B=256 | 0.785s | 1.271ms | 617.63x | 0.861s | 1.335ms | 644.95x | 588.05x | no |
| local_jvp | fp32 | s0_B=1024 | 1.449s | 2.043ms | 709.28x | 1.645s | 2.045ms | 804.41x | 708.64x | no |
| local_jvp | fp64 | s0_B=4 | 0.276s | 1.126ms | 245.09x | 0.311s | 0.968ms | 320.87x | 285.21x | no |
| local_jvp | fp64 | s0_B=16 | 0.316s | 1.123ms | 281.36x | 0.312s | 0.967ms | 322.62x | 326.84x | no |
| local_jvp | fp64 | s0_B=64 | 0.468s | 1.520ms | 308.09x | 0.518s | 1.440ms | 359.40x | 325.02x | no |
| local_jvp | fp64 | s0_B=256 | 0.993s | 2.755ms | 360.24x | 1.076s | 3.574ms | 300.93x | 277.70x | no |
| local_jvp | fp64 | s0_B=1024 | 2.208s | 7.051ms | 313.21x | 2.237s | 10.356ms | 216.02x | 213.26x | no |
| local_jvp_scalar | fp32 | s0_B=4 | — | — | — | 0.298s | 2.643ms | 112.68x | — | no |
| local_jvp_scalar | fp32 | s0_B=16 | — | — | — | 0.327s | 3.018ms | 108.42x | — | no |
| local_jvp_scalar | fp32 | s0_B=64 | — | — | — | 0.480s | 2.007ms | 239.12x | — | no |
| local_jvp_scalar | fp32 | s0_B=256 | — | — | — | 0.974s | 3.250ms | 299.84x | — | no |
| local_jvp_scalar | fp32 | s0_B=1024 | — | — | — | 1.761s | 2.898ms | 607.60x | — | no |
| local_jvp_scalar | fp64 | s0_B=4 | — | — | — | 0.341s | 2.093ms | 163.16x | — | no |
| local_jvp_scalar | fp64 | s0_B=16 | — | — | — | 0.305s | 3.063ms | 99.64x | — | no |
| local_jvp_scalar | fp64 | s0_B=64 | — | — | — | 82.084ms | 3.016ms | 27.22x | — | no |
| local_jvp_scalar | fp64 | s0_B=256 | — | — | — | 1.107s | 5.563ms | 198.95x | — | no |
| local_jvp_scalar | fp64 | s0_B=1024 | — | — | — | 2.294s | 14.036ms | 163.42x | — | no |
| solver | fp32 | s=0(P=20,V=12) | 98.322ms | 0.887ms | 110.87x | 93.415ms | 0.927ms | 100.73x | 106.02x | no |
| solver | fp32 | s=1(P=80,V=42) | 0.764s | 0.983ms | 777.38x | 0.772s | 1.086ms | 710.97x | 703.26x | no |
| solver | fp32 | s=2(P=320,V=162) | 2.555s | 1.546ms | 1652.59x | 3.148s | 1.647ms | 1911.31x | 1551.46x | no |
| solver | fp64 | s=0(P=20,V=12) | 99.612ms | 0.933ms | 106.76x | 0.107s | 0.970ms | 109.83x | 102.72x | no |
| solver | fp64 | s=1(P=80,V=42) | 14.754ms | 1.003ms | 14.71x | 0.808s | 1.138ms | 710.12x | 12.97x | no |
| solver | fp64 | s=2(P=320,V=162) | 2.656s | 2.968ms | 894.84x | 2.933s | 4.798ms | 611.28x | 553.51x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：8 组，不合格 0 组
- 加速卡候选择优实测记录（共 50 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/s0_B=4/A1-opt-c | torch.compile(static) | OK | 0.786ms | 0.4s |  |
| local_jvp/fp32/s0_B=4/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A1-opt-c | torch.compile(static) | OK | 1.963ms | 0.4s |  |
| local_jvp/fp32/s0_B=1024/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=4/A5 | torch.compile(static) | OK | 0.930ms | 0.6s |  |
| local_jvp/fp32/s0_B=4/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A5 | torch.compile(static) | OK | 2.092ms | 0.6s |  |
| local_jvp/fp32/s0_B=1024/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=4/A5-Jrev | torch.compile(static) | OK | 1.125ms | 0.8s |  |
| local_jvp/fp32/s0_B=4/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp32/s0_B=1024/A5-Jrev | torch.compile(static) | OK | 2.586ms | 0.7s |  |
| local_jvp/fp32/s0_B=1024/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A1-opt-c | torch.compile(static) | OK | 1.624ms | 7.0s |  |
| local_jvp/fp64/s0_B=4/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A1-opt-c | torch.compile(static) | OK | 7.045ms | 0.4s |  |
| local_jvp/fp64/s0_B=1024/A1-opt-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A5 | torch.compile(static) | OK | 0.944ms | 0.6s |  |
| local_jvp/fp64/s0_B=4/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A5 | torch.compile(static) | OK | 10.089ms | 0.6s |  |
| local_jvp/fp64/s0_B=1024/A5 | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=4/A5-Jrev | torch.compile(static) | OK | 1.120ms | 1.1s |  |
| local_jvp/fp64/s0_B=4/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp/fp64/s0_B=1024/A5-Jrev | torch.compile(static) | OK | 15.917ms | 0.8s |  |
| local_jvp/fp64/s0_B=1024/A5-Jrev | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=4/A0g-c | torch.compile(static) | OK | 0.506ms | 0.2s |  |
| local_jvp_scalar/fp32/s0_B=4/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=1024/A0g-c | torch.compile(static) | OK | 0.954ms | 0.2s |  |
| local_jvp_scalar/fp32/s0_B=1024/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=4/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.523ms | 0.3s |  |
| local_jvp_scalar/fp32/s0_B=4/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp32/s0_B=1024/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.943ms | 0.4s |  |
| local_jvp_scalar/fp32/s0_B=1024/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=4/A0g-c | torch.compile(static) | OK | 0.515ms | 0.2s |  |
| local_jvp_scalar/fp64/s0_B=4/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=1024/A0g-c | torch.compile(static) | OK | 5.189ms | 0.2s |  |
| local_jvp_scalar/fp64/s0_B=1024/A0g-c | cuda_graph | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=4/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.792ms | 0.4s |  |
| local_jvp_scalar/fp64/s0_B=4/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless th |
| local_jvp_scalar/fp64/s0_B=1024/A5g-rev | torch.compile(static)+autograd.grad | OK | 14.201ms | 0.4s |  |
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
- `local_jvp cpu/fp32 s0_B=4 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=4 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cpu/fp32 s0_B=16 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=16 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cpu/fp32 s0_B=64 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=64 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cpu/fp64 s0_B=256 A1-orig`: **TIMEOUT** — single probe 24.11s > max_single=15s
- `local_jvp cpu/fp32 s0_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=256 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cpu/fp64 s0_B=1024 A1-orig`: **TIMEOUT** — single probe 71.40s > max_single=15s
- `local_jvp cpu/fp32 s0_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `local_jvp cuda/fp32 s0_B=1024 A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=0(P=20,V=12) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=0(P=20,V=12) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=0(P=20,V=12) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=0(P=20,V=12) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=1(P=80,V=42) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=1(P=80,V=42) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=1(P=80,V=42) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=1(P=80,V=42) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=2(P=320,V=162) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cpu/fp32 s=2(P=320,V=162) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=2(P=320,V=162) A1-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only
- `solver cuda/fp32 s=2(P=320,V=162) A3-orig`: **UNSUPPORTED** — ValueError: repo added_mass_directional hardcodes FP64 only

## 4. 一键复现命令
```bash
python scripts/run_c18.py --out results/C18 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 4 16 64 256 1024
```

```text
TEST_RESULT:
  case: C18
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 326
  rows_ok: 294
  rows_negative: 24
  compile_failures: 50
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 2.671e-10
```
