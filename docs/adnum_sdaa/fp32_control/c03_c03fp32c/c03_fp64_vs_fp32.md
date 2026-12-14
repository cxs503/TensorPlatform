# C03 TensorFEM TET4 — FP64 vs FP32 同卡对比（m32168）
**同卡同驱动**：同一张真实 SDAA 卡、同一优化驱动（closed-form 3×3 inv）、同一 pinned SHA `340929e5`、同一方法集（analytic / ad_batch）、同一计时纪律（warmup 3 + ≥7 同步样本）。仅 dtype 不同。
## 1. 材料切线（local operator，7 档）
| 规模 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | FP64 AD/A1-opt | FP32 AD/A1-opt | FP32 数值误差(vs FP64 同法) |
|---:|---|---:|---:|---:|---:|---:|---|
| 32 | analytic | 15.090 | 10.702 | 1.41 | nan | nan | 0.00e+00 |
| 32 | ad_batch | 60.987 | 41.536 | 1.47 | 4.04 | 3.88 | 3.37e-07 |
| 256 | analytic | 13.200 | 12.552 | 1.05 | nan | nan | 0.00e+00 |
| 256 | ad_batch | 57.110 | 54.328 | 1.05 | 4.33 | 4.33 | 3.42e-07 |
| 1024 | analytic | 11.456 | 14.936 | 0.77 | nan | nan | 0.00e+00 |
| 1024 | ad_batch | 60.528 | 68.945 | 0.88 | 5.28 | 4.62 | 3.42e-07 |
| 4096 | analytic | 16.187 | 16.971 | 0.95 | nan | nan | 0.00e+00 |
| 4096 | ad_batch | 117.586 | 114.629 | 1.03 | 7.26 | 6.75 | 3.29e-07 |
| 16384 | analytic | 37.263 | 40.192 | 0.93 | nan | nan | 0.00e+00 |
| 16384 | ad_batch | 355.744 | 313.851 | 1.13 | 9.55 | 7.81 | 3.32e-07 |
| 65536 | analytic | 98.897 | 106.573 | 0.93 | nan | nan | 0.00e+00 |
| 65536 | ad_batch | 1923.872 | 1131.946 | 1.70 | 19.45 | 10.62 | 3.32e-07 |
| 262144 | analytic | 362.315 | 339.704 | 1.07 | nan | nan | 0.00e+00 |
| 262144 | ad_batch | 4515.240 | 3993.324 | 1.13 | 12.46 | 11.76 | 3.31e-07 |

> FP32 数值误差 = ad_batch 相对同 dtype analytic 参考的误差（FP32 舍入量级）。analytic 自身误差恒为 0（同公式）。
## 2. 组装（solver，3 档 × 2 拉伸）
| 单元 | 拉伸 | 方法 | FP64 中位 ms | FP32 中位 ms | FP64/FP32 | FP32 max_err |
|---:|---:|---|---:|---:|---:|---|
| 6 | 1.2 | analytic | 32.753 | 30.631 | 1.07 | 0.00e+00 |
| 6 | 1.2 | ad_batch | 60.121 | 60.743 | 0.99 | 6.15e-08 |
| 6 | 1.5 | analytic | 32.776 | 30.065 | 1.09 | 0.00e+00 |
| 6 | 1.5 | ad_batch | 59.481 | 62.095 | 0.96 | 2.23e-08 |
| 12 | 1.2 | analytic | 33.874 | 31.530 | 1.07 | 0.00e+00 |
| 12 | 1.2 | ad_batch | 62.074 | 62.616 | 0.99 | 4.94e-08 |
| 12 | 1.5 | analytic | 33.766 | 31.201 | 1.08 | 0.00e+00 |
| 12 | 1.5 | ad_batch | 63.101 | 63.618 | 0.99 | 3.70e-08 |
| 24 | 1.2 | analytic | 37.773 | 40.080 | 0.94 | 0.00e+00 |
| 24 | 1.2 | ad_batch | 68.609 | 76.312 | 0.90 | 6.12e-08 |
| 24 | 1.5 | analytic | 37.624 | 37.869 | 0.99 | 0.00e+00 |
| 24 | 1.5 | ad_batch | 68.072 | 75.560 | 0.90 | 5.24e-08 |
## 3. 求解（solver，3 档）—— 负面结果
| 单元 | 拉伸 | 方法 | FP64 | FP32 |
|---:|---:|---|---|---|
| 6 | 1.2 | legacy | FAILED | FAILED |
| 6 | 1.2 | analytic | FAILED | FAILED |
| 6 | 1.2 | ad_batch | FAILED | FAILED |
| 6 | 1.5 | legacy | NOT_RUN | NOT_RUN |
| 6 | 1.5 | analytic | NOT_RUN | NOT_RUN |
| 6 | 1.5 | ad_batch | NOT_RUN | NOT_RUN |
| 12 | 1.2 | legacy | NOT_RUN | NOT_RUN |
| 12 | 1.2 | analytic | NOT_RUN | NOT_RUN |
| 12 | 1.2 | ad_batch | NOT_RUN | NOT_RUN |
| 12 | 1.5 | legacy | NOT_RUN | NOT_RUN |
| 12 | 1.5 | analytic | NOT_RUN | NOT_RUN |
| 12 | 1.5 | ad_batch | NOT_RUN | NOT_RUN |
| 24 | 1.2 | legacy | NOT_RUN | NOT_RUN |
| 24 | 1.2 | analytic | NOT_RUN | NOT_RUN |
| 24 | 1.2 | ad_batch | NOT_RUN | NOT_RUN |
| 24 | 1.5 | legacy | NOT_RUN | NOT_RUN |
| 24 | 1.5 | analytic | NOT_RUN | NOT_RUN |
| 24 | 1.5 | ad_batch | NOT_RUN | NOT_RUN |

> 两 dtype 均在 `load factor 1.2207e-05` 处 `minimum increment exhausted` （与既有 FP64 工件一致）。12/24 单元档因求解器逐增量磨耗（~292 s/单元）超出 19 min 卡预算，按任务口径记 `超时止步`（NOT_RUN）。
## 4. 临界规模 N* 分析（AD 是否反超解析基线）
- **FP64**：ad_batch/analytic 比值 4.04×（32）→ 12.5×（262144），全程 >1，**无反超**（N* 不存在于实测范围）。
- **FP32**：ad_batch/analytic 比值 3.88×（32）→ 11.7×（262144），全程 >1，**无反超**（N* 不存在于实测范围）。
- **结论**：C03 材料切线为纯解析公式（einsum+elementwise），AD（jacrev）固定开销随规模放大，两 dtype 均不出现 AD 反超；与 C12（LBM）的「FP32 下反超临界右移」**不适用**——C03 的 AD 劣势是结构性的（解析基线太便宜），与 dtype 无关。
