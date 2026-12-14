# C08 — 1D Implicit Burgers DG (Colored-Seed Assembly vs Matrix-Free GMRES) (RTX 3090 CUDA / CPU 实测)

- 仓库与固定提交：`TensorDG` @ `222292e5ff34`
- 评测框架：`adbench-3090-v2.2` | 结论：`DONE-WITH-NEGATIVE` | 总记录数：574（OK=484, 异常/负面=70）
- FP64 全方法相对解析参考最大误差：`2.647e-10`

## 摘要 / Abstract
本目录记录 `C08` 在真实 RTX 3090（sm_86，FP64 峰值约 0.56 TFLOP/s，FP32 约 35.6 TFLOP/s，TF32 已关闭）与同机 24 核 CPU 上的 A0–A5 全对照实测。FP64 为主验收线，FP32 单独成组。所有计时均为真实硬件同步后的预热+多次独立样本中位数。

This directory contains hardware-measured A0–A5 benchmarks for `C08` on an NVIDIA RTX 3090 (sm_86, FP64 peak ≈ 0.56 TFLOP/s, FP32 ≈ 35.6 TFLOP/s, TF32 disabled) and the host 24-core CPU. FP64 is the primary verification line; FP32 is reported separately.

## 案例说明
- `local_jvp`：`size=B` 为 3-单元 P2 Burgers 模板样本数（打包输入 `(B,9)` -> 中心单元残差 `(B,3)`），评测 A0–A5 方向导数、全雅科夫矩阵形式对照 `A4-Jrev`/`A5-Jrev` 及代理标量 `J=0.5*||R||^2` 正反向开销比；
- `assembly` vs `matfree_action`：`size=3*N` 为 P2 模态自由度（`N=48/384/3072/12288`，与 `benchmarks/adnum_c08.py` 一致）；`assembly` 对比 5 色×3 模态彩色种子稀疏块三对角组装，`matfree_action` 对比单次矩阵无关 JVP 作用；原仓 `BurgersImplicitOperator.jacobian` 依赖 CPU FP64 与 scipy CSR，在 CUDA 与 FP32 下如实记 `UNSUPPORTED`；
- `solver_direct` vs `solver_matfree`：`size=3*N`，完整 Crank-Nicolson 隐式 Burgers（`final_time=0.1, nsteps=round(0.1*N^1.5/0.25)`），保留矩阵形式直接求解与矩阵无关块 Jacobi 预处理 GMRES 双路径；原仓 scipy 路径在 CUDA/FP32 下如实 `UNSUPPORTED`；
- 设备端求解器判据：FP64 与原仓完全一致（Newton 残差 `max|r|<=1e-11`、上限 15 步、12 次折半线搜索；右预处理 Givens GMRES(min(40,3N)) 判据 `||b-Ax||_2 <= max(1e-10*||b||_2, 1e-13)`，最多 20 次重启，块对角解析 LU 预处理）；FP32 组放宽至 Newton `1e-4`、GMRES `rtol=1e-5, atol=1e-6` 并单列，不替代 FP64 主线验收。

## 1. 同设备 A0–A5 耗时与优化倍率

