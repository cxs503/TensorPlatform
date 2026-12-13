# 真实 SDAA 算子/精度兼容性矩阵（ADNUM-SDAA-00 基线，m31970）

> 机器生成：`gen_ops_matrix.py` 从 `sdaa_env_baseline.json` 注入，零手抄。
> 探针：`probe_sdaa_ad_ops.py`（预热 3 + 10 轮独立计时，每轮前后 `torch.sdaa.synchronize()`，
> 每轮输出设备驻留断言，静默 CPU 回退会被标记）。

## 1. 环境基线（真实硬件断言通过）

| 项 | 值 |
|---|---|
| SDAA 可用 / 设备数 | True / 1 |
| 设备 | /dev/tcaicard0（/dev 节点存在=True） |
| PyTorch | 2.7.1 |
| Torch-SDAA | 3.1.1a3+gite3971b9（probe.log 横幅） |
| SDAA Driver / Runtime | 3.1.0 / 3.1.0（teco-smi 1.15.0） |
| Python / 架构 | 3.11.6 / loongarch64 |
| FP64 原生支持 | True（输出驻留 sdaa:0） |
| FP32 原生支持 | True（输出驻留 sdaa:0） |
| 探针墙钟 | 12.6 s |

## 2. 基础算力/带宽基线（1024x1024 matmul / 64MB copy，中位数）

| 指标 | FP64 | FP32 |
|---|---:|---:|
| matmul GFLOPS | 61.1（35.147 ms） | 1254.4（1.712 ms） |
| copy GB/s | 244.52（0.523 ms） | 245.19（0.522 ms） |

**口径**：matmul 2n^3 FLOP 口径；copy 为 2x 传输量（读+写）；均为预热 3 + 10 轮中位数。

## 3. 算子矩阵（延迟=中位数 ms，括号内 p10/p90，n=10）

| 算子 | FP64 | FP32 | 备注 |
|---|---|---|---|
| `autograd.grad` | 0.505 (p10 0.496 / p90 0.515, n=10) | 0.655 (p10 0.636 / p90 0.690, n=10) |  |
| `autograd.functional.jvp` | 0.837 (p10 0.826 / p90 0.847, n=10) | 1.106 (p10 1.088 / p90 1.188, n=10) |  |
| `autograd.functional.vjp` | 0.488 (p10 0.483 / p90 0.496, n=10) | 0.640 (p10 0.627 / p90 0.665, n=10) |  |
| `torch.func.vmap` | 4.352 (p10 4.160 / p90 4.540, n=10) | 0.258 (p10 0.251 / p90 0.263, n=10) |  |
| `torch.func.jacrev` | 1.431 (p10 1.420 / p90 1.467, n=10) | ERROR: RuntimeError('status == TECOBLAS_STATUS_SUCCESS INTERNAL ASS | FP64 可用（与 C12 资产结论一致）；FP32 触发 TecoBLAS 内部断言失败 |
| `torch.func.jacfwd` | ERROR: AttributeError("'function' object has no attribute 'graph'") | ERROR: AttributeError("'function' object has no attribute 'graph'") | 前向模式 AD 在 SDAA 后端不可用（'function' object has no attribute 'graph'） |
| `torch.func.hessian` | ERROR: AttributeError("'function' object has no attribute 'graph'") | ERROR: AttributeError("'function' object has no attribute 'graph'") | hessian=jacrev∘jacfwd，受前向模式限制连带不可用 |
| `einsum` | 0.545 (p10 0.539 / p90 0.565, n=10) | 0.181 (p10 0.178 / p90 0.184, n=10) |  |
| `bmm` | 3.730 (p10 3.668 / p90 3.851, n=10) | 0.086 (p10 0.084 / p90 0.089, n=10) |  |
| `matmul` | 0.445 (p10 0.436 / p90 0.458, n=10) | 0.082 (p10 0.080 / p90 0.084, n=10) |  |
| `linalg.solve` | 0.822 (p10 0.806 / p90 0.831, n=10) | 0.940 (p10 0.935 / p90 0.949, n=10) |  |
| `linalg.lu` | 2.695 (p10 2.269 / p90 2.779, n=10) | 2.746 (p10 2.290 / p90 4.229, n=10) |  |
| `linalg.cholesky` | 2.491 (p10 2.090 / p90 2.997, n=10) | 1.374 (p10 1.187 / p90 1.911, n=10) |  |
| `linalg.svd` | 130.839 (p10 128.644 / p90 135.824, n=10) | 127.369 (p10 123.054 / p90 130.438, n=10) | 可用但显著慢（~130 ms @64x64），大矩阵前须先做规模/耗时评估 |
| `scatter_add` | 0.456 (p10 0.452 / p90 0.470, n=10) | 0.121 (p10 0.120 / p90 0.125, n=10) |  |
| `index_add` | 0.436 (p10 0.433 / p90 0.442, n=10) | 0.115 (p10 0.114 / p90 0.123, n=10) |  |
| `torch.compile` | ERROR: InductorError('LoweringException: AssertionError: \n  target | ERROR: InductorError('LoweringException: AssertionError: \n  target | Inductor lowering 失败（InductorError），SDAA 上 torch.compile 不可用 |

**汇总**：FP64 14/17 RUN；FP32 13/17 RUN。全部 RUN 项输出驻留 sdaa:0，**未检测到任何静默 CPU 回退**。

## 4. 对 20 案例评测的约束（后续单必须遵守）

1. **FP64 主线**：`jacrev`/`vmap`/`autograd.grad`/`jvp`/`vjp` 在 FP64 可用，A3/A4 类方法在 SDAA 上以 FP64 为验收口径。
2. **FP32 单独成组**：FP32 下 `jacrev` 不可用（TecoBLAS 断言），FP32 组只能覆盖 A0/A1/A2 与 elementwise/einsum/bmm/linalg 类算子，且不得替代 FP64 验收。
3. **前向模式 AD 不可用**：`jacfwd`/`hessian` 在 SDAA 上不可用；需要 Hessian 的案例（如 C05 浅壳 Hessian 对照）在 SDAA 上只能跑 analytic/FD/reverse 路径，forward-over-reverse 路径须标记 NOT_RUN 并引用本矩阵。
4. **torch.compile 不可用**：A5 优化不得依赖 torch.compile；优化手段限于向量化/去循环/去冗余拷贝/图结构（vmap 批量化）。
5. **SVD 慢路径**：涉及 `linalg.svd` 的算子在 SDAA 上 ~130 ms（64x64），大矩阵档须预评估耗时或改用 CPU 对照并明确标注。

## 5. 证据边界

- 本矩阵为**算子级微基准**（64x64 张量为主，matmul 1024x1024），不构成任何案例的求解器级结论。
- 延迟为单卡（card 0）单次探针值，未做多卡/多进程干扰实验；后续案例计时以各自归档 timings.csv 为准。
- 完整报错栈见 `probe_out/probe.log` 与 `sdaa_env_baseline.json` 各 ERROR 项的 `error` 字段。
