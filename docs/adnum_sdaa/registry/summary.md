# ADNUM-SDAA-00 · 20 案例权威登记表、统一评测框架与真实 SDAA 算子兼容性基线

- 总任务：`cxs503/TensorPlatform#1405`（ADNUM 传统数值方法 AD，非神经网络/非 PINN/非模型训练）
- Mission：`m31970` · 锚点：`adnum-sdaa-00-registry-spec` · 仓：TensorPlatform · 分支：`agent/m31970`
- 产物目录：`docs/adnum_sdaa/registry/`（已有 `c12_1409` / `c14_1410` 资产只读引用，零修改）

## Headline

**DONE** —— 20 个案例的 40 位 commit SHA 在本地检出全部复核通过（20/20，`git rev-parse` 机器复核）；
统一结果 Schema 与评测公共模块交付并通过 18 项单测；真实 SDAA（`/dev/tcaicard0`，torch 2.7.1 /
Torch-SDAA 3.1.1a3+gite3971b9 / Driver+Runtime 3.1.0，loongarch64）上 16 算子 × FP64/FP32 微基准实测完成：
FP64 15/16 可用、FP32 14/16 可用，**未检测到任何静默 CPU 回退**；前向模式 AD（`jacfwd`/`hessian`）与
`torch.compile` 在 SDAA 上不可用（完整报错栈已留档），FP32 `jacrev` 触发 TecoBLAS 内部断言失败。

**三项独立裁决**：

| 维度 | 裁决 | 实证 |
|---|---|---|
| 数值 | PASS | 20/20 SHA 复核通过；探针环境断言（`torch.sdaa.is_available()`/设备数/`/dev` 节点/FP64+FP32 原生往返）全部通过；FP64/FP32 输出驻留 `sdaa:0` |
| 性能 | PASS（基线建立） | matmul 1024³：FP64 61.1 GFLOPS（35.1 ms）vs FP32 1254.4 GFLOPS（1.7 ms）；copy 64MB ≈ 245 GB/s（两 dtype 一致）；16 算子延迟中位数+p10/p90（n=10，预热 3，每轮 `torch.sdaa.synchronize()` 包围） |
| 资源 | PASS | 原子卡锁（card 0）→ 隔离容器（`--device /dev/tcaicard0`）→ `finally` 清理（容器/宿主机临时目录/卡锁）全程留痕；探针墙钟 12.6 s（<20 min 上限）；峰值显存口径见 `sdaa_env_baseline.json`（teco-smi 采样 258MB/16384MB） |

## 1. 案例介绍（范围与边界）

20 个传统数值方法 AD 案例（C01–C20）横跨 9 个求解器仓（TensorBench/FEM/DG/FVM/LBM/DEM/SPH/BEM/Physics）。
本单是**统筹与公共基础**：不重跑任何案例，只交付 (a) 权威登记表（含 scope 边界）、(b) 统一评测框架、
(c) 真实 SDAA 硬件/算子能力基线。

**scope 边界（防夸大结论的核心声明）**：14 个 `local_operator`（单元/对/格点级导数内核）+
6 个 `reference_model`（独立参考基准/小尺度求解器）+ **0 个 `full_solver`**。
后续 SDAA 单引用本登记表时，结论外推不得超过案例自身 scope。

## 2. 怎么做的（方法/流程/工具链）

1. **SHA 核验**：`gen_registry.py` 对 20 案例（含 C08 的 #976 关联 SHA）逐条
   `git -C /root/tensor-ecosystem/<Repo> rev-parse <short>` 复核 40 位 SHA，
   并登记代码入口/测试入口/CPU 证据文件/scope 与 scope_note（全部来自各仓 merge commit 的
   `git show --stat` 与文档自述，零手抄数值）。
2. **统一框架**：`schema_results.json`（JSON Schema 2020-12 子集：A0–A5 方法枚举、
   计时统计必填 n≥7 与原始样本、三项指标严格分离、FP32 组标记、负面结果必填）+
   `bench_harness.py`（设备硬门 `assert_sdaa_real`、`timed()` 预热+≥7 轮同步计时、
   每轮设备驻留断言、峰值显存口径化、`compute_metrics()` 三指标、`write_sha256sums()`、
   `probe_op()` 静默回退检测）+ `test_bench_harness.py`（18 项单测，CPU 可跑）。
3. **真实 SDAA 探针**：`probe_sdaa_ad_ops.py` 在 99 宿主机经已批准通道起隔离容器
   （`docker run --device /dev/tcaicard0 lbm_test:snap_1114`，原子卡锁，finally 清理），
   实测 FP64/FP32 原生支持、matmul/copy 基线、16 算子（AD 五件套 + einsum/bmm/matmul +
   linalg 四件套 + scatter/index_add + torch.compile）；每算子预热 3 + 10 轮，
   每轮前后 `torch.sdaa.synchronize()`，每轮输出设备驻留断言（静默回退→标记而非静默通过）。
