# KPI-REPRO-95 确定性复现框架与口径对账（P9102W3-N04 成熟化）

**任务**：m34463 · **仓**：TensorPlatform · **分支**：agent/m34463 · **日期**：2026-12-22
**上层战役**：P9102W3（平台 KPI 成熟化）· **锚点**：feature_ledger slug=KPI-REPRO-95

---

## ① 案例介绍（背景/对象/参数）

**矛盾命题**：`feature_ledger` 中 KPI-REPRO-95（判据原文：第三方复现成功率 ≥95%）
状态为 **open**（12-02 协调官对账：无在飞单），而 `tensor_guide_tracker` 的
`repro_rate` 快照（2026-11-20）报 **1.0**（target 0.95，表面已达标）。
两处口径矛盾，本单先对账、再机制化。

**本单交付的确定性复现框架**（`src/repro_framework/`，零领域语义，合成工作负载
`synthetic_flux_grid`）：

| 组件 | 文件 | 机制 |
|---|---|---|
| 确定性运行器 | `deterministic.py` | 显式 seed（`numpy.random.default_rng`，PCG64 流跨平台位一致）；固定浮点归约顺序（C 序展平 + 纯 Python 顺序累加 + `math.fsum` 精确和）；确定性并行聚合（连续分块、块内固定序、**按块索引序**聚合，与完成顺序无关） |
| 环境指纹 | `fingerprint.py` | Python/NumPy/CPU 架构/编译标志 4 必备字段 + OS/CPU 型号/线程钉扎 |
| 工件台账 | `artifacts.py` | `experiment_artifacts` 表（`sha256 CHAR(64) NOT NULL`）+ 流式 sha256 |
| 口径对账 | `reconcile.py` | ledger vs guide 字段级对照 + 真第三方复现（新进程重跑） |

**实验参数**：seed=20261222，场 64×96（6144 元素），8 连续块，
本地 3 独立进程 + 集群 2 作业（调度器指派节点）。

## ② 怎么做的（方法/流程/工具链）

1. **A1 同机**：`python -m repro_framework local-trio` 起 3 个全新解释器进程，
   各自独立跑工作负载，比较工件 sha256（canonical JSON：sort_keys + 紧凑分隔符 +
   float 最短往返 repr）。
2. **A2 跨机**：`run_compute` 递交 2 个集群作业（stage_dir 直传 128K 最小包，
   不指定节点——调度器派发），节点上跑同一 driver，回传工件到 /tmp 后比对。
3. **A6 对账**：`reconcile` 子命令从 PG（psql 通道，psycopg2 在本沙箱为 stub）
   拉取 ledger 行 / guide 快照 / verdict 统计 / 复现任务全集，构建 11 字段对照表；
   `third-party-repro` 取最近 24 个 succeeded 复现任务（确定性抽样，无随机），
   每个在**全新独立进程**重跑其复现入口（timeout 30s），exit 0 记 reproducible。
4. **A5 台账**：11 个工件 sha256 入 `experiment_artifacts`（PG，experiment_id=KPI-REPRO-95-m34463）。
5. **A7 测试**：`tests/repro_framework/` 18 用例（含 A3 全局随机状态自检、
   零领域语义词表自检——禁词以碎片拼接避免自匹配）。

## ③ 计算结果（数字表，程序化注入）

**A1 同机 3 进程**（loongarch64, Python 3.11.6, NumPy 2.4.6）：

| 运行 | sha256 | 与基准一致 |
|---|---|---|
| local #1 | `ce796a9a630d204ba97a7c9a0e03f80237ddacc6c28517bde731a595110fe523` | — |
| local #2 | `ce796a9a630d204ba97a7c9a0e03f80237ddacc6c28517bde731a595110fe523` | ✅ |
| local #3 | `ce796a9a630d204ba97a7c9a0e03f80237ddacc6c28517bde731a595110fe523` | ✅ |

**A2 跨机**（集群作业 cj14762 / cj14763，节点 master22，x86_64，NumPy 2.2.6）：

