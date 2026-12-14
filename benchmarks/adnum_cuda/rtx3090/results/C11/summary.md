# C11 — 1D ADER-DG Burgers Cauchy-Kowalewski Time-Jet & High-Order Solver (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorDG` @ `09d1cd250498`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：448（OK=358, 异常/负面=70）
- FP64 全方法相对解析参考最大误差：`4.961e-09`

## 摘要 / Abstract
本目录记录 `C11` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C11` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jet`：`size=B` 为独立空间 jet 点数 `(u, u_x, u_xx, u_xxx)`（标准正态采样，与 `benchmarks/adnum_c11.py` 一致）；原仓 `time_jet` 按设计强制 FP64，FP32 下调用 `A1-orig`/`A4-orig` 如实得到 `UNSUPPORTED`；`A1-opt` 为无主机同步的闭式三阶 CK 公式；`A4` 为批量嵌套 `jvp(jvp)`；`A2` 为沿 CK 向量场的两级中心差分（`first` 为二次式，内层无截断误差）；`local_jet_scalar` 使用代理目标 `J=0.5*||time_jet(z)||^2` 评正反向开销比；
- `solver`：`size=N*(p+1)` 为模态自由度数，档位覆盖 `benchmarks/adnum_c11.py` 全部 `p∈{2,3}×N∈{12,24,48}` 及 `P3_N=192`，统一固定 `final_time=0.05, cfl=0.18`（各方法步数完全一致）；
- 薄设备端适配器说明（`A1-opt`/`A2`/`A4`/`A5`）：原仓 `AderBurgers.step` 写死 `u.device.type=='cpu'` 且报错不含设备关键词，因此 CUDA 与 FP32 下 `A1-orig`/`A4-orig` 显式记 `UNSUPPORTED`；设备端适配器将预计算的 `jet_basis/weights/dphi/left/right/scale/tw` 搬移至目标设备，预计算定步长 `powers`，去除每步 `isfinite` 主机同步，执行与原仓完全一致的 einsum/Rusanov 更新；
- FP32 组单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_jet | cpu/fp32 | B=32 | 49.9µs | — | 90.6µs (A1-opt) | 0.577ms | 47.139ms | 1.489ms (A4) | — (—) | 16.44x | 16.44x | 31.7x | — |
| local_jet | cpu/fp32 | B=256 | 62.6µs | — | 99.0µs (A1-opt) | 0.637ms | 0.394s | 1.713ms (A4) | — (—) | 17.30x | 17.30x | 230.3x | — |
| local_jet | cpu/fp32 | B=1024 | 80.2µs | — | 0.114ms (A1-opt) | 0.799ms | 1.544s | 1.809ms (A4) | — (—) | 15.89x | 15.89x | 853.6x | — |
| local_jet | cpu/fp32 | B=4096 | 0.148ms | — | 0.163ms (A1-opt) | 2.990ms | 6.478s | 2.217ms (A4) | — (—) | 13.64x | 13.64x | 2922.8x | — |
| local_jet | cpu/fp32 | B=16384 | 0.245ms | — | 0.357ms (A1-opt) | 0.130s | 434.190s | 3.109ms (A4) | — (—) | 8.70x | 8.70x | 139670.9x | — |
| local_jet | cpu/fp32 | B=65536 | 91.222ms | — | 0.134s (A1-opt) | 0.782s | 137.311s | 6.460ms (A4) | — (—) | 0.05x | 0.05x | 21254.0x | — |
| local_jet | cpu/fp32 | B=262144 | 95.990ms | — | 0.148s (A1-opt) | 0.732s | 6480.917s | 0.617s (A4) | — (—) | 4.16x | 4.16x | 10503.9x | — |
| local_jet | cpu/fp64 | B=32 | 47.9µs | 0.112ms | 76.8µs (A1-opt) | 0.532ms | 45.320ms | 1.459ms (A4) | — (—) | 18.99x | 18.99x | 31.1x | — |
| local_jet | cpu/fp64 | B=256 | 60.0µs | 0.141ms | 93.1µs (A1-opt) | 0.614ms | 0.366s | 1.695ms (A4) | — (—) | 18.21x | 18.21x | 215.8x | — |
| local_jet | cpu/fp64 | B=1024 | 78.7µs | 0.166ms | 0.108ms (A1-opt) | 0.800ms | 1.477s | 1.810ms (A4) | — (—) | 16.82x | 16.82x | 816.1x | — |
| local_jet | cpu/fp64 | B=4096 | 0.156ms | 0.294ms | 0.168ms (A1-opt) | 1.661ms | 6.219s | 2.330ms (A4) | — (—) | 13.90x | 13.90x | 2668.5x | — |
| local_jet | cpu/fp64 | B=16384 | 0.328ms | 30.004ms | 0.550ms (A1-opt) | 0.130s | 289.952s | 4.135ms (A4) | — (—) | 7.52x | 7.52x | 70128.3x | — |
| local_jet | cpu/fp64 | B=65536 | 93.004ms | 0.175s | 1.617ms (A1-opt) | 0.759s | 1706.157s | 13.526ms (A4) | — (—) | 8.36x | 8.36x | 126137.8x | — |
| local_jet | cpu/fp64 | B=262144 | 3.033ms | 5.167ms | 4.207ms (A1-opt) | 0.700s | 7302.118s | 37.125ms (A4) | — (—) | 8.82x | 8.82x | 196687.4x | — |
| local_jet | cuda/fp32 | B=32 | 0.154ms | — | 89.8µs (A1-opt-c) | 1.301ms | 76.108ms | 2.370ms (A4) | 0.154ms (A5) | 1.72x | 0.68x | 32.1x | 15.35x |
| local_jet | cuda/fp32 | B=256 | 0.156ms | — | 88.9µs (A1-opt-c) | 1.318ms | 0.607s | 2.296ms (A4) | 0.148ms (A5) | 1.67x | 0.42x | 264.3x | 15.48x |
| local_jet | cuda/fp32 | B=1024 | 0.159ms | — | 95.3µs (A1-opt-c) | 1.346ms | 2.495s | 2.373ms (A4) | 0.158ms (A5) | 1.66x | 0.68x | 1051.2x | 15.04x |
| local_jet | cuda/fp32 | B=4096 | 0.160ms | — | 92.4µs (A1-opt-c) | 1.352ms | 10.060s | 2.431ms (A4) | 0.165ms (A5) | 1.78x | 0.51x | 4138.2x | 14.75x |
| local_jet | cuda/fp32 | B=16384 | 0.169ms | — | 90.4µs (A1-opt-c) | 1.341ms | 39.179s | 2.332ms (A4) | 0.152ms (A5) | 1.68x | 0.64x | 16798.0x | 15.36x |
| local_jet | cuda/fp32 | B=65536 | 0.160ms | — | 95.0µs (A1-opt-c) | 1.328ms | 156.215s | 2.310ms (A4) | 0.164ms (A5) | 1.73x | 0.67x | 67628.8x | 14.07x |
| local_jet | cuda/fp32 | B=262144 | 0.169ms | — | 90.8µs (A1-opt-c) | 1.352ms | 633.850s | 2.358ms (A4) | 0.165ms (A5) | 1.81x | 0.69x | 268759.0x | 14.33x |
| local_jet | cuda/fp64 | B=32 | 0.158ms | 0.340ms | 90.8µs (A1-opt-c) | 1.312ms | 75.278ms | 2.279ms (A4) | 0.156ms (A5) | 1.72x | 0.48x | 33.0x | 14.58x |
| local_jet | cuda/fp64 | B=256 | 0.157ms | 0.337ms | 89.6µs (A1-opt-c) | 1.317ms | 0.599s | 2.303ms (A4) | 0.150ms (A5) | 1.68x | 0.65x | 260.1x | 15.33x |
| local_jet | cuda/fp64 | B=1024 | 0.155ms | 0.338ms | 93.0µs (A1-opt-c) | 1.326ms | 2.380s | 2.335ms (A4) | 0.158ms (A5) | 1.70x | 0.69x | 1019.2x | 14.75x |
| local_jet | cuda/fp64 | B=4096 | 0.159ms | 0.340ms | 0.100ms (A1-opt-c) | 1.339ms | 9.775s | 2.320ms (A4) | 0.151ms (A5) | 1.50x | 0.63x | 4213.6x | 15.41x |
| local_jet | cuda/fp64 | B=16384 | 0.158ms | 0.336ms | 98.5µs (A1-opt-c) | 1.315ms | 39.122s | 2.338ms (A4) | 0.156ms (A5) | 1.59x | 0.67x | 16730.7x | 14.96x |
| local_jet | cuda/fp64 | B=65536 | 0.156ms | 0.349ms | 93.0µs (A1-opt-c) | 1.324ms | 155.395s | 2.634ms (A4) | 0.169ms (A5) | 1.81x | 0.73x | 59006.6x | 15.62x |
| local_jet | cuda/fp64 | B=262144 | 0.223ms | 0.451ms | 0.146ms (A1-opt-c) | 1.967ms | 616.997s | 2.392ms (A4) | 0.272ms (A5) | 1.87x | 0.78x | 257982.5x | 8.80x |
| local_jet_scalar | cpu/fp32 | B=32 | 0.118ms | — | — | — | — | 0.542ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=256 | 0.179ms | — | — | — | — | 0.746ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=1024 | 0.212ms | — | — | — | — | 0.672ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=4096 | 0.321ms | — | — | — | — | 0.894ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=16384 | 0.622ms | — | — | — | — | 1.926ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=65536 | 1.373ms | — | — | — | — | 6.562ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp32 | B=262144 | 2.378ms | — | — | — | — | 8.308ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=32 | 0.105ms | — | — | — | — | 0.508ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=256 | 0.168ms | — | — | — | — | 0.731ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=1024 | 0.196ms | — | — | — | — | 0.813ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=4096 | 0.318ms | — | — | — | — | 0.945ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=16384 | 13.026ms | — | — | — | — | 30.016ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=65536 | 1.999ms | — | — | — | — | 8.454ms (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cpu/fp64 | B=262144 | 4.633ms | — | — | — | — | 0.492s (A4g-rev) | — (—) | — | — | — | — |
| local_jet_scalar | cuda/fp32 | B=32 | 0.283ms | — | — | — | — | 1.123ms (A4g-rev) | 0.576ms (A5g-rev) | — | — | — | 1.95x |
| local_jet_scalar | cuda/fp32 | B=256 | 0.288ms | — | — | — | — | 2.304ms (A4g-rev) | 0.591ms (A5g-rev) | — | — | — | 3.90x |
| local_jet_scalar | cuda/fp32 | B=1024 | 0.289ms | — | — | — | — | 2.354ms (A4g-rev) | 0.884ms (A5g-rev) | — | — | — | 2.66x |
| local_jet_scalar | cuda/fp32 | B=4096 | 0.291ms | — | — | — | — | 2.339ms (A4g-rev) | 0.872ms (A5g-rev) | — | — | — | 2.68x |
| local_jet_scalar | cuda/fp32 | B=16384 | 0.289ms | — | — | — | — | 2.334ms (A4g-rev) | 0.570ms (A5g-rev) | — | — | — | 4.10x |
| local_jet_scalar | cuda/fp32 | B=65536 | 0.292ms | — | — | — | — | 1.413ms (A4g-rev) | 0.870ms (A5g-rev) | — | — | — | 1.62x |
| local_jet_scalar | cuda/fp32 | B=262144 | 0.304ms | — | — | — | — | 1.547ms (A4g-rev) | 0.557ms (A5g-rev) | — | — | — | 2.78x |
| local_jet_scalar | cuda/fp64 | B=32 | 0.284ms | — | — | — | — | 2.295ms (A4g-rev) | 0.731ms (A5g-rev) | — | — | — | 3.14x |
| local_jet_scalar | cuda/fp64 | B=256 | 0.288ms | — | — | — | — | 2.399ms (A4g-rev) | 0.540ms (A5g-rev) | — | — | — | 4.44x |
| local_jet_scalar | cuda/fp64 | B=1024 | 0.289ms | — | — | — | — | 2.341ms (A4g-rev) | 0.555ms (A5g-rev) | — | — | — | 4.22x |
| local_jet_scalar | cuda/fp64 | B=4096 | 0.295ms | — | — | — | — | 2.423ms (A4g-rev) | 0.897ms (A5g-rev) | — | — | — | 2.70x |
| local_jet_scalar | cuda/fp64 | B=16384 | 0.287ms | — | — | — | — | 1.235ms (A4g-rev) | 0.879ms (A5g-rev) | — | — | — | 1.41x |
| local_jet_scalar | cuda/fp64 | B=65536 | 0.306ms | — | — | — | — | 2.321ms (A4g-rev) | 0.863ms (A5g-rev) | — | — | — | 2.69x |
| local_jet_scalar | cuda/fp64 | B=262144 | 0.419ms | — | — | — | — | 1.235ms (A4g-rev) | 0.692ms (A5g-rev) | — | — | — | 1.79x |
| solver | cpu/fp32 | P2_N=12(dof=36,steps=17) | — | — | 9.659ms (A1-opt) | 28.873ms | — | 39.780ms (A4) | — (—) | 4.12x | 4.12x | — | — |
| solver | cpu/fp32 | P3_N=12(dof=48,steps=24) | — | — | 14.006ms (A1-opt) | 30.783ms | — | 56.165ms (A4) | — (—) | 4.01x | 4.01x | — | — |
| solver | cpu/fp32 | P2_N=24(dof=72,steps=34) | — | — | 19.704ms (A1-opt) | 44.588ms | — | 84.916ms (A4) | — (—) | 4.31x | 4.31x | — | — |
| solver | cpu/fp32 | P3_N=24(dof=96,steps=47) | — | — | 29.612ms (A1-opt) | 65.832ms | — | 0.120s (A4) | — (—) | 4.06x | 4.06x | — | — |
| solver | cpu/fp32 | P2_N=48(dof=144,steps=67) | — | — | 39.910ms (A1-opt) | 93.056ms | — | 0.169s (A4) | — (—) | 4.23x | 4.23x | — | — |
| solver | cpu/fp32 | P3_N=48(dof=192,steps=94) | — | — | 58.746ms (A1-opt) | 0.136s | — | 0.247s (A4) | — (—) | 4.20x | 4.20x | — | — |
| solver | cpu/fp32 | P3_N=192(dof=768,steps=374) | — | — | 0.261s (A1-opt) | 0.702s | — | 1.084s (A4) | — (—) | 4.16x | 4.16x | — | — |
| solver | cpu/fp64 | P2_N=12(dof=36,steps=17) | — | 13.047ms | 9.772ms (A1-opt) | 20.866ms | — | 39.951ms (A4) | — (—) | 4.09x | 4.09x | — | — |
| solver | cpu/fp64 | P3_N=12(dof=48,steps=24) | — | 21.054ms | 13.207ms (A1-opt) | 30.152ms | — | 58.324ms (A4) | — (—) | 4.42x | 4.42x | — | — |
| solver | cpu/fp64 | P2_N=24(dof=72,steps=34) | — | 30.982ms | 18.679ms (A1-opt) | 43.464ms | — | 84.072ms (A4) | — (—) | 4.50x | 4.50x | — | — |
| solver | cpu/fp64 | P3_N=24(dof=96,steps=47) | — | 42.268ms | 27.076ms (A1-opt) | 62.671ms | — | 0.119s (A4) | — (—) | 4.40x | 4.40x | — | — |
| solver | cpu/fp64 | P2_N=48(dof=144,steps=67) | — | 62.940ms | 39.354ms (A1-opt) | 93.569ms | — | 0.171s (A4) | — (—) | 4.34x | 4.34x | — | — |
| solver | cpu/fp64 | P3_N=48(dof=192,steps=94) | — | 84.128ms | 54.913ms (A1-opt) | 0.132s | — | 0.245s (A4) | — (—) | 4.47x | 4.47x | — | — |
| solver | cpu/fp64 | P3_N=192(dof=768,steps=374) | — | 0.369s | 0.268s (A1-opt) | 0.693s | — | 1.119s (A4) | — (—) | 4.17x | 4.17x | — | — |
| solver | cuda/fp32 | P2_N=12(dof=36,steps=17) | — | — | 14.725ms (A1-opt) | 32.776ms | — | 52.976ms (A4) | 5.931ms (A5) | 0.40x | 0.40x | — | 8.93x |
| solver | cuda/fp32 | P3_N=12(dof=48,steps=24) | — | — | 18.969ms (A1-opt) | 46.948ms | — | 72.784ms (A4) | 8.174ms (A5) | 0.43x | 0.43x | — | 8.90x |
| solver | cuda/fp32 | P2_N=24(dof=72,steps=34) | — | — | 27.239ms (A1-opt) | 67.469ms | — | 0.107s (A4) | 11.702ms (A5) | 0.43x | 0.43x | — | 9.16x |
| solver | cuda/fp32 | P3_N=24(dof=96,steps=47) | — | — | 38.473ms (A1-opt) | 90.683ms | — | 0.149s (A4) | 16.892ms (A5) | 0.44x | 0.44x | — | 8.80x |
| solver | cuda/fp32 | P2_N=48(dof=144,steps=67) | — | — | 53.314ms (A1-opt) | 0.131s | — | 0.210s (A4) | 22.782ms (A5) | 0.43x | 0.43x | — | 9.23x |
| solver | cuda/fp32 | P3_N=48(dof=192,steps=94) | — | — | 77.740ms (A1-opt) | 0.190s | — | 0.297s (A4) | 32.294ms (A5) | 0.42x | 0.42x | — | 9.21x |
| solver | cuda/fp32 | P3_N=192(dof=768,steps=374) | — | — | 0.303s (A1-opt) | 0.733s | — | 1.188s (A4) | 0.131s (A5) | 0.43x | 0.43x | — | 9.10x |
| solver | cuda/fp64 | P2_N=12(dof=36,steps=17) | — | — | 13.614ms (A1-opt) | 32.656ms | — | 52.785ms (A4) | 6.115ms (A5) | 0.45x | 0.45x | — | 8.63x |
| solver | cuda/fp64 | P3_N=12(dof=48,steps=24) | — | — | 19.277ms (A1-opt) | 46.357ms | — | 73.720ms (A4) | 8.329ms (A5) | 0.43x | 0.43x | — | 8.85x |
| solver | cuda/fp64 | P2_N=24(dof=72,steps=34) | — | — | 27.490ms (A1-opt) | 65.486ms | — | 0.104s (A4) | 11.943ms (A5) | 0.43x | 0.43x | — | 8.68x |
| solver | cuda/fp64 | P3_N=24(dof=96,steps=47) | — | — | 38.869ms (A1-opt) | 93.315ms | — | 0.152s (A4) | 17.105ms (A5) | 0.44x | 0.44x | — | 8.87x |
| solver | cuda/fp64 | P2_N=48(dof=144,steps=67) | — | — | 54.366ms (A1-opt) | 0.130s | — | 0.211s (A4) | 24.578ms (A5) | 0.45x | 0.45x | — | 8.57x |
| solver | cuda/fp64 | P3_N=48(dof=192,steps=94) | — | — | 80.223ms (A1-opt) | 0.189s | — | 0.291s (A4) | 35.463ms (A5) | 0.44x | 0.44x | — | 8.22x |
| solver | cuda/fp64 | P3_N=192(dof=768,steps=374) | — | — | 0.304s (A1-opt) | 0.731s | — | 1.158s (A4) | 0.134s (A5) | 0.44x | 0.44x | — | 8.64x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jet_scalar | cpu/fp32 | B=32 | 0.118ms | 0.542ms | 4.59x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=256 | 0.179ms | 0.746ms | 4.17x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=1024 | 0.212ms | 0.672ms | 3.17x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=4096 | 0.321ms | 0.894ms | 2.79x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=16384 | 0.622ms | 1.926ms | 3.10x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=65536 | 1.373ms | 6.562ms | 4.78x | — | — | — |
| local_jet_scalar | cpu/fp32 | B=262144 | 2.378ms | 8.308ms | 3.49x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=32 | 0.105ms | 0.508ms | 4.83x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=256 | 0.168ms | 0.731ms | 4.35x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=1024 | 0.196ms | 0.813ms | 4.16x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=4096 | 0.318ms | 0.945ms | 2.98x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=16384 | 13.026ms | 30.016ms | 2.30x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=65536 | 1.999ms | 8.454ms | 4.23x | — | — | — |
| local_jet_scalar | cpu/fp64 | B=262144 | 4.633ms | 0.492s | 106.19x | — | — | — |
| local_jet_scalar | cuda/fp32 | B=32 | 0.283ms | 1.123ms | 3.96x | — | 0.576ms | — |
| local_jet_scalar | cuda/fp32 | B=256 | 0.288ms | 2.304ms | 8.01x | — | 0.591ms | — |
| local_jet_scalar | cuda/fp32 | B=1024 | 0.289ms | 2.354ms | 8.13x | — | 0.884ms | — |
| local_jet_scalar | cuda/fp32 | B=4096 | 0.291ms | 2.339ms | 8.03x | — | 0.872ms | — |
| local_jet_scalar | cuda/fp32 | B=16384 | 0.289ms | 2.334ms | 8.07x | — | 0.570ms | — |
| local_jet_scalar | cuda/fp32 | B=65536 | 0.292ms | 1.413ms | 4.84x | — | 0.870ms | — |
| local_jet_scalar | cuda/fp32 | B=262144 | 0.304ms | 1.547ms | 5.08x | — | 0.557ms | — |
| local_jet_scalar | cuda/fp64 | B=32 | 0.284ms | 2.295ms | 8.08x | — | 0.731ms | — |
| local_jet_scalar | cuda/fp64 | B=256 | 0.288ms | 2.399ms | 8.34x | — | 0.540ms | — |
| local_jet_scalar | cuda/fp64 | B=1024 | 0.289ms | 2.341ms | 8.10x | — | 0.555ms | — |
| local_jet_scalar | cuda/fp64 | B=4096 | 0.295ms | 2.423ms | 8.21x | — | 0.897ms | — |
| local_jet_scalar | cuda/fp64 | B=16384 | 0.287ms | 1.235ms | 4.31x | — | 0.879ms | — |
| local_jet_scalar | cuda/fp64 | B=65536 | 0.306ms | 2.321ms | 7.58x | — | 0.863ms | — |
| local_jet_scalar | cuda/fp64 | B=262144 | 0.419ms | 1.235ms | 2.95x | — | 0.692ms | — |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_jet | fp32 | B=32 | 90.6µs | 89.8µs | 1.01x | 1.489ms | 0.154ms | 9.65x | 0.59x | YES(GPU更慢) |
| local_jet | fp32 | B=256 | 99.0µs | 88.9µs | 1.11x | 1.713ms | 0.148ms | 11.55x | 0.67x | YES(GPU更慢) |
| local_jet | fp32 | B=1024 | 0.114ms | 95.3µs | 1.19x | 1.809ms | 0.158ms | 11.46x | 0.72x | YES(GPU更慢) |
| local_jet | fp32 | B=4096 | 0.163ms | 92.4µs | 1.76x | 2.217ms | 0.165ms | 13.45x | 0.99x | YES(GPU更慢) |
| local_jet | fp32 | B=16384 | 0.357ms | 90.4µs | 3.96x | 3.109ms | 0.152ms | 20.47x | 2.35x | no |
| local_jet | fp32 | B=65536 | 0.134s | 95.0µs | 1409.75x | 6.460ms | 0.164ms | 39.35x | 816.22x | no |
| local_jet | fp32 | B=262144 | 0.148s | 90.8µs | 1631.74x | 0.617s | 0.165ms | 3749.53x | 900.28x | no |
| local_jet | fp64 | B=32 | 76.8µs | 90.8µs | 0.85x | 1.459ms | 0.156ms | 9.33x | 0.49x | YES(GPU更慢) |
| local_jet | fp64 | B=256 | 93.1µs | 89.6µs | 1.04x | 1.695ms | 0.150ms | 11.28x | 0.62x | YES(GPU更慢) |
| local_jet | fp64 | B=1024 | 0.108ms | 93.0µs | 1.16x | 1.810ms | 0.158ms | 11.43x | 0.68x | YES(GPU更慢) |
| local_jet | fp64 | B=4096 | 0.168ms | 0.100ms | 1.67x | 2.330ms | 0.151ms | 15.48x | 1.11x | no |
| local_jet | fp64 | B=16384 | 0.550ms | 98.5µs | 5.58x | 4.135ms | 0.156ms | 26.46x | 3.52x | no |
| local_jet | fp64 | B=65536 | 1.617ms | 93.0µs | 17.40x | 13.526ms | 0.169ms | 80.22x | 9.59x | no |
| local_jet | fp64 | B=262144 | 4.207ms | 0.146ms | 28.88x | 37.125ms | 0.272ms | 136.56x | 15.48x | no |
| local_jet_scalar | fp32 | B=32 | — | — | — | 0.542ms | 0.576ms | 0.94x | — | no |
| local_jet_scalar | fp32 | B=256 | — | — | — | 0.746ms | 0.591ms | 1.26x | — | no |
| local_jet_scalar | fp32 | B=1024 | — | — | — | 0.672ms | 0.884ms | 0.76x | — | no |
| local_jet_scalar | fp32 | B=4096 | — | — | — | 0.894ms | 0.872ms | 1.02x | — | no |
| local_jet_scalar | fp32 | B=16384 | — | — | — | 1.926ms | 0.570ms | 3.38x | — | no |
| local_jet_scalar | fp32 | B=65536 | — | — | — | 6.562ms | 0.870ms | 7.54x | — | no |
| local_jet_scalar | fp32 | B=262144 | — | — | — | 8.308ms | 0.557ms | 14.93x | — | no |
| local_jet_scalar | fp64 | B=32 | — | — | — | 0.508ms | 0.731ms | 0.70x | — | no |
| local_jet_scalar | fp64 | B=256 | — | — | — | 0.731ms | 0.540ms | 1.35x | — | no |
| local_jet_scalar | fp64 | B=1024 | — | — | — | 0.813ms | 0.555ms | 1.47x | — | no |
| local_jet_scalar | fp64 | B=4096 | — | — | — | 0.945ms | 0.897ms | 1.05x | — | no |
| local_jet_scalar | fp64 | B=16384 | — | — | — | 30.016ms | 0.879ms | 34.16x | — | no |
| local_jet_scalar | fp64 | B=65536 | — | — | — | 8.454ms | 0.863ms | 9.80x | — | no |
| local_jet_scalar | fp64 | B=262144 | — | — | — | 0.492s | 0.692ms | 711.21x | — | no |
| solver | fp32 | P2_N=12(dof=36,steps=17) | 9.659ms | 14.725ms | 0.66x | 39.780ms | 5.931ms | 6.71x | 1.63x | no |
| solver | fp32 | P3_N=12(dof=48,steps=24) | 14.006ms | 18.969ms | 0.74x | 56.165ms | 8.174ms | 6.87x | 1.71x | no |
| solver | fp32 | P2_N=24(dof=72,steps=34) | 19.704ms | 27.239ms | 0.72x | 84.916ms | 11.702ms | 7.26x | 1.68x | no |
| solver | fp32 | P3_N=24(dof=96,steps=47) | 29.612ms | 38.473ms | 0.77x | 0.120s | 16.892ms | 7.11x | 1.75x | no |
| solver | fp32 | P2_N=48(dof=144,steps=67) | 39.910ms | 53.314ms | 0.75x | 0.169s | 22.782ms | 7.42x | 1.75x | no |
| solver | fp32 | P3_N=48(dof=192,steps=94) | 58.746ms | 77.740ms | 0.76x | 0.247s | 32.294ms | 7.64x | 1.82x | no |
| solver | fp32 | P3_N=192(dof=768,steps=374) | 0.261s | 0.303s | 0.86x | 1.084s | 0.131s | 8.31x | 2.00x | no |
| solver | fp64 | P2_N=12(dof=36,steps=17) | 9.772ms | 13.614ms | 0.72x | 39.951ms | 6.115ms | 6.53x | 1.60x | no |
| solver | fp64 | P3_N=12(dof=48,steps=24) | 13.207ms | 19.277ms | 0.69x | 58.324ms | 8.329ms | 7.00x | 1.59x | no |
| solver | fp64 | P2_N=24(dof=72,steps=34) | 18.679ms | 27.490ms | 0.68x | 84.072ms | 11.943ms | 7.04x | 1.56x | no |
| solver | fp64 | P3_N=24(dof=96,steps=47) | 27.076ms | 38.869ms | 0.70x | 0.119s | 17.105ms | 6.96x | 1.58x | no |
| solver | fp64 | P2_N=48(dof=144,steps=67) | 39.354ms | 54.366ms | 0.72x | 0.171s | 24.578ms | 6.95x | 1.60x | no |
| solver | fp64 | P3_N=48(dof=192,steps=94) | 54.913ms | 80.223ms | 0.68x | 0.245s | 35.463ms | 6.92x | 1.55x | no |
| solver | fp64 | P3_N=192(dof=768,steps=374) | 0.268s | 0.304s | 0.88x | 1.119s | 0.134s | 8.35x | 2.00x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- `local_jet cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=32 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=32 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=256 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=256 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=1024 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=1024 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=4096 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=4096 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=16384 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=16384 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=65536 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=65536 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cpu/fp32 B=262144 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `local_jet cuda/fp32 B=262144 A4-orig`: **UNSUPPORTED** — ValueError: finite FP64 spatial jets required
- `solver cpu/fp32 P2_N=12(dof=36,steps=17) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cpu/fp32 P2_N=12(dof=36,steps=17) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=12(dof=36,steps=17) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=12(dof=36,steps=17) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=12(dof=36,steps=17) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=12(dof=36,steps=17) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cpu/fp32 P2_N=24(dof=72,steps=34) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cpu/fp32 P2_N=24(dof=72,steps=34) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=24(dof=72,steps=34) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp64 P2_N=24(dof=72,steps=34) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=24(dof=72,steps=34) A1-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- `solver cuda/fp32 P2_N=24(dof=72,steps=34) A4-orig`: **UNSUPPORTED** — repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step')
- （其余 30 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c11.py --out results/C11 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C11
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 448
  rows_ok: 358
  rows_negative: 70
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 4.961e-09
```