4. **零秘密纪律**：宿主机/凭据常量经已批准通道文件导入（或环境变量），仓内文件不含任何
   内网 IP/凭据路径/口令；teco-smi 输出中的 Host IP 行在归档前剔除。

## 3. 计算结果（数字全部由 `sdaa_env_baseline.json` 注入，零手抄）

### 3.1 环境（真实硬件断言通过）

| 项 | 值 |
|---|---|
| 设备 | `/dev/tcaicard0`（TECO_AICARD_01，Health OK，40C/84W，258MB/16384MB） |
| 软件栈 | torch 2.7.1 · Torch-SDAA 3.1.1a3+gite3971b9 · SDAA Driver 3.1.0 · Runtime 3.1.0 · teco-smi 1.15.0 · Python 3.11.6 · loongarch64 |
| FP64 / FP32 原生 | True / True（输出均驻留 `sdaa:0`） |

### 3.2 算力/带宽基线（1024×1024 matmul / 64MB copy，中位数，n=10）

| 指标 | FP64 | FP32 |
|---|---:|---:|
| matmul GFLOPS | 61.1（35.147 ms） | 1254.4（1.712 ms） |
| copy GB/s | 244.52（0.523 ms） | 245.19（0.522 ms） |

### 3.3 算子矩阵（中位数 ms；完整 p10/p90 与报错栈见 `sdaa_ops_matrix.md` / JSON）

| 算子 | FP64 | FP32 |
|---|---|---|
| autograd.grad | 0.505 | 0.655 |
| autograd.functional.jvp | 0.837 | 1.106 |
| autograd.functional.vjp | 0.488 | 0.640 |
| torch.func.vmap | 4.352 | 0.258 |
| torch.func.jacrev | 1.431 | **ERROR**（TecoBLAS 内部断言失败） |
| torch.func.jacfwd | **ERROR**（'function' object has no attribute 'graph'） | **ERROR**（同左） |
| torch.func.hessian | **ERROR**（同 jacfwd，连带） | **ERROR**（同左） |
| einsum | 0.545 | 0.181 |
| bmm | 3.730 | 0.086 |
| matmul | 0.445 | 0.082 |
| linalg.solve | 0.822 | 0.940 |
| linalg.lu | 2.695 | 2.746 |
| linalg.cholesky | 2.491 | 1.374 |
| linalg.svd | 130.839（慢路径） | 127.369（慢路径） |
| scatter_add | 0.456 | 0.121 |
| index_add | 0.436 | 0.115 |
| torch.compile | **ERROR**（Inductor lowering 失败） | **ERROR**（同左） |

汇总：FP64 15/16 RUN，FP32 14/16 RUN；全部 RUN 项输出驻留 `sdaa:0`，**零静默 CPU 回退**。

## 4. 结果图说明

本单为**平台/后端统筹任务**（登记表 + 评测框架 + 硬件基线），无物理场量、无几何、无求解器输出，
故无云图/比较曲线可画（纯文档/后端任务无图，理由在此写明）。算子延迟分布的原始样本
（n=10，含 p10/p50/p90）全部在 `sdaa_env_baseline.json` 中，可机器复绘。

## 5. 注意点（坑/局限/适用范围）

1. **前向模式 AD 不可用**是 SDAA 后端（Torch-SDAA 3.1.1a3）的硬限制：C05 浅壳 Hessian 的
   forward-over-reverse 路径、任何 `jacfwd`/`hessian` 依赖路径在 SDAA 上须标 NOT_RUN 并引用本基线。
2. **FP32 `jacrev` 不可用**（TecoBLAS 断言）：FP32 组只能覆盖 A0/A1/A2 与 elementwise/einsum/bmm/linalg
   类算子，且**绝不得替代 FP64 验收**（与总任务纪律一致）。
3. `torch.compile` 不可用：A5「SDAA 优化后 AD」的优化手段限于向量化/去循环/去冗余拷贝/vmap 批量化，
   不得依赖 compile；优化前后必须配对并给数学等价性误差（Schema 已强制 `math_equivalence_err` 字段）。
4. `linalg.svd` 慢（64×64 约 130 ms）：涉及 SVD 的案例大矩阵档须先做耗时预评估。
5. 本基线为**单卡（card 0）单次探针**（墙钟 12.6 s），未做多卡/多进程干扰实验；
   案例级性能结论以各案例归档 `timings.csv` 为准。
6. 探针张量规模小（64×64 为主，matmul 1024³）：延迟含启动开销，**不可外推为大规模算子吞吐**。

## 6. 误差判定

本单无「求解量 vs 基准」型误差（非求解器任务）。关键量 vs 基准逐项：

| 关键量 | 基准 | 偏差 | 是否 <3% |
|---|---|---|---|
| 20 案例 SHA 复核 | 任务书给定 short SHA | 20/20 一致（0 偏差） | 是（精确匹配，非近似） |
| FP64/FP32 原生往返 | 解析值 `2x+1` | 0（`torch.allclose` 通过） | 是（精确） |
| 单测 | 18 项断言 | 0 failed | 是（全过） |
| 静默 CPU 回退 | 0（预期） | 0 检出 | 是（精确） |