| kind | dev/dt | size | A0 | A1-orig | A1-opt* | A2(FD) | A3 | A4-best | A5-best | AD/A1opt* | AD/A1opt(eager) | A4/A3 | A5/A4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| assembly | cpu/fp32 | N=48(dof=144) | — | — | 0.511ms (A1-opt) | 11.887ms | — | 8.977ms (A4) | — (—) | 17.58x | 17.58x | — | — |
| assembly | cpu/fp32 | N=384(dof=1152) | — | — | 0.753ms (A1-opt) | 17.996ms | — | 11.996ms (A4) | — (—) | 15.93x | 15.93x | — | — |
| assembly | cpu/fp32 | N=3072(dof=9216) | — | — | 19.008ms (A1-opt) | 49.396ms | — | 7.404ms (A4) | — (—) | 0.39x | 0.39x | — | — |
| assembly | cpu/fp32 | N=12288(dof=36864) | — | — | 2.434ms (A1-opt) | 4.609ms | — | 0.315s (A4) | — (—) | 129.41x | 129.41x | — | — |
| assembly | cpu/fp64 | N=48(dof=144) | — | 1.161ms | 0.510ms (A1-opt) | 11.993ms | — | 5.496ms (A4) | — (—) | 10.77x | 10.77x | — | — |
| assembly | cpu/fp64 | N=384(dof=1152) | — | 1.758ms | 0.744ms (A1-opt) | 20.598ms | — | 12.999ms (A4) | — (—) | 17.48x | 17.48x | — | — |
| assembly | cpu/fp64 | N=3072(dof=9216) | — | 23.078ms | 25.000ms (A1-opt) | 0.180s | — | 65.369ms (A4-orig) | — (—) | 2.61x | 2.61x | — | — |
| assembly | cpu/fp64 | N=12288(dof=36864) | — | 8.914ms | 58.155ms (A1-opt) | 0.376s | — | 24.751ms (A4-orig) | — (—) | 0.43x | 0.43x | — | — |
| assembly | cuda/fp32 | N=48(dof=144) | — | — | 0.836ms (A1-opt) | 1.531ms | — | 5.770ms (A4) | 0.464ms (A5) | 0.55x | 0.55x | — | 12.45x |
| assembly | cuda/fp32 | N=384(dof=1152) | — | — | 0.846ms (A1-opt) | 1.569ms | — | 5.782ms (A4) | 0.516ms (A5) | 0.61x | 0.61x | — | 11.20x |
| assembly | cuda/fp32 | N=3072(dof=9216) | — | — | 0.858ms (A1-opt) | 1.592ms | — | 5.863ms (A4) | 0.493ms (A5) | 0.57x | 0.57x | — | 11.90x |
| assembly | cuda/fp32 | N=12288(dof=36864) | — | — | 0.876ms (A1-opt) | 1.549ms | — | 5.893ms (A4) | 0.493ms (A5) | 0.56x | 0.56x | — | 11.95x |
| assembly | cuda/fp64 | N=48(dof=144) | — | — | 0.839ms (A1-opt) | 1.542ms | — | 5.665ms (A4) | 0.469ms (A5) | 0.56x | 0.56x | — | 12.08x |
| assembly | cuda/fp64 | N=384(dof=1152) | — | — | 0.845ms (A1-opt) | 1.554ms | — | 6.041ms (A4) | 0.490ms (A5) | 0.58x | 0.58x | — | 12.32x |
| assembly | cuda/fp64 | N=3072(dof=9216) | — | — | 0.856ms (A1-opt) | 1.606ms | — | 5.750ms (A4) | 0.674ms (A5) | 0.79x | 0.79x | — | 8.53x |
| assembly | cuda/fp64 | N=12288(dof=36864) | — | — | 0.864ms (A1-opt) | 2.777ms | — | 5.938ms (A4) | 0.968ms (A5) | 1.12x | 1.12x | — | 6.13x |
| local_jvp | cpu/fp32 | B=32 | 0.331ms | — | 0.573ms (A1-opt) | 0.932ms | 0.186s | 2.512ms (A4-Jrev) | — (—) | 4.39x | 4.39x | 74.1x | — |
| local_jvp | cpu/fp32 | B=256 | 0.359ms | — | 0.623ms (A1-opt) | 1.025ms | 1.513s | 2.998ms (A4-Jrev) | — (—) | 4.81x | 4.81x | 504.7x | — |
| local_jvp | cpu/fp32 | B=1024 | 0.428ms | — | 0.772ms (A1-opt) | 1.250ms | 6.042s | 4.780ms (A4-Jrev) | — (—) | 6.19x | 6.19x | 1263.8x | — |
| local_jvp | cpu/fp32 | B=4096 | 1.044ms | — | 1.301ms (A1-opt) | 50.057ms | 24.241s | 62.566ms (A4) | — (—) | 48.10x | 48.10x | 387.4x | — |
| local_jvp | cpu/fp32 | B=16384 | 1.531ms | — | 2.767ms (A1-opt) | — | 95.956s | 0.353s (A4) | — (—) | 127.56x | 127.56x | 271.8x | — |
| local_jvp | cpu/fp32 | B=65536 | 0.232s | — | 9.339ms (A1-opt) | 6.446ms | 383.772s | 26.329ms (A4-Jrev) | — (—) | 2.82x | 2.82x | 14576.0x | — |
| local_jvp | cpu/fp32 | B=262144 | 0.148s | — | 0.443s (A1-opt) | 0.608s | 1546.250s | 54.681ms (A4) | — (—) | 0.12x | 0.12x | 28277.6x | — |
| local_jvp | cpu/fp64 | B=32 | 0.316ms | — | 0.576ms (A1-opt) | 0.880ms | 0.177s | 2.484ms (A4-Jrev) | — (—) | 4.32x | 4.32x | 71.2x | — |
| local_jvp | cpu/fp64 | B=256 | 0.377ms | — | 0.661ms (A1-opt) | 1.010ms | 1.449s | 3.298ms (A4-Jrev) | — (—) | 4.99x | 4.99x | 439.3x | — |
| local_jvp | cpu/fp64 | B=1024 | 0.418ms | — | 0.784ms (A1-opt) | 1.245ms | 5.809s | 9.341ms (A4) | — (—) | 11.91x | 11.91x | 621.9x | — |
| local_jvp | cpu/fp64 | B=4096 | 0.713ms | — | 1.382ms (A1-opt) | 47.929ms | 23.371s | 72.173ms (A4) | — (—) | 52.24x | 52.24x | 323.8x | — |
| local_jvp | cpu/fp64 | B=16384 | 1.638ms | — | 41.501ms (A1-opt) | 0.180s | 92.736s | 0.375s (A4) | — (—) | 9.04x | 9.04x | 247.2x | — |
| local_jvp | cpu/fp64 | B=65536 | 0.216s | — | 0.521s (A1-opt) | 10.353ms | 369.386s | 0.874s (A4) | — (—) | 1.68x | 1.68x | 422.6x | — |
| local_jvp | cpu/fp64 | B=262144 | 0.240s | — | 26.368ms (A1-opt) | — | 1481.152s | 1.005s (A4) | — (—) | 38.12x | 38.12x | 1473.4x | — |
| local_jvp | cuda/fp32 | B=32 | 0.604ms | — | 0.138ms (A1-opt-c) | 1.506ms | 0.256s | 4.339ms (A4-Jrev) | 0.196ms (A5) | 1.42x | 0.17x | 59.1x | 22.13x |
| local_jvp | cuda/fp32 | B=256 | 0.600ms | — | 0.145ms (A1-opt-c) | 1.498ms | 2.055s | 7.337ms (A4-Jrev) | 0.206ms (A5) | 1.42x | 0.18x | 280.1x | 35.67x |
| local_jvp | cuda/fp32 | B=1024 | 0.601ms | — | 0.145ms (A1-opt-c) | 1.503ms | 8.184s | 5.099ms (A4-Jrev) | 0.192ms (A5) | 1.33x | 0.17x | 1605.1x | 26.50x |
| local_jvp | cuda/fp32 | B=4096 | 0.628ms | — | 0.192ms (A1-opt-c) | 1.557ms | 32.693s | 7.564ms (A4-Jrev) | 0.204ms (A5) | 1.06x | 0.17x | 4322.3x | 37.02x |
| local_jvp | cuda/fp32 | B=16384 | 0.647ms | — | 0.160ms (A1-opt-c) | — | 132.350s | 7.829ms (A4-Jrev) | 0.199ms (A5) | 1.24x | 0.17x | 16905.6x | 39.38x |
| local_jvp | cuda/fp32 | B=65536 | 0.613ms | — | 0.229ms (A1-opt-c) | 1.529ms | 534.314s | 7.838ms (A4-Jrev) | 0.206ms (A5) | 0.90x | 0.18x | 68168.6x | 38.12x |
| local_jvp | cuda/fp32 | B=262144 | 0.603ms | — | 0.270ms (A1-opt-c) | 1.547ms | 2127.603s | 8.143ms (A4-Jrev) | 0.226ms (A5) | 0.84x | 0.19x | 261284.8x | 35.96x |
| local_jvp | cuda/fp64 | B=32 | 0.595ms | — | 0.219ms (A1-opt-c) | 1.496ms | 0.252s | 3.591ms (A4-Jrev) | 0.189ms (A5) | 0.86x | 0.16x | 70.3x | 19.00x |
| local_jvp | cuda/fp64 | B=256 | 0.592ms | — | 0.188ms (A1-opt-c) | 1.507ms | 2.005s | 4.934ms (A4-Jrev) | 0.191ms (A5) | 1.01x | 0.16x | 406.3x | 25.86x |
| local_jvp | cuda/fp64 | B=1024 | 0.812ms | — | 0.207ms (A1-opt-c) | 1.504ms | 8.041s | 7.647ms (A4-Jrev) | 0.193ms (A5) | 0.93x | 0.17x | 1051.5x | 39.69x |
| local_jvp | cuda/fp64 | B=4096 | 0.593ms | — | 0.250ms (A1-opt-c) | 1.548ms | 31.944s | 7.566ms (A4-Jrev) | 0.192ms (A5) | 0.77x | 0.17x | 4222.0x | 39.34x |
| local_jvp | cuda/fp64 | B=16384 | 0.648ms | — | 0.261ms (A1-opt-c) | 1.520ms | 131.693s | 7.152ms (A4-Jrev) | 0.202ms (A5) | 0.77x | 0.17x | 18412.2x | 35.45x |
| local_jvp | cuda/fp64 | B=65536 | 1.193ms | — | 0.699ms (A1-opt-c) | 2.683ms | 523.999s | 5.079ms (A4-Jrev) | 0.215ms (A5) | 0.31x | 0.10x | 103176.5x | 23.60x |
| local_jvp | cuda/fp64 | B=262144 | 4.140ms | — | 2.123ms (A1-opt-c) | — | 2112.381s | 7.041ms (A4-Jrev) | 0.479ms (A5) | 0.23x | 0.06x | 300016.0x | 14.70x |
| local_jvp_scalar | cpu/fp32 | B=32 | 0.387ms | — | — | — | — | 1.443ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.412ms | — | — | — | — | 1.622ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.497ms | — | — | — | — | 1.848ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.793ms | — | — | — | — | 32.126ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 79.991ms | — | — | — | — | 5.091ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 2.586ms | — | — | — | — | 8.794ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 0.263s | — | — | — | — | 24.029ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.348ms | — | — | — | — | 1.392ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.396ms | — | — | — | — | 1.603ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.581ms | — | — | — | — | 2.060ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.968ms | — | — | — | — | 40.995ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 1.737ms | — | — | — | — | 6.117ms (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.260s | — | — | — | — | 0.894s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.269s | — | — | — | — | 0.848s (A4g-rev) | — (—) | — | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.663ms | — | — | — | — | 4.824ms (A4g-rev) | 0.190ms (A5g-rev) | — | — | — | 25.42x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.664ms | — | — | — | — | 4.653ms (A4g-rev) | 0.201ms (A5g-rev) | — | — | — | 23.14x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.667ms | — | — | — | — | 4.837ms (A4g-rev) | 0.197ms (A5g-rev) | — | — | — | 24.56x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.683ms | — | — | — | — | 4.954ms (A4g-rev) | 0.230ms (A5g-rev) | — | — | — | 21.53x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.678ms | — | — | — | — | 5.241ms (A4g-rev) | 0.218ms (A5g-rev) | — | — | — | 24.09x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.673ms | — | — | — | — | 4.978ms (A4g-rev) | 0.326ms (A5g-rev) | — | — | — | 15.25x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.684ms | — | — | — | — | 4.633ms (A4g-rev) | 0.971ms (A5g-rev) | — | — | — | 4.77x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.666ms | — | — | — | — | 3.305ms (A4g-rev) | 0.256ms (A5g-rev) | — | — | — | 12.89x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.663ms | — | — | — | — | 4.730ms (A4g-rev) | 0.255ms (A5g-rev) | — | — | — | 18.54x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.669ms | — | — | — | — | 3.133ms (A4g-rev) | 0.271ms (A5g-rev) | — | — | — | 11.55x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.679ms | — | — | — | — | 4.904ms (A4g-rev) | 0.320ms (A5g-rev) | — | — | — | 15.31x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.677ms | — | — | — | — | 4.699ms (A4g-rev) | 0.559ms (A5g-rev) | — | — | — | 8.41x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 1.258ms | — | — | — | — | 2.428ms (A4g-rev) | 1.464ms (A5g-rev) | — | — | — | 1.66x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 4.210ms | — | — | — | — | 6.685ms (A4g-rev) | 3.098ms (A5g-rev) | — | — | — | 2.16x |
| matfree_action | cpu/fp32 | N=48(dof=144) | 0.262ms | — | 0.386ms (A1-opt) | 0.621ms | — | 4.162ms (A4) | — (—) | 10.77x | 10.77x | — | — |
| matfree_action | cpu/fp32 | N=384(dof=1152) | 0.297ms | — | 0.444ms (A1-opt) | 0.697ms | — | 4.500ms (A4) | — (—) | 10.13x | 10.13x | — | — |
| matfree_action | cpu/fp32 | N=3072(dof=9216) | 0.492ms | — | 0.773ms (A1-opt) | — | — | 5.161ms (A4) | — (—) | 6.68x | 6.68x | — | — |
| matfree_action | cpu/fp32 | N=12288(dof=36864) | 62.012ms | — | 62.998ms (A1-opt) | — | — | 0.205s (A4) | — (—) | 3.25x | 3.25x | — | — |
| matfree_action | cpu/fp64 | N=48(dof=144) | 0.253ms | — | 0.398ms (A1-opt) | 0.593ms | — | 4.379ms (A4) | — (—) | 11.00x | 11.00x | — | — |
| matfree_action | cpu/fp64 | N=384(dof=1152) | 0.282ms | — | 0.448ms (A1-opt) | 1.008ms | — | 4.586ms (A4) | — (—) | 10.24x | 10.24x | — | — |
| matfree_action | cpu/fp64 | N=3072(dof=9216) | 0.516ms | — | 0.807ms (A1-opt) | 1.191ms | — | 5.523ms (A4) | — (—) | 6.84x | 6.84x | — | — |
| matfree_action | cpu/fp64 | N=12288(dof=36864) | 63.995ms | — | 67.999ms (A1-opt) | 0.186s | — | 8.021ms (A4) | — (—) | 0.12x | 0.12x | — | — |
| matfree_action | cuda/fp32 | N=48(dof=144) | 0.446ms | — | 0.743ms (A1-opt) | 1.057ms | — | 5.214ms (A4) | 0.391ms (A5) | 0.53x | 0.53x | — | 13.33x |
| matfree_action | cuda/fp32 | N=384(dof=1152) | 0.460ms | — | 0.789ms (A1-opt) | 1.068ms | — | 5.281ms (A4) | 0.394ms (A5) | 0.50x | 0.50x | — | 13.41x |
| matfree_action | cuda/fp32 | N=3072(dof=9216) | 0.473ms | — | 0.761ms (A1-opt) | — | — | 5.367ms (A4) | 0.399ms (A5) | 0.52x | 0.52x | — | 13.45x |
| matfree_action | cuda/fp32 | N=12288(dof=36864) | 0.444ms | — | 0.742ms (A1-opt) | — | — | 5.141ms (A4) | 0.401ms (A5) | 0.54x | 0.54x | — | 12.82x |
| matfree_action | cuda/fp64 | N=48(dof=144) | 0.448ms | — | 0.760ms (A1-opt) | 1.028ms | — | 5.154ms (A4) | 0.395ms (A5) | 0.52x | 0.52x | — | 13.04x |
| matfree_action | cuda/fp64 | N=384(dof=1152) | 0.448ms | — | 0.746ms (A1-opt) | 1.039ms | — | 5.062ms (A4) | 0.403ms (A5) | 0.54x | 0.54x | — | 12.55x |
| matfree_action | cuda/fp64 | N=3072(dof=9216) | 0.466ms | — | 0.752ms (A1-opt) | 1.048ms | — | 5.163ms (A4) | 0.539ms (A5) | 0.72x | 0.72x | — | 9.57x |
| matfree_action | cuda/fp64 | N=12288(dof=36864) | 0.459ms | — | 0.757ms (A1-opt) | 1.064ms | — | 5.422ms (A4) | 0.404ms (A5) | 0.53x | 0.53x | — | 13.43x |
| solver_direct | cpu/fp32 | N=16(dof=48,steps=26) | — | — | 50.373ms (A1-opt) | — | — | 0.162s (A4) | — (—) | 3.21x | 3.21x | — | — |
| solver_direct | cpu/fp32 | N=32(dof=96,steps=72) | — | — | 0.163s (A1-opt) | — | — | 0.751s (A4) | — (—) | 4.60x | 4.60x | — | — |
| solver_direct | cpu/fp32 | N=64(dof=192,steps=205) | — | — | 1.814s (A1-opt) | — | — | 5.776s (A4) | — (—) | 3.18x | 3.18x | — | — |
| solver_direct | cpu/fp64 | N=16(dof=48,steps=26) | — | 0.124s | 89.081ms (A1-opt) | — | — | 0.328s (A4) | — (—) | 3.68x | 3.68x | — | — |
| solver_direct | cpu/fp64 | N=32(dof=96,steps=72) | — | 0.371s | 0.271s (A1-opt) | — | — | 1.487s (A4) | — (—) | 5.49x | 5.49x | — | — |
| solver_direct | cpu/fp64 | N=64(dof=192,steps=205) | — | 1.127s | 16.545s (A1-opt) | — | — | 5.839s (A4-orig) | — (—) | 0.35x | 0.35x | — | — |
| solver_direct | cuda/fp32 | N=16(dof=48,steps=26) | — | — | 86.482ms (A1-opt) | — | — | 0.216s (A4) | 77.239ms (A5) | 0.89x | 0.89x | — | 2.80x |
| solver_direct | cuda/fp32 | N=32(dof=96,steps=72) | — | — | 0.239s (A1-opt) | — | — | 0.601s (A4) | 0.225s (A5) | 0.94x | 0.94x | — | 2.68x |
| solver_direct | cuda/fp32 | N=64(dof=192,steps=205) | — | — | 0.729s (A1-opt) | — | — | 1.814s (A4) | 0.673s (A5) | 0.92x | 0.92x | — | 2.70x |
| solver_direct | cuda/fp64 | N=16(dof=48,steps=26) | — | — | 0.146s (A1-opt) | — | — | 0.411s (A4) | 0.135s (A5) | 0.92x | 0.92x | — | 3.05x |
| solver_direct | cuda/fp64 | N=32(dof=96,steps=72) | — | — | 0.424s (A1-opt) | — | — | 1.135s (A4) | 0.394s (A5) | 0.93x | 0.93x | — | 2.88x |
| solver_direct | cuda/fp64 | N=64(dof=192,steps=205) | — | — | 1.406s (A1-opt) | — | — | 3.513s (A4) | 1.288s (A5) | 0.92x | 0.92x | — | 2.73x |
| solver_matfree | cpu/fp32 | N=16(dof=48,steps=26) | — | — | 0.106s (A1-opt) | 0.131s | — | 0.675s (A4) | — (—) | 6.37x | 6.37x | — | — |
| solver_matfree | cpu/fp32 | N=32(dof=96,steps=72) | — | — | 0.640s (A1-opt) | 0.678s | — | 2.003s (A4) | — (—) | 3.13x | 3.13x | — | — |
| solver_matfree | cpu/fp32 | N=64(dof=192,steps=205) | — | — | 1.937s (A1-opt) | 2.117s | — | 5.898s (A4) | — (—) | 3.04x | 3.04x | — | — |
| solver_matfree | cpu/fp64 | N=16(dof=48,steps=26) | — | 0.243s | 0.337s (A1-opt) | 0.387s | — | 1.893s (A4) | — (—) | 5.61x | 5.61x | — | — |
| solver_matfree | cpu/fp64 | N=32(dof=96,steps=72) | — | 0.926s | 1.426s (A1-opt) | 1.812s | — | 5.777s (A4) | — (—) | 4.05x | 4.05x | — | — |
| solver_matfree | cpu/fp64 | N=64(dof=192,steps=205) | — | 3.190s | 4.143s (A1-opt) | 5.524s | — | 14.800s (A4) | — (—) | 3.57x | 3.57x | — | — |
| solver_matfree | cuda/fp32 | N=16(dof=48,steps=26) | — | — | 0.231s (A1-opt) | 0.276s | — | 0.924s (A4) | 0.185s (A5) | 0.80x | 0.80x | — | 5.00x |
| solver_matfree | cuda/fp32 | N=32(dof=96,steps=72) | — | — | 0.566s (A1-opt) | 0.702s | — | 2.263s (A4) | 0.467s (A5) | 0.83x | 0.83x | — | 4.85x |
| solver_matfree | cuda/fp32 | N=64(dof=192,steps=205) | — | — | 1.626s (A1-opt) | 1.964s | — | 6.239s (A4) | 1.355s (A5) | 0.83x | 0.83x | — | 4.60x |
| solver_matfree | cuda/fp64 | N=16(dof=48,steps=26) | — | — | 0.595s (A1-opt) | 0.748s | — | 2.555s (A4) | 0.482s (A5) | 0.81x | 0.81x | — | 5.30x |
| solver_matfree | cuda/fp64 | N=32(dof=96,steps=72) | — | — | 1.554s (A1-opt) | 2.008s | — | 6.423s (A4) | 1.209s (A5) | 0.78x | 0.78x | — | 5.31x |
| solver_matfree | cuda/fp64 | N=64(dof=192,steps=205) | — | — | 3.836s (A1-opt) | 5.667s | — | 15.705s (A4) | 3.052s (A5) | 0.80x | 0.80x | — | 5.15x |

### 1b. 标量目标一阶正反向开销比 `(T_f+T_b)/T_0`

| kind | dev/dt | size | A0g(eager) | A4g-rev | eager比 | A0g-c | A5g-rev | 加速比(A5g/A0g-c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| local_jvp_scalar | cpu/fp32 | B=32 | 0.387ms | 1.443ms | 3.73x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=256 | 0.412ms | 1.622ms | 3.94x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=1024 | 0.497ms | 1.848ms | 3.72x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=4096 | 0.793ms | 32.126ms | 40.54x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=16384 | 79.991ms | 5.091ms | 0.06x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=65536 | 2.586ms | 8.794ms | 3.40x | — | — | — |
| local_jvp_scalar | cpu/fp32 | B=262144 | 0.263s | 24.029ms | 0.09x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=32 | 0.348ms | 1.392ms | 4.00x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=256 | 0.396ms | 1.603ms | 4.05x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=1024 | 0.581ms | 2.060ms | 3.55x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=4096 | 0.968ms | 40.995ms | 42.33x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=16384 | 1.737ms | 6.117ms | 3.52x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=65536 | 0.260s | 0.894s | 3.43x | — | — | — |
| local_jvp_scalar | cpu/fp64 | B=262144 | 0.269s | 0.848s | 3.15x | — | — | — |
| local_jvp_scalar | cuda/fp32 | B=32 | 0.663ms | 4.824ms | 7.27x | 76.6µs | 0.190ms | 2.48x |
| local_jvp_scalar | cuda/fp32 | B=256 | 0.664ms | 4.653ms | 7.00x | 80.3µs | 0.201ms | 2.50x |
| local_jvp_scalar | cuda/fp32 | B=1024 | 0.667ms | 4.837ms | 7.26x | 79.4µs | 0.197ms | 2.48x |
| local_jvp_scalar | cuda/fp32 | B=4096 | 0.683ms | 4.954ms | 7.26x | 0.103ms | 0.230ms | 2.23x |
| local_jvp_scalar | cuda/fp32 | B=16384 | 0.678ms | 5.241ms | 7.73x | 89.4µs | 0.218ms | 2.43x |
| local_jvp_scalar | cuda/fp32 | B=65536 | 0.673ms | 4.978ms | 7.40x | 0.137ms | 0.326ms | 2.38x |
| local_jvp_scalar | cuda/fp32 | B=262144 | 0.684ms | 4.633ms | 6.77x | 0.280ms | 0.971ms | 3.47x |
| local_jvp_scalar | cuda/fp64 | B=32 | 0.666ms | 3.305ms | 4.96x | 0.118ms | 0.256ms | 2.17x |
| local_jvp_scalar | cuda/fp64 | B=256 | 0.663ms | 4.730ms | 7.14x | 0.103ms | 0.255ms | 2.48x |
| local_jvp_scalar | cuda/fp64 | B=1024 | 0.669ms | 3.133ms | 4.69x | 0.111ms | 0.271ms | 2.44x |
| local_jvp_scalar | cuda/fp64 | B=4096 | 0.679ms | 4.904ms | 7.23x | 0.164ms | 0.320ms | 1.95x |
| local_jvp_scalar | cuda/fp64 | B=16384 | 0.677ms | 4.699ms | 6.94x | 0.275ms | 0.559ms | 2.03x |
| local_jvp_scalar | cuda/fp64 | B=65536 | 1.258ms | 2.428ms | 1.93x | 0.512ms | 1.464ms | 2.86x |
| local_jvp_scalar | cuda/fp64 | B=262144 | 4.210ms | 6.685ms | 1.59x | 1.561ms | 3.098ms | 1.99x |

## 2. 跨设备对照（CPU vs CUDA，含性能反转标注）

| kind | dt | size | CPU A1-opt | CUDA A1-opt | CPU→CUDA A1加速 | CPU AD-best | CUDA AD-best | CPU→CUDA AD加速 | CUDA-AD vs CPU-A1 | 反转? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| assembly | fp32 | N=48(dof=144) | 0.511ms | 0.836ms | 0.61x | 8.977ms | 0.464ms | 19.36x | 1.10x | no |
| assembly | fp32 | N=384(dof=1152) | 0.753ms | 0.846ms | 0.89x | 11.996ms | 0.516ms | 23.24x | 1.46x | no |
| assembly | fp32 | N=3072(dof=9216) | 19.008ms | 0.858ms | 22.15x | 7.404ms | 0.493ms | 15.03x | 38.57x | no |
| assembly | fp32 | N=12288(dof=36864) | 2.434ms | 0.876ms | 2.78x | 0.315s | 0.493ms | 638.89x | 4.94x | no |
| assembly | fp64 | N=48(dof=144) | 0.510ms | 0.839ms | 0.61x | 5.496ms | 0.469ms | 11.72x | 1.09x | no |
| assembly | fp64 | N=384(dof=1152) | 0.744ms | 0.845ms | 0.88x | 12.999ms | 0.490ms | 26.51x | 1.52x | no |
| assembly | fp64 | N=3072(dof=9216) | 25.000ms | 0.856ms | 29.20x | 65.369ms | 0.674ms | 96.97x | 37.09x | no |
| assembly | fp64 | N=12288(dof=36864) | 58.155ms | 0.864ms | 67.31x | 24.751ms | 0.968ms | 25.57x | 60.08x | no |
| local_jvp | fp32 | B=32 | 0.573ms | 0.138ms | 4.14x | 2.512ms | 0.196ms | 12.81x | 2.92x | no |
| local_jvp | fp32 | B=256 | 0.623ms | 0.145ms | 4.29x | 2.998ms | 0.206ms | 14.57x | 3.03x | no |
| local_jvp | fp32 | B=1024 | 0.772ms | 0.145ms | 5.33x | 4.780ms | 0.192ms | 24.85x | 4.01x | no |
| local_jvp | fp32 | B=4096 | 1.301ms | 0.192ms | 6.78x | 62.566ms | 0.204ms | 306.27x | 6.37x | no |
| local_jvp | fp32 | B=16384 | 2.767ms | 0.160ms | 17.32x | 0.353s | 0.199ms | 1775.45x | 13.92x | no |
| local_jvp | fp32 | B=65536 | 9.339ms | 0.229ms | 40.69x | 26.329ms | 0.206ms | 128.06x | 45.42x | no |
| local_jvp | fp32 | B=262144 | 0.443s | 0.270ms | 1639.52x | 54.681ms | 0.226ms | 241.50x | 1956.53x | no |
| local_jvp | fp64 | B=32 | 0.576ms | 0.219ms | 2.63x | 2.484ms | 0.189ms | 13.14x | 3.04x | no |
| local_jvp | fp64 | B=256 | 0.661ms | 0.188ms | 3.52x | 3.298ms | 0.191ms | 17.29x | 3.46x | no |
| local_jvp | fp64 | B=1024 | 0.784ms | 0.207ms | 3.79x | 9.341ms | 0.193ms | 48.48x | 4.07x | no |
| local_jvp | fp64 | B=4096 | 1.382ms | 0.250ms | 5.52x | 72.173ms | 0.192ms | 375.23x | 7.18x | no |
| local_jvp | fp64 | B=16384 | 41.501ms | 0.261ms | 158.81x | 0.375s | 0.202ms | 1858.84x | 205.67x | no |
| local_jvp | fp64 | B=65536 | 0.521s | 0.699ms | 745.46x | 0.874s | 0.215ms | 4061.45x | 2420.63x | no |
| local_jvp | fp64 | B=262144 | 26.368ms | 2.123ms | 12.42x | 1.005s | 0.479ms | 2098.14x | 55.04x | no |
| local_jvp_scalar | fp32 | B=32 | — | — | — | 1.443ms | 0.190ms | 7.60x | — | no |
| local_jvp_scalar | fp32 | B=256 | — | — | — | 1.622ms | 0.201ms | 8.07x | — | no |
| local_jvp_scalar | fp32 | B=1024 | — | — | — | 1.848ms | 0.197ms | 9.39x | — | no |
| local_jvp_scalar | fp32 | B=4096 | — | — | — | 32.126ms | 0.230ms | 139.65x | — | no |
| local_jvp_scalar | fp32 | B=16384 | — | — | — | 5.091ms | 0.218ms | 23.40x | — | no |
| local_jvp_scalar | fp32 | B=65536 | — | — | — | 8.794ms | 0.326ms | 26.94x | — | no |
| local_jvp_scalar | fp32 | B=262144 | — | — | — | 24.029ms | 0.971ms | 24.76x | — | no |
| local_jvp_scalar | fp64 | B=32 | — | — | — | 1.392ms | 0.256ms | 5.43x | — | no |
| local_jvp_scalar | fp64 | B=256 | — | — | — | 1.603ms | 0.255ms | 6.28x | — | no |
| local_jvp_scalar | fp64 | B=1024 | — | — | — | 2.060ms | 0.271ms | 7.59x | — | no |
| local_jvp_scalar | fp64 | B=4096 | — | — | — | 40.995ms | 0.320ms | 127.99x | — | no |
| local_jvp_scalar | fp64 | B=16384 | — | — | — | 6.117ms | 0.559ms | 10.95x | — | no |
| local_jvp_scalar | fp64 | B=65536 | — | — | — | 0.894s | 1.464ms | 610.40x | — | no |
| local_jvp_scalar | fp64 | B=262144 | — | — | — | 0.848s | 3.098ms | 273.76x | — | no |
| matfree_action | fp32 | N=48(dof=144) | 0.386ms | 0.743ms | 0.52x | 4.162ms | 0.391ms | 10.64x | 0.99x | YES(GPU更慢) |
| matfree_action | fp32 | N=384(dof=1152) | 0.444ms | 0.789ms | 0.56x | 4.500ms | 0.394ms | 11.43x | 1.13x | no |
| matfree_action | fp32 | N=3072(dof=9216) | 0.773ms | 0.761ms | 1.02x | 5.161ms | 0.399ms | 12.93x | 1.94x | no |
| matfree_action | fp32 | N=12288(dof=36864) | 62.998ms | 0.742ms | 84.91x | 0.205s | 0.401ms | 511.08x | 157.07x | no |
| matfree_action | fp64 | N=48(dof=144) | 0.398ms | 0.760ms | 0.52x | 4.379ms | 0.395ms | 11.08x | 1.01x | no |
| matfree_action | fp64 | N=384(dof=1152) | 0.448ms | 0.746ms | 0.60x | 4.586ms | 0.403ms | 11.37x | 1.11x | no |
| matfree_action | fp64 | N=3072(dof=9216) | 0.807ms | 0.752ms | 1.07x | 5.523ms | 0.539ms | 10.24x | 1.50x | no |
| matfree_action | fp64 | N=12288(dof=36864) | 67.999ms | 0.757ms | 89.86x | 8.021ms | 0.404ms | 19.87x | 168.45x | no |
| solver_direct | fp32 | N=16(dof=48,steps=26) | 50.373ms | 86.482ms | 0.58x | 0.162s | 77.239ms | 2.09x | 0.65x | YES(GPU更慢) |
| solver_direct | fp32 | N=32(dof=96,steps=72) | 0.163s | 0.239s | 0.68x | 0.751s | 0.225s | 3.34x | 0.73x | YES(GPU更慢) |
| solver_direct | fp32 | N=64(dof=192,steps=205) | 1.814s | 0.729s | 2.49x | 5.776s | 0.673s | 8.59x | 2.70x | no |
| solver_direct | fp64 | N=16(dof=48,steps=26) | 89.081ms | 0.146s | 0.61x | 0.328s | 0.135s | 2.44x | 0.66x | YES(GPU更慢) |
| solver_direct | fp64 | N=32(dof=96,steps=72) | 0.271s | 0.424s | 0.64x | 1.487s | 0.394s | 3.77x | 0.69x | YES(GPU更慢) |
| solver_direct | fp64 | N=64(dof=192,steps=205) | 16.545s | 1.406s | 11.77x | 5.839s | 1.288s | 4.53x | 12.85x | no |
| solver_matfree | fp32 | N=16(dof=48,steps=26) | 0.106s | 0.231s | 0.46x | 0.675s | 0.185s | 3.65x | 0.57x | YES(GPU更慢) |
| solver_matfree | fp32 | N=32(dof=96,steps=72) | 0.640s | 0.566s | 1.13x | 2.003s | 0.467s | 4.29x | 1.37x | no |
| solver_matfree | fp32 | N=64(dof=192,steps=205) | 1.937s | 1.626s | 1.19x | 5.898s | 1.355s | 4.35x | 1.43x | no |
| solver_matfree | fp64 | N=16(dof=48,steps=26) | 0.337s | 0.595s | 0.57x | 1.893s | 0.482s | 3.92x | 0.70x | YES(GPU更慢) |
| solver_matfree | fp64 | N=32(dof=96,steps=72) | 1.426s | 1.554s | 0.92x | 5.777s | 1.209s | 4.78x | 1.18x | no |
| solver_matfree | fp64 | N=64(dof=192,steps=205) | 4.143s | 3.836s | 1.08x | 14.800s | 3.052s | 4.85x | 1.36x | no |

## 3. 数值一致性与负面结果边界

- 参考值自检（A1-opt 对 A1-orig / 有限差分，CPU FP64）：11 组，不合格 0 组
- 加速卡候选择优实测记录（共 70 组，按末档与首档展示，全量见 `results.json`）：

| slot | candidate | status | probe | setup | note |
|---|---|---|---:|---:|---|
| local_jvp/fp32/B=32/A1-opt-c | torch.compile(static) | OK | 0.230ms | 0.2s |  |
| local_jvp/fp32/B=32/A1-opt-c | cuda_graph | OK | 0.136ms | 0.0s |  |
| local_jvp/fp32/B=262144/A1-opt-c | torch.compile(static) | OK | 0.264ms | 1.7s |  |
| local_jvp/fp32/B=262144/A1-opt-c | cuda_graph | OK | 0.570ms | 0.0s |  |
| local_jvp/fp32/B=32/A5 | torch.compile(static) | OK | 0.179ms | 0.4s |  |
| local_jvp/fp32/B=32/A5 | cuda_graph | OK | 0.228ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5 | torch.compile(static) | OK | 0.230ms | 3.4s |  |
| local_jvp/fp32/B=262144/A5 | cuda_graph | OK | 1.336ms | 0.1s |  |
| local_jvp/fp32/B=32/A5-Jrev | torch.compile(static) | OK | 0.323ms | 0.5s |  |
| local_jvp/fp32/B=32/A5-Jrev | cuda_graph | OK | 0.201ms | 0.0s |  |
| local_jvp/fp32/B=262144/A5-Jrev | torch.compile(static) | OK | 0.833ms | 4.1s |  |
| local_jvp/fp32/B=262144/A5-Jrev | cuda_graph | OK | 2.650ms | 0.0s |  |
| local_jvp/fp64/B=32/A1-opt-c | torch.compile(static) | OK | 0.227ms | 2.9s |  |
| local_jvp/fp64/B=32/A1-opt-c | cuda_graph | OK | 0.223ms | 0.0s |  |
| local_jvp/fp64/B=262144/A1-opt-c | torch.compile(static) | OK | 2.275ms | 1.9s |  |
| local_jvp/fp64/B=262144/A1-opt-c | cuda_graph | OK | 7.428ms | 0.0s |  |
| local_jvp/fp64/B=32/A5 | torch.compile(static) | OK | 0.182ms | 0.5s |  |
| local_jvp/fp64/B=32/A5 | cuda_graph | OK | 0.236ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5 | torch.compile(static) | OK | 0.481ms | 2.7s |  |
| local_jvp/fp64/B=262144/A5 | cuda_graph | OK | 2.569ms | 0.1s |  |
| local_jvp/fp64/B=32/A5-Jrev | torch.compile(static) | OK | 0.328ms | 0.6s |  |
| local_jvp/fp64/B=32/A5-Jrev | cuda_graph | OK | 0.223ms | 0.0s |  |
| local_jvp/fp64/B=262144/A5-Jrev | torch.compile(static) | OK | 2.868ms | 4.4s |  |
| local_jvp/fp64/B=262144/A5-Jrev | cuda_graph | OK | 5.299ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | torch.compile(static) | OK | 0.227ms | 0.1s |  |
| local_jvp_scalar/fp32/B=32/A0g-c | cuda_graph | OK | 75.3µs | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | torch.compile(static) | OK | 0.266ms | 1.9s |  |
| local_jvp_scalar/fp32/B=262144/A0g-c | cuda_graph | OK | 0.345ms | 0.0s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 0.835ms | 0.2s |  |
| local_jvp_scalar/fp32/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.190ms | 0.0s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.258ms | 2.9s |  |
| local_jvp_scalar/fp32/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.981ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | torch.compile(static) | OK | 0.223ms | 0.1s |  |
| local_jvp_scalar/fp64/B=32/A0g-c | cuda_graph | OK | 0.117ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | torch.compile(static) | OK | 1.558ms | 1.9s |  |
| local_jvp_scalar/fp64/B=262144/A0g-c | cuda_graph | OK | 4.152ms | 0.0s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | torch.compile(static)+autograd.grad | OK | 1.427ms | 0.2s |  |
| local_jvp_scalar/fp64/B=32/A5g-rev | cuda_graph(fwd+bwd) | OK | 0.254ms | 0.0s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | torch.compile(static)+autograd.grad | OK | 3.220ms | 3.1s |  |
| local_jvp_scalar/fp64/B=262144/A5g-rev | cuda_graph(fwd+bwd) | OK | 5.916ms | 0.0s |  |

- `local_jvp cpu/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.640e-01 > tol=1.0e-01
- `local_jvp cuda/fp32 B=16384 A2`: **FAIL_ACC** — rel_err=1.640e-01 > tol=1.0e-01
- `local_jvp cpu/fp64 B=262144 A2`: **FAIL_ACC** — rel_err=2.305e-03 > tol=1.0e-06
- `local_jvp cuda/fp64 B=262144 A2`: **FAIL_ACC** — rel_err=2.305e-03 > tol=1.0e-06
- `assembly cpu/fp32 N=48(dof=144) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=48(dof=144) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=48(dof=144) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=48(dof=144) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=48(dof=144) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=48(dof=144) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=384(dof=1152) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=384(dof=1152) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=384(dof=1152) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=384(dof=1152) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=384(dof=1152) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=384(dof=1152) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=3072(dof=9216) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=3072(dof=9216) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cpu/fp32 N=3072(dof=9216) A2`: **FAIL_ACC** — rel_err=1.434e-01 > tol=1.0e-01
- `assembly cuda/fp64 N=3072(dof=9216) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=3072(dof=9216) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=3072(dof=9216) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=3072(dof=9216) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cuda/fp32 N=3072(dof=9216) A2`: **FAIL_ACC** — rel_err=1.434e-01 > tol=1.0e-01
- `assembly cpu/fp32 N=12288(dof=36864) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cpu/fp32 N=12288(dof=36864) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cpu/fp32 N=12288(dof=36864) A2`: **FAIL_ACC** — rel_err=1.032e-01 > tol=1.0e-01
- `assembly cuda/fp64 N=12288(dof=36864) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp64 N=12288(dof=36864) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=12288(dof=36864) A1-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `assembly cuda/fp32 N=12288(dof=36864) A4-orig`: **UNSUPPORTED** — repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR
- `matfree_action cuda/fp32 N=12288(dof=36864) A2`: **FAIL_ACC** — rel_err=1.032e-01 > tol=1.0e-01
- `solver_direct cpu/fp32 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cpu/fp32 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cpu/fp32 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cpu/fp32 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_direct cuda/fp64 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_direct cuda/fp64 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve
- `solver_matfree cuda/fp64 N=16(dof=48,steps=26) A1-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- `solver_matfree cuda/fp64 N=16(dof=48,steps=26) A4-orig`: **UNSUPPORTED** — repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres
- （其余 30 条见 `results.json`）

## 4. 一键复现命令
```bash
python scripts/run_c08.py --out results/C08 --devices cpu cuda --dtypes fp64 fp32 --reps 5 --sizes 32 256 1024 4096 16384 65536 262144
```

```text
TEST_RESULT:
  case: C08
  hardware: RTX_3090_CUDA_and_CPU24
  status: DONE-WITH-NEGATIVE
  rows_total: 574
  rows_ok: 484
  rows_negative: 70
  compile_failures: 0
  ref_check_failed: 0
  fp64_fail_acc_rows: 2
  fp64_fail_acc_methods: ['A2']
  max_fp64_rel_err: 2.647e-10
```