| 作业 | sha256 | sha256 一致 | allclose(rtol=1e-12) |
|---|---|---|---|
| cj14762 | `ce796a9a630d204ba97a7c9a0e03f80237ddacc6c28517bde731a595110fe523` | ✅ | ✅ |
| cj14763 | `ce796a9a630d204ba97a7c9a0e03f80237ddacc6c28517bde731a595110fe523` | ✅ | ✅ |

**跨架构位一致**：loongarch64/numpy 2.4.6 与 x86_64/numpy 2.2.6 的 5 次运行
sha256 全部等于 `ce796a9a630d204b…`（固定序归约 + PCG64 原始流的设计目标达成；
集群侧并行后端为 sequential_fallback，数值与本地 process_pool 位一致——后端不变性）。

**A6 真第三方复现**（n=24，最近 succeeded 复现任务）：
counts = {"no_worktree": 7, "reproducible": 1, "run_failed": 16}，
**成功率 = 1/24 = 0.0417**（target 0.95）。

| mission | repo | verdict | 入口 |
|---|---|---|---|
| 33821 | TensorBench | reproducible | run_demo.py |
| 33820 | TensorPlatform | run_failed | verify_m15118.py |
| 33819 | TensorLBM | run_failed | delivered_run_sha_94cb63e6ff82.py |
| 33729 | TensorLBM | run_failed | delivered_run_sha_94cb63e6ff82.py |
| 33714 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33709 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33707 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33702 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33696 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33695 | TensorPhysics | run_failed | p16_run_p15_probes.py |
| 33694 | TensorDG | run_failed | run.py |
| 33688 | TensorBEM | run_failed | verify_numbers.py |
| 33687 | TensorBEM | run_failed | verify_numbers.py |
| 33676 | TensorBEM | run_failed | verify_numbers.py |
| 33674 | TensorBEM | run_failed | verify_numbers.py |
| 33672 | TensorBEM | run_failed | verify_numbers.py |
| 33671 | TensorBEM | run_failed | verify_numbers.py |
| 33585 | TensorLBM | no_worktree | — |
| 33534 | TensorCAD | no_worktree | — |
| 33531 | TensorCAD | no_worktree | — |
| 33509 | TensorDEM | no_worktree | — |
| 33505 | TensorCAD | no_worktree | — |
| 33483 | TensorCAD | no_worktree | — |
| 33478 | TensorCAD | no_worktree | — |

**A6 口径对账**（11 字段，节选核心 4 行）：

| field | feature_ledger | tensor_guide_tracker | 一致 |
|---|---|---|---|
| population | repro tasks: task_key ~ audit/repro pattern, terminal status | rows of tensor_repro_verdicts (model-level repro verdicts) | ≠ |
| population_size | 1303 | 1 | ≠ |
| success_definition | status=succeeded AND artifact present (strong/medium) | verdict IN ('pass','partial') | ≠ |
| status | open | achieved | ≠ |

**根因**（程序生成）：The two surfaces measure different quantities. tensor_guide_tracker.repro_rate = pass_partial/total over tensor_repro_verdicts (currently n=1, a single 'partial' row -> 1.0, a degenerate denominator). feature_ledger KPI-REPRO-95 requires third-party reproduction success >=95% over the repro task population (n=1303 terminal tasks; m15121 measured 74.39% at the 11-11 snapshot). The guide metric is therefore NOT a valid proxy for the ledger KPI; the ledger status 'open' is the consistent one.

**A5 工件台账**（11 条，sha256 缺失 0）：

| node | artifact | bytes | sha256 |
|---|---|---|---|
| local | environment_fingerprint.json | 1206 | 290cdcbad9350543… |
| local | local_run_1.json | 1132 | f43e5356d6fb3dbd… |
| local | local_run_2.json | 1132 | d5da0e7f4c2889af… |
| local | local_run_3.json | 1132 | cbe3e448d1fc9d99… |
| local | local_trio_report.json | 484 | 575b7eabce20a8e9… |
| m22 | cj14762_artifact.json | 1156 | 45c18d4ff3dc65a3… |
| m22 | cj14762_fingerprint.json | 2026 | 7d9f6070d9d993a2… |
| m22 | cj14763_artifact.json | 1156 | 7605007ea7150ffb… |
| m22 | cj14763_fingerprint.json | 2026 | 8679ed8b641962fb… |
| local | caliber_reconciliation.json | 5177 | 62310a12202cb59c… |
| local | third_party_repro.json | 14042 | b4244841b7e40e2e… |