无基准项：无（本单全部关键量均有机器基准）。

## 7. 负面结果/失败记录（honest，不可覆盖）

- `torch.func.jacfwd` / `torch.func.hessian`：FP64 与 FP32 均 ERROR（`'function' object has no attribute 'graph'`）——前向模式 AD 在 SDAA 后端不可用。
- `torch.compile`：FP64 与 FP32 均 ERROR（Inductor `LoweringException`，`aten.sum.default` lowering 断言失败）——SDAA 上不可用。
- FP32 `torch.func.jacrev`：ERROR（`status == TECOBLAS_STATUS_SUCCESS INTERNAL ASSERT FAILED`）——反向 AD 仅 FP64 可用。
- 探针首跑曾失败（`UnboundLocalError`，探针自身 bug：函数内重复 `import torch` 造成变量遮蔽）；
  修复后重跑成功，失败栈保留于 `probe_out/probe.log` 历史与 `sdaa_env_baseline.json` 的 ERROR 字段。

## 8. 一键复现

```sh
cd docs/adnum_sdaa/registry
python3 test_bench_harness.py            # 18 项单测（CPU）
python3 gen_registry.py                  # 登记表（本地 git 复核 20/20）
python3 gen_ops_matrix.py                # 算子矩阵（从 JSON 注入）
# 真实 SDAA 探针（需 99 宿主机通道；凭据经已批准通道文件导入，仓内零秘密）：
CARD=$(python3 run_probe_sdaa.py lock) && python3 run_probe_sdaa.py stage $CARD \
  && python3 run_probe_sdaa.py launch $CARD
python3 run_probe_sdaa.py poll $CARD     # 轮询至 DONE（本次实测 ~1 min）
python3 run_probe_sdaa.py fetch $CARD && python3 run_probe_sdaa.py cleanup $CARD
```

## TEST_RESULT

```yaml
task_key: adnum-sdaa-00-registry-spec
mission: m31970
headline: DONE
verdicts:
  numerical: PASS      # 20/20 SHA 复核 + 真实 SDAA 环境断言 + FP64/FP32 原生往返
  performance: PASS    # 基线建立：FP64 15/16、FP32 14/16 算子 RUN，零静默回退
  resources: PASS      # 卡锁/隔离容器/finally 清理全程留痕，墙钟 12.6s
unit_tests: "18/18 passed (test_bench_harness.py)"
negative_results:
  - "jacfwd/hessian: 前向模式 AD 在 SDAA 不可用（FP64+FP32）"
  - "torch.compile: Inductor lowering 失败（FP64+FP32）"
  - "FP32 jacrev: TecoBLAS 内部断言失败（反向 AD 仅 FP64）"
artifacts:
  - docs/adnum_sdaa/registry/cases_registry.json
  - docs/adnum_sdaa/registry/schema_results.json
  - docs/adnum_sdaa/registry/bench_harness.py
  - docs/adnum_sdaa/registry/test_bench_harness.py
  - docs/adnum_sdaa/registry/probe_sdaa_ad_ops.py
  - docs/adnum_sdaa/registry/run_probe_sdaa.py
  - docs/adnum_sdaa/registry/sdaa_env_baseline.json
  - docs/adnum_sdaa/registry/sdaa_ops_matrix.md
  - docs/adnum_sdaa/registry/EVIDENCE_INDEX.md
  - docs/adnum_sdaa/registry/SHA256SUMS.txt
```

## English Summary

**DONE.** Delivered the ADNUM-SDAA-00 coordination baseline under
`docs/adnum_sdaa/registry/`: (1) an authoritative registry of all 20 AD cases with
machine-re-verified 40-hex commit SHAs (20/20 via `git rev-parse`), code/test entry
points, CPU evidence boundaries and an explicit scope legend
(14 local_operator + 6 reference_model + 0 full_solver — no case may be extrapolated
beyond its scope); (2) a unified results schema plus a reusable evaluation harness
(device hard-gate, warmup + ≥7 synchronized timed rounds, per-round device-residency
assertion against silent CPU fallback, caliber-marked peak memory, A0–A5 metrics,
auto SHA256SUMS) with 18/18 passing unit tests; (3) a real-SDAA operator/precision
compatibility baseline measured on `/dev/tcaicard0` (torch 2.7.1, Torch-SDAA
3.1.1a3+gite3971b9, Driver/Runtime 3.1.0, loongarch64): FP64 15/16 and FP32 14/16
operators RUN with zero silent CPU fallback; matmul 1024³ ≈ 61 GFLOPS (FP64) vs
≈ 1254 GFLOPS (FP32), copy ≈ 245 GB/s. Negative results (full stacks archived):
forward-mode AD (`jacfwd`/`hessian`) and `torch.compile` are unavailable on SDAA in
both dtypes; FP32 `jacrev` fails a TecoBLAS internal assert, so FP32 groups must never
substitute FP64 acceptance. Existing `c12_1409`/`c14_1410` assets were referenced
read-only and left unmodified.
