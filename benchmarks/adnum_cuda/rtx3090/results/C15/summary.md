# C15 — Bond-Break Event Sensitivity & Implicit Event-Time Differentiation (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorDEM` @ `aaab03322b07`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE` | 总记录数：558（OK=454, 异常/负面=72）
- FP64 全方法相对解析参考最大误差：`5.537e-09`

## 摘要 / Abstract
本目录记录 `C15` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C15` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_op`（size=`B=` 键参数批量，默认 32..524288）：沿用 `examples/adnum_c15.py` `BondEventModel(m=0.5, L0=1.0, T=0.45)` 与 seed=42，奇偶样本分别位于断裂分支 (`ratio∈[0.25,0.70]`) 与未断分支 (`ratio∈[1.25,1.70]`)，远离 grazing 奇点。
- `A0`：无主机同步的闭式事件流 `(x(T), v(T), E_rel, tau)`；`A1-orig`：原仓 `BondEventModel.jacobian(..., backend='analytic')`（硬性限制 CPU FP64，CUDA/FP32 诚实报 UNSUPPORTED）；`A1-opt`：去 `_check`/去 grazing 同步的设备无关解析 4×3 雅可比；`A3-orig`：原仓 `backend='ad'`（CPU FP64 only）；`A4-rev/fwd`：`vmap(jacrev/jacfwd)`；`A5`：CUDA `torch.compile` 候选自动择优。
- `local_op_scalar`：自然标量终态位移 `x(T)`（显式依赖断裂事件时间 `tau`）及其直接解析梯度 `A1g-opt`，与 `A4g-rev`/`A5g-rev` 对比正反向开销比。
- `solver`（size=`B=` 批量，默认 64..16384）：完整事件驱动求解器，通过 8 步 Newton 数值求根解事件方程 `(v/w)sin(w*tau)-L0*eps=0`（不依赖 `asin` 闭式公式，在 `[0.25,0.70]` 上二次收敛至 FP64 机器精度），对比 `A1-opt`（Newton 求根 + 隐函数定理 IFT 解析灵敏度）、`A2`（中心差分穿求根器）、`A4-rev/fwd` 与 `A5`（AD 穿透展开 Newton 迭代），以原仓 `A1-orig` CPU FP64 为参考。
- 负对照实测（B=256 CPU FP64，与 `examples/adnum_c15.py` 一致）：冻结事件时间 `backend='frozen'` 雅可比相对误差 `1.000e+00`（漏掉事件时间灵敏度即 O(1) 错解）；半隐式 Euler 离散采样 `sampled` 随步数 16/64/256/1024 相对误差 `16:5.59e-02, 64:1.42e-02, 256:3.55e-03, 1024:8.89e-04`。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| local_op | cpu/fp32 | B=32 | 0.230ms | — | 0.492ms (A1-opt) | 1.808ms | 45.867ms | 1.989ms (A4-rev) | — (—) | 4.04x | 4.04x | 23.1x | — |
| local_op | cpu/fp32 | B=256 | 30.000ms | — | 35.998ms (A1-opt) | 0.199s | 0.380s | 43.067ms (A4-rev) | — (—) | 1.20x | 1.20x | 8.8x | — |
| local_op | cpu/fp32 | B=1024 | 29.985ms | — | 38.925ms (A1-opt) | 0.185s | 1.543s | 45.114ms (A4-rev) | — (—) | 1.16x | 1.16x | 34.2x | — |
| local_op | cpu/fp32 | B=4096 | 34.008ms | — | 46.012ms (A1-opt) | 0.168s | 6.205s | 48.019ms (A4-rev) | — (—) | 1.04x | 1.04x | 129.2x | — |
| local_op | cpu/fp32 | B=16384 | 31.721ms | — | 0.125s (A1-opt) | 0.270s | 24.532s | 12.429ms (A4-fwd) | — (—) | 0.10x | 0.10x | 1973.8x | — |
| local_op | cpu/fp32 | B=65536 | 0.257s | — | 0.640s (A1-opt) | 1.625s | 98.652s | 0.659s (A4-rev) | — (—) | 1.03x | 1.03x | 149.7x | — |
| local_op | cpu/fp32 | B=262144 | 0.230s | — | 0.627s (A1-opt) | 1.603s | 402.954s | 0.783s (A4-rev) | — (—) | 1.25x | 1.25x | 514.7x | — |
| local_op | cpu/fp64 | B=32 | 0.205ms | 0.877ms | 0.535ms (A1-opt) | 1.695ms | 44.837ms | 2.371ms (A4-rev) | — (—) | 4.43x | 4.43x | 18.9x | — |
| local_op | cpu/fp64 | B=256 | 33.959ms | 53.116ms | 39.878ms (A1-opt) | 0.190s | 0.385s | 42.064ms (A4-rev) | — (—) | 1.05x | 1.05x | 9.1x | — |
| local_op | cpu/fp64 | B=1024 | 31.037ms | 47.926ms | 40.930ms (A1-opt) | 0.200s | 1.598s | 42.048ms (A4-rev) | — (—) | 1.03x | 1.03x | 38.0x | — |
| local_op | cpu/fp64 | B=4096 | 29.914ms | 80.971ms | 44.000ms (A1-opt) | 0.225s | 5.971s | 52.697ms (A4-rev) | — (—) | 1.20x | 1.20x | 113.3x | — |
| local_op | cpu/fp64 | B=16384 | 39.318ms | 0.246s | 4.115ms (A1-opt) | 9.126ms | 23.774s | 0.350s (A4-rev) | — (—) | 85.13x | 85.13x | 67.9x | — |
| local_op | cpu/fp64 | B=65536 | 0.235s | 0.891s | 0.648s (A1-opt) | 1.640s | 95.618s | 0.642s (A4-rev) | — (—) | 0.99x | 0.99x | 149.0x | — |
| local_op | cpu/fp64 | B=262144 | 0.229s | 0.809s | 0.634s (A1-opt) | 1.773s | 397.101s | 0.687s (A4-fwd) | — (—) | 1.08x | 1.08x | 578.0x | — |
| local_op | cuda/fp32 | B=32 | 0.449ms | — | 0.126ms (A1-opt-c) | 3.111ms | 0.192s | 6.179ms (A4-rev) | 0.149ms (A5) | 1.19x | 0.15x | 31.1x | 41.37x |
| local_op | cuda/fp32 | B=256 | 0.437ms | — | 0.132ms (A1-opt-c) | 3.112ms | 1.169s | 6.017ms (A4-rev) | 0.166ms (A5) | 1.26x | 0.16x | 194.3x | 36.24x |
| local_op | cuda/fp32 | B=1024 | 0.432ms | — | 0.131ms (A1-opt-c) | 3.048ms | 5.949s | 3.300ms (A4-rev) | 0.165ms (A5) | 1.26x | 0.16x | 1802.9x | 20.05x |
| local_op | cuda/fp32 | B=4096 | 0.434ms | — | 0.133ms (A1-opt-c) | 3.079ms | 19.435s | 5.989ms (A4-fwd) | 0.170ms (A5) | 1.28x | 0.17x | 3245.1x | 35.22x |
| local_op | cuda/fp32 | B=16384 | 0.439ms | — | 0.149ms (A1-opt-c) | 3.064ms | 62.327s | 5.985ms (A4-rev) | 0.196ms (A5) | 1.32x | 0.19x | 10414.0x | 30.48x |
| local_op | cuda/fp32 | B=65536 | 0.468ms | — | 0.171ms (A1-opt-c) | 3.175ms | 265.409s | 3.379ms (A4-rev) | 0.207ms (A5) | 1.21x | 0.20x | 78547.8x | 16.32x |
| local_op | cuda/fp32 | B=262144 | 0.442ms | — | 0.210ms (A1-opt-c) | 3.157ms | 1317.536s | 5.649ms (A4-rev) | 0.239ms (A5) | 1.14x | 0.22x | 233213.6x | 23.61x |
| local_op | cuda/fp64 | B=32 | 0.760ms | — | 0.136ms (A1-opt-c) | 3.098ms | 0.180s | 5.361ms (A4-fwd) | 0.169ms (A5) | 1.24x | 0.17x | 33.6x | 31.71x |
| local_op | cuda/fp64 | B=256 | 0.434ms | — | 0.181ms (A1-opt-c) | 3.162ms | 1.340s | 5.682ms (A4-fwd) | 0.198ms (A5) | 1.10x | 0.20x | 235.8x | 28.63x |
| local_op | cuda/fp64 | B=1024 | 0.438ms | — | 0.166ms (A1-opt-c) | 3.084ms | 3.352s | 5.427ms (A4-fwd) | 0.198ms (A5) | 1.19x | 0.19x | 617.7x | 27.42x |
| local_op | cuda/fp64 | B=4096 | 0.462ms | — | 0.183ms (A1-opt-c) | 3.091ms | 12.731s | 3.897ms (A4-rev) | 0.195ms (A5) | 1.07x | 0.19x | 3267.3x | 19.96x |
| local_op | cuda/fp64 | B=16384 | 0.435ms | — | 0.227ms (A1-opt-c) | 3.080ms | 54.973s | 5.202ms (A4-fwd) | 0.282ms (A5) | 1.24x | 0.27x | 10567.7x | 18.44x |
| local_op | cuda/fp64 | B=65536 | 0.585ms | — | 0.358ms (A1-opt-c) | 3.161ms | 461.366s | 3.423ms (A4-rev) | 0.593ms (A5) | 1.66x | 0.57x | 134789.3x | 5.77x |
| local_op | cuda/fp64 | B=262144 | 0.466ms | — | 1.280ms (A1-opt-c) | 3.529ms | 916.991s | 5.209ms (A4-fwd) | 1.879ms (A5) | 1.47x | 1.37x | 176030.4x | 2.77x |
| local_op_scalar | cpu/fp32 | B=32 | 0.185ms | — | 0.470ms (A1g-opt) | — | — | 0.590ms (A4g-rev) | — (—) | 1.26x | 1.26x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 33.002ms | — | 37.053ms (A1g-opt) | — | — | 42.974ms (A4g-rev) | — (—) | 1.16x | 1.16x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 27.509ms | — | 37.522ms (A1g-opt) | — | — | 49.710ms (A4g-rev) | — (—) | 1.32x | 1.32x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 29.005ms | — | 35.997ms (A1g-opt) | — | — | 44.024ms (A4g-rev) | — (—) | 1.22x | 1.22x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 35.927ms | — | 48.238ms (A1g-opt) | — | — | 45.978ms (A4g-rev) | — (—) | 0.95x | 0.95x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.168s | — | 0.453s (A1g-opt) | — | — | 0.545s (A4g-rev) | — (—) | 1.20x | 1.20x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.179s | — | 0.479s (A1g-opt) | — | — | 0.576s (A4g-rev) | — (—) | 1.20x | 1.20x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.165ms | — | 0.405ms (A1g-opt) | — | — | 0.730ms (A4g-rev) | — (—) | 1.80x | 1.80x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 31.935ms | — | 36.060ms (A1g-opt) | — | — | 47.932ms (A4g-rev) | — (—) | 1.33x | 1.33x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 33.057ms | — | 38.991ms (A1g-opt) | — | — | 44.230ms (A4g-rev) | — (—) | 1.13x | 1.13x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 33.048ms | — | 39.966ms (A1g-opt) | — | — | 48.953ms (A4g-rev) | — (—) | 1.22x | 1.22x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 31.732ms | — | 48.349ms (A1g-opt) | — | — | 44.028ms (A4g-rev) | — (—) | 0.91x | 0.91x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.191s | — | 0.425s (A1g-opt) | — | — | 0.543s (A4g-rev) | — (—) | 1.28x | 1.28x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.183s | — | 0.476s (A1g-opt) | — | — | 0.568s (A4g-rev) | — (—) | 1.19x | 1.19x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.353ms | — | 0.106ms (A1g-opt-c) | — | — | 2.600ms (A4g-rev) | 0.126ms (A5g-rev) | 1.18x | 0.16x | — | 20.68x |
| local_op_scalar | cuda/fp32 | B=256 | 0.359ms | — | 0.115ms (A1g-opt-c) | — | — | 2.038ms (A4g-rev) | 0.136ms (A5g-rev) | 1.19x | 0.17x | — | 14.97x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.361ms | — | 0.112ms (A1g-opt-c) | — | — | 2.604ms (A4g-rev) | 0.135ms (A5g-rev) | 1.20x | 0.16x | — | 19.29x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.358ms | — | 0.112ms (A1g-opt-c) | — | — | 1.632ms (A4g-rev) | 0.135ms (A5g-rev) | 1.20x | 0.16x | — | 12.09x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.364ms | — | 0.129ms (A1g-opt-c) | — | — | 1.649ms (A4g-rev) | 0.140ms (A5g-rev) | 1.09x | 0.17x | — | 11.77x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.364ms | — | 0.129ms (A1g-opt-c) | — | — | 3.053ms (A4g-rev) | 0.166ms (A5g-rev) | 1.29x | 0.15x | — | 18.39x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.377ms | — | 0.137ms (A1g-opt-c) | — | — | 1.304ms (A4g-rev) | 0.324ms (A5g-rev) | 2.36x | 0.38x | — | 4.02x |
| local_op_scalar | cuda/fp64 | B=32 | 0.399ms | — | 0.123ms (A1g-opt-c) | — | — | 2.719ms (A4g-rev) | 0.145ms (A5g-rev) | 1.17x | 0.18x | — | 18.81x |
| local_op_scalar | cuda/fp64 | B=256 | 0.360ms | — | 0.123ms (A1g-opt-c) | — | — | 2.692ms (A4g-rev) | 0.173ms (A5g-rev) | 1.41x | 0.21x | — | 15.55x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.357ms | — | 0.126ms (A1g-opt-c) | — | — | 1.510ms (A4g-rev) | 0.222ms (A5g-rev) | 1.76x | 0.27x | — | 6.79x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.477ms | — | 0.124ms (A1g-opt-c) | — | — | 1.701ms (A4g-rev) | 0.226ms (A5g-rev) | 1.82x | 0.27x | — | 7.54x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.363ms | — | 0.190ms (A1g-opt-c) | — | — | 2.459ms (A4g-rev) | 0.241ms (A5g-rev) | 1.27x | 0.29x | — | 10.19x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.372ms | — | 0.232ms (A1g-opt-c) | — | — | 2.622ms (A4g-rev) | 0.306ms (A5g-rev) | 1.32x | 0.35x | — | 8.56x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.382ms | — | 0.734ms (A1g-opt-c) | — | — | 1.302ms (A4g-rev) | 0.809ms (A5g-rev) | 1.10x | 0.97x | — | 1.61x |
| solver | cpu/fp32 | B=64 | 0.542ms | — | 0.992ms (A1-opt) | 3.794ms | 0.242s | 7.018ms (A4-rev) | — (—) | 7.07x | 7.07x | 34.5x | — |
| solver | cpu/fp32 | B=256 | 0.148s | — | 0.142s (A1-opt) | 0.742s | 1.030s | 0.239s (A4-fwd) | — (—) | 1.68x | 1.68x | 4.3x | — |
| solver | cpu/fp32 | B=1024 | 0.134s | — | 0.145s (A1-opt) | 0.811s | 3.939s | 0.266s (A4-fwd) | — (—) | 1.83x | 1.83x | 14.8x | — |
| solver | cpu/fp32 | B=4096 | 0.121s | — | 0.146s (A1-opt) | 0.816s | 16.296s | 0.258s (A4-fwd) | — (—) | 1.77x | 1.77x | 63.1x | — |
| solver | cpu/fp32 | B=16384 | 0.127s | — | 11.001ms (A1-opt) | 0.919s | 63.418s | 2.014s (A4-fwd) | — (—) | 183.08x | 183.08x | 31.5x | — |
| solver | cpu/fp64 | B=64 | 0.538ms | 0.829ms | 0.932ms (A1-opt) | 3.772ms | 0.242s | 7.878ms (A4-rev) | — (—) | 8.46x | 8.46x | 30.8x | — |
| solver | cpu/fp64 | B=256 | 0.130s | 45.010ms | 0.142s (A1-opt) | 0.823s | 0.998s | 0.267s (A4-fwd) | — (—) | 1.88x | 1.88x | 3.7x | — |
| solver | cpu/fp64 | B=1024 | 0.125s | 42.011ms | 0.151s (A1-opt) | 0.809s | 4.077s | 0.254s (A4-fwd) | — (—) | 1.68x | 1.68x | 16.1x | — |
| solver | cpu/fp64 | B=4096 | 0.139s | 90.653ms | 0.141s (A1-opt) | 0.744s | 15.928s | 0.250s (A4-fwd) | — (—) | 1.77x | 1.77x | 63.8x | — |
| solver | cpu/fp64 | B=16384 | 0.121s | 0.220s | 0.226s (A1-opt) | 24.613ms | 62.627s | 43.605ms (A4-fwd) | — (—) | 0.19x | 0.19x | 1436.2x | — |
| solver | cuda/fp32 | B=64 | 1.110ms | — | 0.188ms (A1-opt-c) | 7.691ms | 1.083s | 14.019ms (A4-fwd) | 0.258ms (A5) | 1.37x | 0.14x | 77.3x | 54.31x |
| solver | cuda/fp32 | B=256 | 1.157ms | — | 0.180ms (A1-opt-c) | 7.201ms | 3.781s | 12.691ms (A4-rev) | 0.263ms (A5) | 1.46x | 0.14x | 297.9x | 48.18x |
| solver | cuda/fp32 | B=1024 | 1.119ms | — | 0.197ms (A1-opt-c) | 7.500ms | 13.602s | 14.135ms (A4-fwd) | 0.264ms (A5) | 1.34x | 0.15x | 962.3x | 53.48x |
| solver | cuda/fp32 | B=4096 | 1.106ms | — | 0.180ms (A1-opt-c) | 7.269ms | 45.563s | 18.136ms (A4-rev) | 0.265ms (A5) | 1.47x | 0.15x | 2512.3x | 68.36x |
| solver | cuda/fp32 | B=16384 | 1.121ms | — | 0.181ms (A1-opt-c) | 7.132ms | 203.316s | 13.673ms (A4-fwd) | 0.265ms (A5) | 1.47x | 0.15x | 14869.6x | 51.61x |
| solver | cuda/fp64 | B=64 | 1.096ms | — | 0.190ms (A1-opt-c) | 7.259ms | 1.052s | 12.056ms (A4-fwd) | 0.275ms (A5) | 1.45x | 0.16x | 87.2x | 43.91x |
| solver | cuda/fp64 | B=256 | 1.114ms | — | 0.175ms (A1-opt-c) | 7.134ms | 3.892s | 12.203ms (A4-fwd) | 0.293ms (A5) | 1.67x | 0.16x | 318.9x | 41.64x |
| solver | cuda/fp64 | B=1024 | 1.124ms | — | 0.176ms (A1-opt-c) | 7.423ms | 14.375s | 13.716ms (A4-fwd) | 0.291ms (A5) | 1.65x | 0.16x | 1048.0x | 47.21x |
| solver | cuda/fp64 | B=4096 | 1.153ms | — | 0.188ms (A1-opt-c) | 7.271ms | 70.682s | 12.079ms (A4-fwd) | 0.317ms (A5) | 1.69x | 0.17x | 5851.7x | 38.10x |
| solver | cuda/fp64 | B=16384 | 1.135ms | — | 0.315ms (A1-opt-c) | 7.329ms | 279.797s | 11.403ms (A4-fwd) | 0.600ms (A5) | 1.90x | 0.32x | 24538.0x | 18.99x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 0.185ms | 0.590ms | 3.19x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 33.002ms | 42.974ms | 1.30x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 27.509ms | 49.710ms | 1.81x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 29.005ms | 44.024ms | 1.52x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 35.927ms | 45.978ms | 1.28x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.168s | 0.545s | 3.24x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.179s | 0.576s | 3.22x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 0.165ms | 0.730ms | 4.43x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 31.935ms | 47.932ms | 1.50x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 33.057ms | 44.230ms | 1.34x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 33.048ms | 48.953ms | 1.48x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 31.732ms | 44.028ms | 1.39x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.191s | 0.543s | 2.84x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.183s | 0.568s | 3.10x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.353ms | 2.600ms | 7.37x | 80.0µs | 0.126ms | 1.57x |
| local_op_scalar | cuda/fp32 | B=256 | 0.359ms | 2.038ms | 5.67x | 63.3µs | 0.136ms | 2.15x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.361ms | 2.604ms | 7.20x | 61.7µs | 0.135ms | 2.19x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.358ms | 1.632ms | 4.56x | 61.4µs | 0.135ms | 2.20x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.364ms | 1.649ms | 4.54x | 63.7µs | 0.140ms | 2.20x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.364ms | 3.053ms | 8.38x | 81.0µs | 0.166ms | 2.05x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.377ms | 1.304ms | 3.46x | 0.117ms | 0.324ms | 2.78x |
| local_op_scalar | cuda/fp64 | B=32 | 0.399ms | 2.719ms | 6.81x | 69.4µs | 0.145ms | 2.08x |
| local_op_scalar | cuda/fp64 | B=256 | 0.360ms | 2.692ms | 7.47x | 79.0µs | 0.173ms | 2.19x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.357ms | 1.510ms | 4.23x | 0.103ms | 0.222ms | 2.16x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.477ms | 1.701ms | 3.56x | 94.8µs | 0.226ms | 2.38x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.363ms | 2.459ms | 6.77x | 100.0µs | 0.241ms | 2.41x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.372ms | 2.622ms | 7.05x | 0.128ms | 0.306ms | 2.39x |
| local_op_scalar | cuda/fp64 | B=262144 | 0.382ms | 1.302ms | 3.40x | 0.323ms | 0.809ms | 2.50x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| local_op | fp32 | B=32 | 0.492ms | 0.126ms | 3.91x | 1.989ms | 0.149ms | 13.31x | 3.29x | no |
| local_op | fp32 | B=256 | 35.998ms | 0.132ms | 272.57x | 43.067ms | 0.166ms | 259.41x | 216.83x | no |
| local_op | fp32 | B=1024 | 38.925ms | 0.131ms | 297.12x | 45.114ms | 0.165ms | 274.15x | 236.54x | no |
| local_op | fp32 | B=4096 | 46.012ms | 0.133ms | 345.30x | 48.019ms | 0.170ms | 282.39x | 270.58x | no |
| local_op | fp32 | B=16384 | 0.125s | 0.149ms | 841.17x | 12.429ms | 0.196ms | 63.29x | 636.20x | no |
| local_op | fp32 | B=65536 | 0.640s | 0.171ms | 3751.24x | 0.659s | 0.207ms | 3182.65x | 3090.47x | no |
| local_op | fp32 | B=262144 | 0.627s | 0.210ms | 2982.02x | 0.783s | 0.239ms | 3272.27x | 2621.47x | no |
| local_op | fp64 | B=32 | 0.535ms | 0.136ms | 3.93x | 2.371ms | 0.169ms | 14.02x | 3.16x | no |
| local_op | fp64 | B=256 | 39.878ms | 0.181ms | 220.31x | 42.064ms | 0.198ms | 211.97x | 200.95x | no |
| local_op | fp64 | B=1024 | 40.930ms | 0.166ms | 246.34x | 42.048ms | 0.198ms | 212.47x | 206.81x | no |
| local_op | fp64 | B=4096 | 44.000ms | 0.183ms | 240.80x | 52.697ms | 0.195ms | 269.98x | 225.42x | no |
| local_op | fp64 | B=16384 | 4.115ms | 0.227ms | 18.14x | 0.350s | 0.282ms | 1241.86x | 14.59x | no |
| local_op | fp64 | B=65536 | 0.648s | 0.358ms | 1809.56x | 0.642s | 0.593ms | 1081.58x | 1092.33x | no |
| local_op | fp64 | B=262144 | 0.634s | 1.280ms | 495.64x | 0.687s | 1.879ms | 365.61x | 337.52x | no |
| local_op_scalar | fp32 | B=32 | 0.470ms | 0.106ms | 4.43x | 0.590ms | 0.126ms | 4.70x | 3.74x | no |
| local_op_scalar | fp32 | B=256 | 37.053ms | 0.115ms | 322.86x | 42.974ms | 0.136ms | 315.67x | 272.18x | no |
| local_op_scalar | fp32 | B=1024 | 37.522ms | 0.112ms | 334.76x | 49.710ms | 0.135ms | 368.30x | 278.00x | no |
| local_op_scalar | fp32 | B=4096 | 35.997ms | 0.112ms | 320.02x | 44.024ms | 0.135ms | 326.25x | 266.77x | no |
| local_op_scalar | fp32 | B=16384 | 48.238ms | 0.129ms | 375.15x | 45.978ms | 0.140ms | 328.23x | 344.37x | no |
| local_op_scalar | fp32 | B=65536 | 0.453s | 0.129ms | 3520.04x | 0.545s | 0.166ms | 3281.89x | 2728.73x | no |
| local_op_scalar | fp32 | B=262144 | 0.479s | 0.137ms | 3484.75x | 0.576s | 0.324ms | 1776.10x | 1476.70x | no |
| local_op_scalar | fp64 | B=32 | 0.405ms | 0.123ms | 3.28x | 0.730ms | 0.145ms | 5.05x | 2.80x | no |
| local_op_scalar | fp64 | B=256 | 36.060ms | 0.123ms | 293.25x | 47.932ms | 0.173ms | 276.81x | 208.25x | no |
| local_op_scalar | fp64 | B=1024 | 38.991ms | 0.126ms | 309.23x | 44.230ms | 0.222ms | 198.88x | 175.32x | no |
| local_op_scalar | fp64 | B=4096 | 39.966ms | 0.124ms | 321.86x | 48.953ms | 0.226ms | 216.93x | 177.10x | no |
| local_op_scalar | fp64 | B=16384 | 48.349ms | 0.190ms | 254.52x | 44.028ms | 0.241ms | 182.38x | 200.28x | no |
| local_op_scalar | fp64 | B=65536 | 0.425s | 0.232ms | 1829.76x | 0.543s | 0.306ms | 1774.07x | 1388.43x | no |
| local_op_scalar | fp64 | B=262144 | 0.476s | 0.734ms | 648.44x | 0.568s | 0.809ms | 702.29x | 588.58x | no |
| solver | fp32 | B=64 | 0.992ms | 0.188ms | 5.26x | 7.018ms | 0.258ms | 27.19x | 3.84x | no |
| solver | fp32 | B=256 | 0.142s | 0.180ms | 789.58x | 0.239s | 0.263ms | 906.02x | 539.30x | no |
| solver | fp32 | B=1024 | 0.145s | 0.197ms | 736.34x | 0.266s | 0.264ms | 1006.51x | 549.65x | no |
| solver | fp32 | B=4096 | 0.146s | 0.180ms | 811.30x | 0.258s | 0.265ms | 973.32x | 550.25x | no |
| solver | fp32 | B=16384 | 11.001ms | 0.181ms | 60.85x | 2.014s | 0.265ms | 7601.41x | 41.52x | no |
| solver | fp64 | B=64 | 0.932ms | 0.190ms | 4.91x | 7.878ms | 0.275ms | 28.69x | 3.39x | no |
| solver | fp64 | B=256 | 0.142s | 0.175ms | 809.58x | 0.267s | 0.293ms | 910.35x | 484.47x | no |
| solver | fp64 | B=1024 | 0.151s | 0.176ms | 856.34x | 0.254s | 0.291ms | 872.87x | 519.50x | no |
| solver | fp64 | B=4096 | 0.141s | 0.188ms | 750.20x | 0.250s | 0.317ms | 787.36x | 444.98x | no |
| solver | fp64 | B=16384 | 0.226s | 0.315ms | 716.77x | 43.605ms | 0.600ms | 72.62x | 376.44x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：12 组，不合格 0 组
- 加速卡候选择优实测记录（共 90 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.148ms | 0.2s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.122ms | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.209ms | 3.7s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.616ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.185ms | 0.5s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.148ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.223ms | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.239ms | 3.7s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 1.038ms | 0.0s |  |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 1.938ms | 0.0s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.145ms | 5.7s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.133ms | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 3.906ms | 4.6s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 1.275ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 0.186ms | 0.5s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | OK | 0.168ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.177ms | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 1.670ms | 3.7s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | OK | 2.402ms | 0.0s |  |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | OK | 2.154ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 82.5µs | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 57.6µs | 0.0s |  |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 99.4µs | 2.4s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.113ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.109ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | OK | 0.105ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.130ms | 6.0s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | OK | 0.271ms | 0.0s |  |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.017ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.125ms | 0.0s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.885ms | 3.3s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.323ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 81.7µs | 0.1s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 67.4µs | 0.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.401ms | 2.9s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 0.322ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.110ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | OK | 0.121ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 3.844ms | 6.6s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | OK | 0.729ms | 0.0s |  |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.713ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.144ms | 0.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.166ms | 4.0s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.811ms | 0.0s |  |
| solver/fp32/B=64/A1-opt-c | torch.compile(static) | OK | 0.165ms | 3.7s |  |
| solver/fp32/B=64/A1-opt-c | cuda_graph | OK | 0.229ms | 0.0s |  |
| solver/fp32/B=16384/A1-opt-c | torch.compile(static) | OK | 0.167ms | 4.6s |  |
| solver/fp32/B=16384/A1-opt-c | cuda_graph | OK | 0.281ms | 0.0s |  |
| solver/fp32/B=64/A5 | compile(vmap(jacrev), static) | OK | 0.243ms | 15.3s |  |
| solver/fp32/B=64/A5 | cuda_graph(vmap(jacrev)) | OK | 0.625ms | 0.1s |  |
| solver/fp32/B=64/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=64/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.811ms | 0.1s |  |
| solver/fp32/B=16384/A5 | compile(vmap(jacrev), static) | OK | 0.242ms | 15.9s |  |
| solver/fp32/B=16384/A5 | cuda_graph(vmap(jacrev)) | OK | 0.755ms | 0.0s |  |
| solver/fp32/B=16384/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/B=16384/A5 | cuda_graph(vmap(jacfwd)) | OK | 1.191ms | 0.1s |  |
| solver/fp64/B=64/A1-opt-c | torch.compile(static) | OK | 0.179ms | 3.8s |  |
| solver/fp64/B=64/A1-opt-c | cuda_graph | OK | 0.276ms | 0.0s |  |
| solver/fp64/B=16384/A1-opt-c | torch.compile(static) | OK | 0.314ms | 4.6s |  |
| solver/fp64/B=16384/A1-opt-c | cuda_graph | OK | 0.519ms | 0.0s |  |
| solver/fp64/B=64/A5 | compile(vmap(jacrev), static) | OK | 0.256ms | 14.3s |  |
| solver/fp64/B=64/A5 | cuda_graph(vmap(jacrev)) | OK | 0.769ms | 0.1s |  |
| solver/fp64/B=64/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=64/A5 | cuda_graph(vmap(jacfwd)) | OK | 0.649ms | 0.0s |  |
| solver/fp64/B=16384/A5 | compile(vmap(jacrev), static) | OK | 0.605ms | 22.7s |  |
| solver/fp64/B=16384/A5 | cuda_graph(vmap(jacrev)) | OK | 1.392ms | 0.0s |  |
| solver/fp64/B=16384/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/B=16384/A5 | cuda_graph(vmap(jacfwd)) | OK | 1.092ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 24 条）：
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
  - cuda [solver/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp32/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [solver/fp64/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=32 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=32 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=32 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=32 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=256 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=256 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=256 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=256 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=1024 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=1024 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=4096 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=4096 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=16384 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=16384 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=16384 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=16384 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=65536 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=65536 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=65536 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp32 B=65536 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cpu/fp32 B=262144 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=262144 A1-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- `local_op cuda/fp64 B=262144 A3-orig`: **UNSUPPORTED** — ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required
- （其余 32 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c15.py --out results/C15 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C15
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE
  rows_total: 558
  rows_ok: 454
  rows_negative: 72
  compile_failures: 24
  ref_check_failed: 0
  fp64_fail_acc_rows: 0
  fp64_fail_acc_methods: none
  max_fp64_rel_err: 5.537e-09
```