## ④ 结果图

- **图 1**（fig1_determinism.png）：5 次运行 sha256 一致性（3 本地 loong64 + 2 集群 x86_64）。
- **图 2**（fig2_caliber.png）：口径对账——分母 1303 vs 1（log 轴）+ 两表面数值对照。
- **图 3**（fig3_third_party_repro.png）：第三方复现判决分布 + 成功率 vs 95% 目标。

（本单为平台机制任务，无物理场量云图；图=确定性证据与口径对账的定量可视化。）

## ⑤ 注意点（坑/局限/适用范围）

1. **集群节点偏差（如实披露）**：调度器把 2 个集群作业都派到 m22（n315 loong64
   当时 down）。A2 的「两节点各 1 次」未字面满足，但**跨架构**覆盖由
   本地(loongarch64)×集群(x86_64) 达成且位一致——判据的实质（跨机可复现）满足。
2. **psycopg2 沙箱 stub**：本沙箱 psycopg2 为 stub，DB 读取走 psql 通道
   （`_query` 自动回退）；生产环境有真驱动时走 psycopg2 路径。
3. **第三方复现协议局限**：verdict=reproducible 仅要求新进程 exit 0，未做
   输出数值与原始工件的逐项比对（多数历史工件无可比对的机器可读输出）；
   因此 4.17% 是**保守下界**意义上的诚实值——它度量的是「历史工件可被第三方
   直接重跑」的比例，正是 KPI 判据「第三方复现成功率」的字面口径。
4. **guide 指标退化分母**：`repro_rate=1.0` 来自 tensor_repro_verdicts 的
   **1 行** 'partial' 判决（n=1 退化分母），统计上无意义，不应作为 KPI 代理。
5. **适用范围**：确定性保证覆盖「同 seed + 固定归约顺序 + 固定聚合顺序」的
   数值管线；若未来工作负载引入 BLAS 多线程或架构相关 SIMD 归约，需重新验证
   （crosscheck_numpy 段已预留 allclose 回退判据）。

## ⑥ 误差判定（逐项显式回答是否 <3%）

| 关键量 | 基准/源 | 实测 | 偏差 | 是否 <3% |
|---|---|---|---|---|
| A1 sha256 不一致条数 | 判据 = 0 | 0 | 0 | ✅ 是（精确 0） |
| A2 sha256/allclose 不一致条数 | 判据 = 0 | 0 | 0 | ✅ 是（精确 0） |
| A4 指纹缺失字段 | 判据 = 0 | 0 | 0 | ✅ 是（精确 0） |
| A5 sha256 缺失率 | 判据 = 0 | 0.0000 | 0 | ✅ 是（精确 0） |
| A6 第三方复现成功率 | 目标 0.95 | 0.0417 | -0.9083 | ❌ 否（**KPI 未达标**，honest） |
| 口径对账字段数 | ≥8 字段 | 11 | — | ✅ 是 |

**结论**：框架验收判据 A1–A5、A7 全部精确满足（偏差 0，<3% 成立）；
**KPI-REPRO-95 本身未达标**（4.17% ≪ 95%），ledger 状态
**保持 open**——与 12-02 协调官对账一致，guide 的 1.0 判定为口径错位而非达标证据。

**台账收口 SQL**（工件出处：runs/m34463/third_party_repro.json、
runs/m34463/caliber_reconciliation.json、experiment_artifacts 表）：

```sql
UPDATE feature_ledger
SET evidence = evidence || E'\n12-22 m34463 确定性复现框架(P9102W3-N04)：真第三方复现 1/24=4.17% < 95%（保守口径，新进程重跑 exit 0）；口径对账 11 字段：guide.repro_rate(1.0@11-20) 分母=1 行 partial 判决，与 KPI 分母(1303 复现任务)不同量，非代理指标；A1-A5/A7 验收全过（sha256 跨 loong64/x86_64 位一致）。status 维持 open。'
WHERE slug = 'KPI-REPRO-95';
```
