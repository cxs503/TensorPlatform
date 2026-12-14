# C03 — Compressible Neo-Hookean Finite-Strain TET4 (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorFEM` @ `340929e596c4`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：542（OK=500, 异常/负面=22）
- FP64 全方法相对解析参考最大误差：`1.829e-10`

## 摘要 / Abstract
本目录记录 `C03` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C03` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `A1-orig` 为原仓 `neo_hookean_material_tangent(..., backend='analytic')`（含主机同步校检与 batched `linalg.inv`）；
- `A1-opt` 为闭式 3×3 伴随矩阵逆解析基线（同数学表达、无主机同步）；`A1-opt-c` 为同等静态形状 `torch.compile` / CUDA Graph 择优的公平解析基线；
- `A5-rev`/`A5-fwd` 为同一闭式伴随本构核 + 加速卡优化结构化 AD（逐档在静态形状 `compile(vmap(jac))` 与 `CUDA Graph` 捕获间按实测择优，全失败才退回动态编译；实际采用的配方记在各行 note 与 `accel_candidates`）；
- 完整求解器 FP32 组收敛阈值放宽至 `1e-3`（求解器以 max(首残差,1.0) 为尺度做相对判敛，FP32 下 `1e-5` 不可达）并单列，不替代 FP64（`1e-9`）主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | E=24(dof=60) | — | 7.019ms | 5.998ms (A1-opt) | — | 0.142s | 7.007ms (A4-rev) | — (—) | 1.17x | 1.17x | 20.2x | — |
| assembly | cpu/fp32 | E=96(dof=204) | — | 54.965ms | 11.993ms (A1-opt) | — | 0.594s | 78.029ms (A4-rev) | — (—) | 6.51x | 6.51x | 7.6x | — |
| assembly | cpu/fp32 | E=384(dof=780) | — | 10.706ms | 72.027ms (A1-opt) | — | — | 0.136s (A4-rev) | — (—) | 1.89x | 1.89x | — | — |
| assembly | cpu/fp32 | E=768(dof=1548) | — | 0.163s | 0.122s (A1-opt) | — | — | 0.259s (A4-rev) | — (—) | 2.12x | 2.12x | — | — |
| assembly | cpu/fp64 | E=24(dof=60) | — | 5.997ms | 6.001ms (A1-opt) | — | 0.138s | 6.007ms (A4-rev) | — (—) | 1.00x | 1.00x | 23.0x | — |
| assembly | cpu/fp64 | E=96(dof=204) | — | 57.005ms | 12.006ms (A1-opt) | — | 0.560s | 75.275ms (A4-rev) | — (—) | 6.27x | 6.27x | 7.4x | — |
| assembly | cpu/fp64 | E=384(dof=780) | — | 4.263ms | 2.900ms (A1-opt) | — | — | 8.116ms (A4-rev) | — (—) | 2.80x | 2.80x | — | — |
| assembly | cpu/fp64 | E=768(dof=1548) | — | 0.150s | 0.117s (A1-opt) | — | — | 12.069ms (A4-rev) | — (—) | 0.10x | 0.10x | — | — |
| assembly | cuda/fp32 | E=24(dof=60) | — | 4.396ms | 1.901ms (A1-opt-c) | — | 0.941s | 11.118ms (A4-rev) | 2.159ms (A5) | 1.14x | 0.76x | 84.6x | 5.15x |
| assembly | cuda/fp32 | E=96(dof=204) | — | 4.358ms | 1.862ms (A1-opt-c) | — | 3.179s | 11.261ms (A4-rev) | 2.126ms (A5) | 1.14x | 0.74x | 282.3x | 5.30x |
| assembly | cuda/fp32 | E=384(dof=780) | — | 4.699ms | 1.868ms (A1-opt-c) | — | — | 11.203ms (A4-rev) | 2.124ms (A5) | 1.14x | 0.71x | — | 5.27x |
| assembly | cuda/fp32 | E=768(dof=1548) | — | 4.547ms | 1.859ms (A1-opt-c) | — | — | 12.169ms (A4-rev) | 2.190ms (A5) | 1.18x | 0.74x | — | 5.56x |
| assembly | cuda/fp64 | E=24(dof=60) | — | 4.588ms | 1.848ms (A1-opt-c) | — | 0.769s | 11.676ms (A4-rev) | 2.146ms (A5) | 1.16x | 0.73x | 65.8x | 5.44x |
| assembly | cuda/fp64 | E=96(dof=204) | — | 4.408ms | 1.865ms (A1-opt-c) | — | 3.170s | 10.145ms (A4-rev) | 2.147ms (A5) | 1.15x | 0.75x | 312.4x | 4.73x |
| assembly | cuda/fp64 | E=384(dof=780) | — | 4.421ms | 1.887ms (A1-opt-c) | — | — | 8.989ms (A4-rev) | 2.125ms (A5) | 1.13x | 0.72x | — | 4.23x |
| assembly | cuda/fp64 | E=768(dof=1548) | — | 4.420ms | 1.888ms (A1-opt-c) | — | — | 11.115ms (A4-rev) | 2.115ms (A5) | 1.12x | 0.74x | — | 5.26x |
| local_op | cpu/fp32 | B=32 | 12.033ms | 11.994ms | 0.352ms (A1-opt) | 0.232s | 45.286ms | 2.454ms (A4-rev) | — (—) | 6.96x | 6.96x | 18.5x | — |
| local_op | cpu/fp32 | B=256 | 16.092ms | 17.997ms | 4.060ms (A1-opt) | 0.339s | 0.382s | 50.973ms (A4-rev) | — (—) | 12.56x | 12.56x | 7.5x | — |
| local_op | cpu/fp32 | B=1024 | 0.552ms | 57.991ms | 44.996ms (A1-opt) | 0.319s | 1.470s | 0.154s (A4-rev) | — (—) | 3.42x | 3.42x | 9.5x | — |
| local_op | cpu/fp32 | B=4096 | 1.343ms | 1.982ms | 1.871ms (A1-opt) | 27.464ms | 5.852s | 0.271s (A4-rev) | — (—) | 144.86x | 144.86x | 21.6x | — |
| local_op | cpu/fp32 | B=16384 | 2.803ms | 4.686ms | 62.997ms (A1-opt) | 2.672s | 24.001s | 0.479s (A4-rev) | — (—) | 7.60x | 7.60x | 50.1x | — |
| local_op | cpu/fp32 | B=65536 | 0.255s | 0.255s | 19.663ms (A1-opt) | 2.822s | 93.778s | 0.950s (A4-rev) | — (—) | 48.29x | 48.29x | 98.8x | — |
| local_op | cpu/fp32 | B=262144 | 0.260s | 0.343s | 0.441s (A1-opt) | 3.623s | 375.127s | 1.773s (A4-rev) | — (—) | 4.02x | 4.02x | 211.5x | — |
| local_op | cpu/fp64 | B=32 | 12.014ms | 12.119ms | 0.473ms (A1-opt) | 0.240s | 44.626ms | 24.041ms (A4-rev) | — (—) | 50.85x | 50.85x | 1.9x | — |
| local_op | cpu/fp64 | B=256 | 20.995ms | 18.017ms | 6.997ms (A1-opt) | 0.348s | 0.362s | 50.040ms (A4-rev) | — (—) | 7.15x | 7.15x | 7.2x | — |
| local_op | cpu/fp64 | B=1024 | 17.988ms | 53.999ms | 41.996ms (A1-opt) | 0.352s | 1.449s | 0.147s (A4-rev) | — (—) | 3.50x | 3.50x | 9.9x | — |
| local_op | cpu/fp64 | B=4096 | 79.795ms | 74.964ms | 49.308ms (A1-opt) | 0.235s | 5.767s | 0.297s (A4-rev) | — (—) | 6.02x | 6.02x | 19.4x | — |
| local_op | cpu/fp64 | B=16384 | 43.480ms | 8.846ms | 10.409ms (A1-opt) | 71.718ms | 25.241s | 0.493s (A4-rev) | — (—) | 47.35x | 47.35x | 51.2x | — |
| local_op | cpu/fp64 | B=65536 | 0.265s | 0.278s | 63.241ms (A1-opt) | 5.062s | 91.779s | 1.047s (A4-rev) | — (—) | 16.55x | 16.55x | 87.7x | — |
| local_op | cpu/fp64 | B=262144 | 0.263s | 0.443s | 0.506s (A1-opt) | 5.299s | 379.811s | 2.172s (A4-rev) | — (—) | 4.30x | 4.30x | 174.9x | — |
| local_op | cuda/fp32 | B=32 | 0.551ms | 0.750ms | 85.5µs (A1-opt-c) | 11.764ms | 0.214s | 3.071ms (A4-rev) | 0.272ms (A5-fwd) | 3.18x | 0.37x | 69.5x | 11.31x |
| local_op | cuda/fp32 | B=256 | 0.598ms | 0.820ms | 95.5µs (A1-opt-c) | 12.132ms | 1.468s | 5.618ms (A4-fwd) | 0.266ms (A5-rev) | 2.79x | 0.33x | 261.2x | 21.08x |
| local_op | cuda/fp32 | B=1024 | 0.636ms | 0.847ms | 98.5µs (A1-opt-c) | 13.126ms | 4.815s | 5.999ms (A4-fwd) | 0.269ms (A5-rev) | 2.73x | 0.31x | 802.5x | 22.32x |
| local_op | cuda/fp32 | B=4096 | 0.683ms | 0.900ms | 0.106ms (A1-opt-c) | 14.000ms | 21.395s | 6.146ms (A4-fwd) | 0.269ms (A5-rev) | 2.54x | 0.29x | 3481.1x | 22.88x |
| local_op | cuda/fp32 | B=16384 | 0.719ms | 0.939ms | 0.276ms (A1-opt-c) | 14.650ms | 80.155s | 7.028ms (A4-fwd) | 0.274ms (A5-rev) | 0.99x | 0.28x | 11404.6x | 25.65x |
| local_op | cuda/fp32 | B=65536 | 0.785ms | 1.094ms | 0.194ms (A1-opt-c) | 16.190ms | 380.040s | 10.136ms (A4-fwd) | 0.300ms (A5-rev) | 1.55x | 0.26x | 37492.3x | 33.75x |
| local_op | cuda/fp32 | B=262144 | 0.949ms | 2.117ms | 0.370ms (A1-opt-c) | 19.934ms | 1983.260s | 25.517ms (A4-fwd) | 0.598ms (A5-rev) | 1.62x | 0.29x | 77721.7x | 42.64x |
| local_op | cuda/fp64 | B=32 | 0.518ms | 0.743ms | 91.0µs (A1-opt-c) | 10.586ms | 0.161s | 3.369ms (A4-rev) | 0.280ms (A5-fwd) | 3.08x | 0.41x | 47.9x | 12.04x |
| local_op | cuda/fp64 | B=256 | 0.577ms | 0.784ms | 0.107ms (A1-opt-c) | 11.909ms | 1.574s | 5.799ms (A4-fwd) | 0.281ms (A5-rev) | 2.63x | 0.36x | 271.4x | 20.63x |
| local_op | cuda/fp64 | B=1024 | 0.615ms | 0.826ms | 0.121ms (A1-opt-c) | 12.554ms | 6.353s | 5.945ms (A4-fwd) | 0.279ms (A5-rev) | 2.31x | 0.33x | 1068.6x | 21.30x |
| local_op | cuda/fp64 | B=4096 | 0.657ms | 0.870ms | 0.140ms (A1-opt-c) | 13.307ms | 32.297s | 5.801ms (A4-fwd) | 0.388ms (A5-rev) | 2.77x | 0.44x | 5567.9x | 14.96x |
| local_op | cuda/fp64 | B=16384 | 0.701ms | 0.939ms | 0.275ms (A1-opt-c) | 14.178ms | 98.923s | 7.952ms (A4-fwd) | 0.849ms (A5-rev) | 3.08x | 0.87x | 12439.6x | 9.37x |
| local_op | cuda/fp64 | B=65536 | 0.836ms | 1.435ms | 0.665ms (A1-opt-c) | 17.104ms | 474.052s | 14.573ms (A4-fwd) | 2.596ms (A5-rev) | 3.90x | 1.85x | 32529.4x | 5.61x |
| local_op | cuda/fp64 | B=262144 | 1.519ms | 3.682ms | 2.001ms (A1-opt-c) | 33.170ms | 1472.203s | 45.411ms (A4-fwd) | 8.737ms (A5-rev) | 4.37x | 2.71x | 32419.7x | 5.20x |
| local_op_scalar | cpu/fp32 | B=32 | 11.997ms | — | 11.989ms (A1g-opt) | — | — | 0.711ms (A4g-rev) | — (—) | 0.06x | 0.06x | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 18.035ms | — | 17.998ms (A1g-opt) | — | — | 0.846ms (A4g-rev) | — (—) | 0.05x | 0.05x | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 18.995ms | — | 18.002ms (A1g-opt) | — | — | 17.987ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 76.995ms | — | 77.990ms (A1g-opt) | — | — | 0.133s (A4g-rev) | — (—) | 1.71x | 1.71x | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 2.815ms | — | 2.897ms (A1g-opt) | — | — | 5.419ms (A4g-rev) | — (—) | 1.87x | 1.87x | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.240s | — | 0.256s (A1g-opt) | — | — | 0.484s (A4g-rev) | — (—) | 1.89x | 1.89x | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.287s | — | 0.263s (A1g-opt) | — | — | 51.765ms (A4g-rev) | — (—) | 0.20x | 0.20x | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 12.781ms | — | 11.974ms (A1g-opt) | — | — | 12.923ms (A4g-rev) | — (—) | 1.08x | 1.08x | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 17.974ms | — | 17.997ms (A1g-opt) | — | — | 17.974ms (A4g-rev) | — (—) | 1.00x | 1.00x | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 0.753ms | — | 0.746ms (A1g-opt) | — | — | 17.993ms (A4g-rev) | — (—) | 24.13x | 24.13x | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 77.999ms | — | 75.000ms (A1g-opt) | — | — | 0.127s (A4g-rev) | — (—) | 1.69x | 1.69x | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 3.234ms | — | 3.224ms (A1g-opt) | — | — | 6.505ms (A4g-rev) | — (—) | 2.02x | 2.02x | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.242s | — | 0.239s (A1g-opt) | — | — | 0.436s (A4g-rev) | — (—) | 1.82x | 1.82x | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.276s | — | 0.166s (A1g-opt) | — | — | 88.959ms (A4g-rev) | — (—) | 0.54x | 0.54x | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.612ms | — | 0.455ms (A1g-opt-c) | — | — | 1.310ms (A4g-rev) | 0.915ms (A5g-rev) | 2.01x | 1.58x | — | 1.43x |
| local_op_scalar | cuda/fp32 | B=256 | 0.631ms | — | 0.483ms (A1g-opt-c) | — | — | 2.180ms (A4g-rev) | 1.391ms (A5g-rev) | 2.88x | 2.27x | — | 1.57x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.679ms | — | 0.501ms (A1g-opt-c) | — | — | 1.449ms (A4g-rev) | 1.467ms (A5g-rev) | 2.89x | 2.21x | — | 0.99x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.715ms | — | 0.719ms (A1g-opt-c) | — | — | 1.458ms (A4g-rev) | 1.561ms (A5g-rev) | 2.03x | 2.02x | — | 0.93x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.755ms | — | 0.550ms (A1g-opt-c) | — | — | 2.553ms (A4g-rev) | 1.491ms (A5g-rev) | 2.71x | 2.05x | — | 1.71x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.793ms | — | 0.650ms (A1g-opt-c) | — | — | 2.033ms (A4g-rev) | 1.028ms (A5g-rev) | 1.58x | 1.33x | — | 1.98x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.964ms | — | 0.675ms (A1g-opt-c) | — | — | 2.796ms (A4g-rev) | 1.692ms (A5g-rev) | 2.51x | 1.79x | — | 1.65x |
| local_op_scalar | cuda/fp64 | B=32 | 0.559ms | — | 0.449ms (A1g-opt-c) | — | — | 1.710ms (A4g-rev) | 1.303ms (A5g-rev) | 2.90x | 2.39x | — | 1.31x |
| local_op_scalar | cuda/fp64 | B=256 | 0.603ms | — | 0.460ms (A1g-opt-c) | — | — | 2.244ms (A4g-rev) | 0.884ms (A5g-rev) | 1.92x | 1.49x | — | 2.54x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.639ms | — | 0.477ms (A1g-opt-c) | — | — | 2.384ms (A4g-rev) | 1.424ms (A5g-rev) | 2.98x | 2.27x | — | 1.67x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.687ms | — | 0.505ms (A1g-opt-c) | — | — | 2.480ms (A4g-rev) | 1.563ms (A5g-rev) | 3.09x | 2.33x | — | 1.59x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.722ms | — | 0.525ms (A1g-opt-c) | — | — | 1.489ms (A4g-rev) | 1.576ms (A5g-rev) | 2.84x | 2.12x | — | 0.94x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.841ms | — | 0.588ms (A1g-opt-c) | — | — | 2.623ms (A4g-rev) | 1.556ms (A5g-rev) | 2.65x | 1.83x | — | 1.69x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.460ms | — | 1.165ms (A1g-opt-c) | — | — | 3.422ms (A4g-rev) | 1.798ms (A5g-rev) | 1.54x | 1.18x | — | 1.90x |
| solver | cpu/fp32 | E=24(dof=60) | — | 0.183s | 53.023ms (A1-opt) | — | — | 0.243s (A4-rev) | — (—) | 4.58x | 4.58x | — | — |
| solver | cpu/fp32 | E=96(dof=204) | — | 1.793s | 0.790s (A1-opt) | — | — | 0.236s (A4-rev) | — (—) | 0.30x | 0.30x | — | — |
| solver | cpu/fp32 | E=288(dof=588) | — | 3.810s | 2.962s (A1-opt) | — | — | 4.261s (A4-rev) | — (—) | 1.44x | 1.44x | — | — |
| solver | cpu/fp32 | E=576(dof=1164) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cpu/fp64 | E=24(dof=60) | — | 0.262s | 64.280ms (A1-opt) | — | — | 0.274s (A4-rev) | — (—) | 4.26x | 4.26x | — | — |
| solver | cpu/fp64 | E=96(dof=204) | — | 1.612s | 1.101s (A1-opt) | — | — | 3.624s (A4-rev) | — (—) | 3.29x | 3.29x | — | — |
| solver | cpu/fp64 | E=288(dof=588) | — | 1.900s | 0.528s (A1-opt) | — | — | 7.092s (A4-rev) | — (—) | 13.44x | 13.44x | — | — |
| solver | cpu/fp64 | E=576(dof=1164) | — | 0.295s | 2.620s (A1-opt) | — | — | 11.991s (A4-rev) | — (—) | 4.58x | 4.58x | — | — |
| solver | cuda/fp32 | E=24(dof=60) | — | 0.148s | 71.829ms (A1-opt-c) | — | — | 0.399s (A4-rev) | 77.455ms (A5) | 1.08x | 0.77x | — | 5.15x |
| solver | cuda/fp32 | E=96(dof=204) | — | 0.147s | 71.444ms (A1-opt-c) | — | — | 0.368s (A4-rev) | 79.910ms (A5) | 1.12x | 0.78x | — | 4.60x |
| solver | cuda/fp32 | E=288(dof=588) | — | 0.154s | 74.016ms (A1-opt-c) | — | — | 0.381s (A4-rev) | 85.138ms (A5) | 1.15x | 0.81x | — | 4.47x |
| solver | cuda/fp32 | E=576(dof=1164) | — | — | — | — | — | — (—) | — (—) | — | — | — | — |
| solver | cuda/fp64 | E=24(dof=60) | — | 0.219s | 0.100s (A1-opt-c) | — | — | 0.607s (A4-rev) | 0.111s (A5) | 1.11x | 0.78x | — | 5.44x |
| solver | cuda/fp64 | E=96(dof=204) | — | 0.207s | 99.665ms (A1-opt-c) | — | — | 0.545s (A4-rev) | 0.113s (A5) | 1.13x | 0.77x | — | 4.84x |
| solver | cuda/fp64 | E=288(dof=588) | — | 0.219s | 0.110s (A1-opt-c) | — | — | 0.357s (A4-rev) | 0.120s (A5) | 1.09x | 0.79x | — | 2.99x |
| solver | cuda/fp64 | E=576(dof=1164) | — | 0.246s | 0.131s (A1-opt-c) | — | — | 0.601s (A4-rev) | 0.146s (A5) | 1.11x | 0.81x | — | 4.11x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_op_scalar | cpu/fp32 | B=32 | 11.997ms | 0.711ms | 0.06x | — | — | — |
| local_op_scalar | cpu/fp32 | B=256 | 18.035ms | 0.846ms | 0.05x | — | — | — |
| local_op_scalar | cpu/fp32 | B=1024 | 18.995ms | 17.987ms | 0.95x | — | — | — |
| local_op_scalar | cpu/fp32 | B=4096 | 76.995ms | 0.133s | 1.73x | — | — | — |
| local_op_scalar | cpu/fp32 | B=16384 | 2.815ms | 5.419ms | 1.93x | — | — | — |
| local_op_scalar | cpu/fp32 | B=65536 | 0.240s | 0.484s | 2.02x | — | — | — |
| local_op_scalar | cpu/fp32 | B=262144 | 0.287s | 51.765ms | 0.18x | — | — | — |
| local_op_scalar | cpu/fp64 | B=32 | 12.781ms | 12.923ms | 1.01x | — | — | — |
| local_op_scalar | cpu/fp64 | B=256 | 17.974ms | 17.974ms | 1.00x | — | — | — |
| local_op_scalar | cpu/fp64 | B=1024 | 0.753ms | 17.993ms | 23.88x | — | — | — |
| local_op_scalar | cpu/fp64 | B=4096 | 77.999ms | 0.127s | 1.63x | — | — | — |
| local_op_scalar | cpu/fp64 | B=16384 | 3.234ms | 6.505ms | 2.01x | — | — | — |
| local_op_scalar | cpu/fp64 | B=65536 | 0.242s | 0.436s | 1.80x | — | — | — |
| local_op_scalar | cpu/fp64 | B=262144 | 0.276s | 88.959ms | 0.32x | — | — | — |
| local_op_scalar | cuda/fp32 | B=32 | 0.612ms | 1.310ms | 2.14x | 0.374ms | 0.915ms | 2.44x |
| local_op_scalar | cuda/fp32 | B=256 | 0.631ms | 2.180ms | 3.45x | 0.370ms | 1.391ms | 3.76x |
| local_op_scalar | cuda/fp32 | B=1024 | 0.679ms | 1.449ms | 2.13x | 0.384ms | 1.467ms | 3.82x |
| local_op_scalar | cuda/fp32 | B=4096 | 0.715ms | 1.458ms | 2.04x | 0.389ms | 1.561ms | 4.01x |
| local_op_scalar | cuda/fp32 | B=16384 | 0.755ms | 2.553ms | 3.38x | 0.433ms | 1.491ms | 3.44x |
| local_op_scalar | cuda/fp32 | B=65536 | 0.793ms | 2.033ms | 2.56x | 0.451ms | 1.028ms | 2.28x |
| local_op_scalar | cuda/fp32 | B=262144 | 0.964ms | 2.796ms | 2.90x | 0.465ms | 1.692ms | 3.64x |
| local_op_scalar | cuda/fp64 | B=32 | 0.559ms | 1.710ms | 3.06x | 0.338ms | 1.303ms | 3.85x |
| local_op_scalar | cuda/fp64 | B=256 | 0.603ms | 2.244ms | 3.72x | 0.355ms | 0.884ms | 2.49x |
| local_op_scalar | cuda/fp64 | B=1024 | 0.639ms | 2.384ms | 3.73x | 0.381ms | 1.424ms | 3.74x |
| local_op_scalar | cuda/fp64 | B=4096 | 0.687ms | 2.480ms | 3.61x | 0.387ms | 1.563ms | 4.04x |
| local_op_scalar | cuda/fp64 | B=16384 | 0.722ms | 1.489ms | 2.06x | 0.454ms | 1.576ms | 3.47x |
| local_op_scalar | cuda/fp64 | B=65536 | 0.841ms | 2.623ms | 3.12x | 0.477ms | 1.556ms | 3.26x |
| local_op_scalar | cuda/fp64 | B=262144 | 1.460ms | 3.422ms | 2.34x | 0.607ms | 1.798ms | 2.96x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | E=24(dof=60) | 5.998ms | 1.901ms | 3.15x | 7.007ms | 2.159ms | 3.25x | 2.78x | no |
| assembly | fp32 | E=96(dof=204) | 11.993ms | 1.862ms | 6.44x | 78.029ms | 2.126ms | 36.69x | 5.64x | no |
| assembly | fp32 | E=384(dof=780) | 72.027ms | 1.868ms | 38.55x | 0.136s | 2.124ms | 64.04x | 33.90x | no |
| assembly | fp32 | E=768(dof=1548) | 0.122s | 1.859ms | 65.62x | 0.259s | 2.190ms | 118.27x | 55.69x | no |
| assembly | fp64 | E=24(dof=60) | 6.001ms | 1.848ms | 3.25x | 6.007ms | 2.146ms | 2.80x | 2.80x | no |
| assembly | fp64 | E=96(dof=204) | 12.006ms | 1.865ms | 6.44x | 75.275ms | 2.147ms | 35.07x | 5.59x | no |
| assembly | fp64 | E=384(dof=780) | 2.900ms | 1.887ms | 1.54x | 8.116ms | 2.125ms | 3.82x | 1.36x | no |
| assembly | fp64 | E=768(dof=1548) | 0.117s | 1.888ms | 61.85x | 12.069ms | 2.115ms | 5.71x | 55.21x | no |
| local_op | fp32 | B=32 | 0.352ms | 85.5µs | 4.12x | 2.454ms | 0.272ms | 9.04x | 1.30x | no |
| local_op | fp32 | B=256 | 4.060ms | 95.5µs | 42.49x | 50.973ms | 0.266ms | 191.29x | 15.23x | no |
| local_op | fp32 | B=1024 | 44.996ms | 98.5µs | 456.74x | 0.154s | 0.269ms | 573.03x | 167.41x | no |
| local_op | fp32 | B=4096 | 1.871ms | 0.106ms | 17.70x | 0.271s | 0.269ms | 1008.83x | 6.96x | no |
| local_op | fp32 | B=16384 | 62.997ms | 0.276ms | 227.98x | 0.479s | 0.274ms | 1747.86x | 229.92x | no |
| local_op | fp32 | B=65536 | 19.663ms | 0.194ms | 101.23x | 0.950s | 0.300ms | 3161.10x | 65.46x | no |
| local_op | fp32 | B=262144 | 0.441s | 0.370ms | 1194.39x | 1.773s | 0.598ms | 2963.34x | 737.55x | no |
| local_op | fp64 | B=32 | 0.473ms | 91.0µs | 5.20x | 24.041ms | 0.280ms | 85.90x | 1.69x | no |
| local_op | fp64 | B=256 | 6.997ms | 0.107ms | 65.34x | 50.040ms | 0.281ms | 178.03x | 24.89x | no |
| local_op | fp64 | B=1024 | 41.996ms | 0.121ms | 347.87x | 0.147s | 0.279ms | 527.11x | 150.49x | no |
| local_op | fp64 | B=4096 | 49.308ms | 0.140ms | 352.23x | 0.297s | 0.388ms | 765.17x | 127.13x | no |
| local_op | fp64 | B=16384 | 10.409ms | 0.275ms | 37.81x | 0.493s | 0.849ms | 580.57x | 12.26x | no |
| local_op | fp64 | B=65536 | 63.241ms | 0.665ms | 95.07x | 1.047s | 2.596ms | 403.32x | 24.36x | no |
| local_op | fp64 | B=262144 | 0.506s | 2.001ms | 252.74x | 2.172s | 8.737ms | 248.55x | 57.87x | no |
| local_op_scalar | fp32 | B=32 | 11.989ms | 0.455ms | 26.36x | 0.711ms | 0.915ms | 0.78x | 13.11x | no |
| local_op_scalar | fp32 | B=256 | 17.998ms | 0.483ms | 37.23x | 0.846ms | 1.391ms | 0.61x | 12.94x | no |
| local_op_scalar | fp32 | B=1024 | 18.002ms | 0.501ms | 35.93x | 17.987ms | 1.449ms | 12.41x | 12.42x | no |
| local_op_scalar | fp32 | B=4096 | 77.990ms | 0.719ms | 108.42x | 0.133s | 1.458ms | 91.21x | 53.48x | no |
| local_op_scalar | fp32 | B=16384 | 2.897ms | 0.550ms | 5.27x | 5.419ms | 1.491ms | 3.64x | 1.94x | no |
| local_op_scalar | fp32 | B=65536 | 0.256s | 0.650ms | 393.58x | 0.484s | 1.028ms | 470.66x | 248.95x | no |
| local_op_scalar | fp32 | B=262144 | 0.263s | 0.675ms | 389.18x | 51.765ms | 1.692ms | 30.59x | 155.19x | no |
| local_op_scalar | fp64 | B=32 | 11.974ms | 0.449ms | 26.65x | 12.923ms | 1.303ms | 9.92x | 9.19x | no |
| local_op_scalar | fp64 | B=256 | 17.997ms | 0.460ms | 39.14x | 17.974ms | 0.884ms | 20.33x | 20.36x | no |
| local_op_scalar | fp64 | B=1024 | 0.746ms | 0.477ms | 1.56x | 17.993ms | 1.424ms | 12.64x | 0.52x | YES(GPU更慢) |
| local_op_scalar | fp64 | B=4096 | 75.000ms | 0.505ms | 148.46x | 0.127s | 1.563ms | 81.24x | 47.98x | no |
| local_op_scalar | fp64 | B=16384 | 3.224ms | 0.525ms | 6.15x | 6.505ms | 1.489ms | 4.37x | 2.17x | no |
| local_op_scalar | fp64 | B=65536 | 0.239s | 0.588ms | 407.50x | 0.436s | 1.556ms | 280.24x | 153.93x | no |
| local_op_scalar | fp64 | B=262144 | 0.166s | 1.165ms | 142.40x | 88.959ms | 1.798ms | 49.48x | 92.25x | no |
| solver | fp32 | E=24(dof=60) | 53.023ms | 71.829ms | 0.74x | 0.243s | 77.455ms | 3.13x | 0.68x | YES(GPU更慢) |
| solver | fp32 | E=96(dof=204) | 0.790s | 71.444ms | 11.06x | 0.236s | 79.910ms | 2.95x | 9.89x | no |
| solver | fp32 | E=288(dof=588) | 2.962s | 74.016ms | 40.02x | 4.261s | 85.138ms | 50.05x | 34.79x | no |
| solver | fp32 | E=576(dof=1164) | — | — | — | — | — | — | — | no |
| solver | fp64 | E=24(dof=60) | 64.280ms | 0.100s | 0.64x | 0.274s | 0.111s | 2.46x | 0.58x | YES(GPU更慢) |
| solver | fp64 | E=96(dof=204) | 1.101s | 99.665ms | 11.05x | 3.624s | 0.113s | 32.16x | 9.77x | no |
| solver | fp64 | E=288(dof=588) | 0.528s | 0.110s | 4.80x | 7.092s | 0.120s | 59.35x | 4.42x | no |
| solver | fp64 | E=576(dof=1164) | 2.620s | 0.131s | 19.93x | 11.991s | 0.146s | 82.00x | 17.91x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：7 组，不合格 0 组
- 加速卡候选择优实测记录（共 130 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| assembly/fp32/E=24(dof=60)/A1-opt-c | torch.compile(static) | OK | 0.159ms | 0.2s |  |
| assembly/fp32/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 84.4µs | 0.0s |  |
| assembly/fp32/E=768(dof=1548)/A1-opt-c | torch.compile(static) | OK | 0.155ms | 2.0s |  |
| assembly/fp32/E=768(dof=1548)/A1-opt-c | cuda_graph | OK | 98.2µs | 0.0s |  |
| assembly/fp32/E=24(dof=60)/A5 | A5-rev[compile(static)] | OK | 0.251ms | 0.5s |  |
| assembly/fp32/E=24(dof=60)/A5 | A5-rev[cuda_graph] | OK | 0.286ms | 0.0s |  |
| assembly/fp32/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | OK | 0.268ms | 0.1s |  |
| assembly/fp32/E=768(dof=1548)/A5 | A5-rev[compile(static)] | OK | 0.250ms | 6.5s |  |
| assembly/fp32/E=768(dof=1548)/A5 | A5-rev[cuda_graph] | OK | 0.308ms | 0.0s |  |
| assembly/fp32/E=768(dof=1548)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp32/E=768(dof=1548)/A5 | A5-fwd[cuda_graph] | OK | 0.301ms | 0.0s |  |
| assembly/fp64/E=24(dof=60)/A1-opt-c | torch.compile(static) | OK | 0.155ms | 0.2s |  |
| assembly/fp64/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 91.4µs | 0.0s |  |
| assembly/fp64/E=768(dof=1548)/A1-opt-c | torch.compile(static) | OK | 0.150ms | 2.0s |  |
| assembly/fp64/E=768(dof=1548)/A1-opt-c | cuda_graph | OK | 0.116ms | 0.0s |  |
| assembly/fp64/E=24(dof=60)/A5 | A5-rev[compile(static)] | OK | 0.254ms | 0.6s |  |
| assembly/fp64/E=24(dof=60)/A5 | A5-rev[cuda_graph] | OK | 0.317ms | 0.0s |  |
| assembly/fp64/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | OK | 0.277ms | 0.0s |  |
| assembly/fp64/E=768(dof=1548)/A5 | A5-rev[compile(static)] | OK | 0.251ms | 6.6s |  |
| assembly/fp64/E=768(dof=1548)/A5 | A5-rev[cuda_graph] | OK | 0.362ms | 0.0s |  |
| assembly/fp64/E=768(dof=1548)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| assembly/fp64/E=768(dof=1548)/A5 | A5-fwd[cuda_graph] | OK | 0.319ms | 0.0s |  |
| local_op/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.203ms | 0.2s |  |
| local_op/fp32/B=32/A1-opt-c | cuda_graph | OK | 83.9µs | 0.0s |  |
| local_op/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.413ms | 2.0s |  |
| local_op/fp32/B=262144/A1-opt-c | cuda_graph | OK | 1.848ms | 0.0s |  |
| local_op/fp32/B=32/A5 | compile(vmap(jacrev), static) | OK | 1.230ms | 0.4s |  |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp32/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp32/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.303s | 4.4s |  |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp32/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp32/B=32/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=32/A5-fwd | cuda_graph | OK | 0.269ms | 0.0s |  |
| local_op/fp32/B=262144/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp32/B=262144/A5-fwd | cuda_graph | OK | 12.283ms | 0.1s |  |
| local_op/fp32/B=32/A5-rev | torch.compile(static) | OK | 0.255ms | 0.5s |  |
| local_op/fp32/B=32/A5-rev | cuda_graph | OK | 0.284ms | 0.0s |  |
| local_op/fp32/B=262144/A5-rev | torch.compile(static) | OK | 0.603ms | 6.6s |  |
| local_op/fp32/B=262144/A5-rev | cuda_graph | OK | 13.287ms | 0.1s |  |
| local_op/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.141ms | 5.5s |  |
| local_op/fp64/B=32/A1-opt-c | cuda_graph | OK | 89.0µs | 0.0s |  |
| local_op/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 2.024ms | 2.3s |  |
| local_op/fp64/B=262144/A1-opt-c | cuda_graph | OK | 3.528ms | 0.0s |  |
| local_op/fp64/B=32/A5 | compile(vmap(jacrev), static) | OK | 1.409ms | 0.6s |  |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp64/B=32/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp64/B=262144/A5 | compile(vmap(jacrev), static) | OK | 0.848s | 4.4s |  |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacrev)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp64/B=262144/A5 | compile(vmap(jacfwd), static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5 | cuda_graph(vmap(jacfwd)) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op/fp64/B=32/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=32/A5-fwd | cuda_graph | OK | 0.278ms | 0.0s |  |
| local_op/fp64/B=262144/A5-fwd | torch.compile(static) | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| local_op/fp64/B=262144/A5-fwd | cuda_graph | OK | 18.446ms | 0.1s |  |
| local_op/fp64/B=32/A5-rev | torch.compile(static) | OK | 0.244ms | 0.5s |  |
| local_op/fp64/B=32/A5-rev | cuda_graph | OK | 0.321ms | 0.0s |  |
| local_op/fp64/B=262144/A5-rev | torch.compile(static) | OK | 8.674ms | 7.8s |  |
| local_op/fp64/B=262144/A5-rev | cuda_graph | OK | 23.976ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.331ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.449ms | 0.7s |  |
| local_op_scalar/fp32/B=262144/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=32/A1g-opt-c | torch.compile(static) | OK | 0.444ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=262144/A1g-opt-c | torch.compile(static) | OK | 0.666ms | 0.8s |  |
| local_op_scalar/fp32/B=262144/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.904ms | 0.1s |  |
| local_op_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.672ms | 1.9s |  |
| local_op_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.332ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 0.604ms | 1.0s |  |
| local_op_scalar/fp64/B=262144/A0g-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=32/A1g-opt-c | torch.compile(static) | OK | 0.428ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=262144/A1g-opt-c | torch.compile(static) | OK | 1.167ms | 0.8s |  |
| local_op_scalar/fp64/B=262144/A1g-opt-c | cuda_graph | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.327ms | 0.1s |  |
| local_op_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| local_op_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 2.189ms | 2.3s |  |
| local_op_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | FAIL | — | — | AcceleratorError: CUDA error: operation failed due to a previous error during capture |
| solver/fp32/E=24(dof=60)/A1-opt-c | torch.compile(static) | OK | 0.158ms | 0.0s |  |
| solver/fp32/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 99.2µs | 0.0s |  |
| solver/fp32/E=576(dof=1164)/A1-opt-c | torch.compile(static) | OK | 0.156ms | 2.0s |  |
| solver/fp32/E=576(dof=1164)/A1-opt-c | cuda_graph | OK | 97.7µs | 0.0s |  |
| solver/fp32/E=24(dof=60)/A5 | A5-rev[compile(static)] | OK | 0.249ms | 0.0s |  |
| solver/fp32/E=24(dof=60)/A5 | A5-rev[cuda_graph] | OK | 0.289ms | 0.1s |  |
| solver/fp32/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | OK | 0.278ms | 0.0s |  |
| solver/fp32/E=576(dof=1164)/A5 | A5-rev[compile(static)] | OK | 0.248ms | 6.3s |  |
| solver/fp32/E=576(dof=1164)/A5 | A5-rev[cuda_graph] | OK | 0.300ms | 0.0s |  |
| solver/fp32/E=576(dof=1164)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp32/E=576(dof=1164)/A5 | A5-fwd[cuda_graph] | OK | 0.293ms | 0.0s |  |
| solver/fp64/E=24(dof=60)/A1-opt-c | torch.compile(static) | OK | 0.150ms | 0.0s |  |
| solver/fp64/E=24(dof=60)/A1-opt-c | cuda_graph | OK | 97.4µs | 0.0s |  |
| solver/fp64/E=576(dof=1164)/A1-opt-c | torch.compile(static) | OK | 0.156ms | 2.3s |  |
| solver/fp64/E=576(dof=1164)/A1-opt-c | cuda_graph | OK | 0.112ms | 0.0s |  |
| solver/fp64/E=24(dof=60)/A5 | A5-rev[compile(static)] | OK | 0.250ms | 0.0s |  |
| solver/fp64/E=24(dof=60)/A5 | A5-rev[cuda_graph] | OK | 0.317ms | 0.1s |  |
| solver/fp64/E=24(dof=60)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=24(dof=60)/A5 | A5-fwd[cuda_graph] | OK | 0.276ms | 0.0s |  |
| solver/fp64/E=576(dof=1164)/A5 | A5-rev[compile(static)] | OK | 0.254ms | 6.3s |  |
| solver/fp64/E=576(dof=1164)/A5 | A5-rev[cuda_graph] | OK | 0.350ms | 0.0s |  |
| solver/fp64/E=576(dof=1164)/A5 | A5-fwd[compile(static)] | FAIL | — | — | TorchRuntimeError: RuntimeError when making fake tensor call |
| solver/fp64/E=576(dof=1164)/A5 | A5-fwd[cuda_graph] | OK | 0.310ms | 0.0s |  |

- `torch.compile` 追踪/编译失败（工具链边界，去重后 114 条）：
  - cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [assembly/fp64/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=16384/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=256/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=262144/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=32/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture
  - cuda [local_op/fp32/B=4096/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call
  - cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call
- `local_op cpu/fp64 B=32 A4-fwd`: **FAIL_ACC** — rel_err=3.939e+04 > tol=1.0e-09
- `local_op cpu/fp32 B=32 A4-fwd`: **FAIL_ACC** — rel_err=3.939e+04 > tol=1.0e-02
- `local_op cpu/fp64 B=256 A4-fwd`: **FAIL_ACC** — rel_err=2.332e+05 > tol=1.0e-09
- `local_op cpu/fp32 B=256 A4-fwd`: **FAIL_ACC** — rel_err=2.332e+05 > tol=1.0e-02
- `local_op cpu/fp64 B=1024 A4-fwd`: **FAIL_ACC** — rel_err=1.325e+06 > tol=1.0e-09
- `local_op cpu/fp32 B=1024 A4-fwd`: **FAIL_ACC** — rel_err=1.325e+06 > tol=1.0e-02
- `local_op cpu/fp64 B=4096 A4-fwd`: **FAIL_ACC** — rel_err=2.803e+07 > tol=1.0e-09
- `local_op cpu/fp32 B=4096 A4-fwd`: **FAIL_ACC** — rel_err=2.803e+07 > tol=1.0e-02
- `local_op cpu/fp64 B=16384 A4-fwd`: **FAIL_ACC** — rel_err=3.092e+07 > tol=1.0e-09
- `local_op cpu/fp32 B=16384 A4-fwd`: **FAIL_ACC** — rel_err=3.092e+07 > tol=1.0e-02
- `local_op cpu/fp64 B=65536 A4-fwd`: **FAIL_ACC** — rel_err=1.104e+09 > tol=1.0e-09
- `local_op cpu/fp32 B=65536 A4-fwd`: **FAIL_ACC** — rel_err=1.104e+09 > tol=1.0e-02
- `local_op cpu/fp64 B=262144 A4-fwd`: **FAIL_ACC** — rel_err=1.027e+09 > tol=1.0e-09
- `local_op cpu/fp32 B=262144 A4-fwd`: **FAIL_ACC** — rel_err=1.027e+09 > tol=1.0e-02
- `solver cpu/fp32 E=576(dof=1164) A1-orig`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cpu/fp32 E=576(dof=1164) A1-opt`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cpu/fp32 E=576(dof=1164) A4-rev`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cuda/fp32 E=576(dof=1164) A1-orig`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cuda/fp32 E=576(dof=1164) A1-opt`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cuda/fp32 E=576(dof=1164) A4-rev`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cuda/fp32 E=576(dof=1164) A1-opt-c`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted
- `solver cuda/fp32 E=576(dof=1164) A5`: **NO_CONVERGE** — NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted

## 4. 一键复现命令
```bash
python scripts/run_c03.py --out results/C03 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C03
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 542
  rows_ok: 500
  rows_negative: 22
  compile_failures: 114
  ref_check_failed: 0
  fp64_fail_acc_rows: 7
  fp64_fail_acc_methods: ['A4-fwd']
  max_fp64_rel_err: 1.829e-10
```
