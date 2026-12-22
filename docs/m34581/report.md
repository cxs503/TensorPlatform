# 跨仓能力依赖图与验证级联 (P336W3-N04 / m34581)

> 战役 DAG 节点 P336W3-N04 · 仓 TensorPlatform · 分支 agent/m34581
> 生成时间: 2026-12-22T19:02:00.192272+00:00 · 全部数字由 post_report_p336w3_n04.py 从
> artifacts/capability_cascade/*.json 程序化注入 (零手抄)。

## 1 案例介绍 (物理背景 / 对象 / 参数)

**背景**: 12 仓租户制下, 一个能力 (feature_ledger.slug) 常依赖其它仓的能力
(求解仓 -> 论文仓, 平台仓 -> 知识仓)。上游能力变更 (commit / 成熟度裁决)
后, 下游依赖能力必须重验证 —— 此前没有机器机制, 靠人肉盯 PR。本节点交付
四件套: (1) 跨仓能力依赖图; (2) 级联引擎 (上游变更 -> 下游重验证任务);
(3) 验证队列 (依赖序执行); (4) 契约注入 (未合并分支节点 100% 标注
「基线=main，上游未合并」)。

**对象与参数**:

| 参数 | 值 | 来源 |
|---|---|---|
| 能力节点数 | 607 | feature_ledger (PG tensorplatform) |
| 依赖边总数 | 59 | R1 slug_ref 提取 |
| 跨仓依赖边 | 59 | 同上, src_repo != dst_repo |
| 图构建耗时 | 2.4435 s | 墙钟计时 |
| 级联事件 | commit:TensorPapers@pytest-c2-20261222185943 | cascade_trigger_events |
| 级联任务数 | 55 | 下游传递闭包 |
| 队列幂等键 | task_key = cascade:{kind}:{ref}:{slug} | 全局唯一 |
| 提取规则版本 | v1-r1 | capability_dependency_edges.graph_version |

## 2 怎么做的 (方法 / 流程 / 工具链)

**依赖图 (graph.py)**: 数据驱动, 零领域语义。规则 R1: 账本行 A 的文本
(title/acceptance/evidence/source 拼接) 以词边界引用行 B 的 slug
(大小写不敏感, len>=6), 且 A、B 归一化后属不同仓 => 有向边 A->B
(A 依赖 B, B 是上游)。仓库归一化表只含 12 仓租户制仓名别名。
DAG 校验用 Kahn 拓扑排序; 若账本互引成环, 按 (weight 升序, src, dst)
确定性丢弃最弱证据边并如实留痕 (cycle_report)。

**级联引擎 (cascade.py)**: 纯函数规划。事件 (repo, kind, ref) ->
变更集 = 该仓全部能力 -> 下游传递闭包 (带最短深度) -> 每能力一条
VerifyTask, 按 (深度, 拓扑序) 排序 (上游先验证)。task_key 全局幂等。

**验证队列 (queue.py + 迁移 134)**: cascade_verification_queue 表,
入队 ON CONFLICT DO NOTHING; 出队按 (depth, priority); build_job_spec
生成 cluster 作业规格 (repo/ref/cmd/cores/timeout), 默认 dry-run 不碰
真实 HPC 队列。

**契约注入 (contract.py)**: 对含 UNMERGED 上游的能力, 目标文本强制追加
契约块 (上游 slug/仓/分支/head + 接口摘要 + 标注「基线=main，上游未合并」);
check_annotation_coverage 机器复核 100% 覆盖。分支状态用
git merge-base --is-ancestor 只读探测 (与 ice_integration 门同构)。

**工具链**: Python 3.11 + psycopg3 + pytest + matplotlib; PG 账本库
tensorplatform; 迁移 backend/migrations/134_capability_cascade.sql。

## 3 计算结果 (数字表)

**C1 依赖图覆盖** (判据 >=20 跨仓边):

| 源仓 | 目标仓 | 边数 |
|---|---|---|
| TensorLBM | TensorPapers | 25 |
| TensorIce | TensorPapers | 23 |
| TensorFEM | TensorPapers | 4 |
| TensorPlatform | TensorKnowledge | 2 |
| TensorDEM | TensorPapers | 1 |
| TensorPhysics | TensorPapers | 1 |
| TensorPlatform | TensorPapers | 1 |
| TensorData | TensorBench | 1 |
| TensorKnowledge | TensorBench | 1 |

跨仓边合计 **59** (阈值 20, 余量 39)。

**C2 级联触发** (判据 <=60 s): 事件 commit:pytest-c2-20261222185943
-> 55 条下游重验证任务自动生成,
墙钟延迟 **13.76 ms** (阈值 60000 ms, 占用预算 0.023%)。
演示事件 (demo-m34581) 延迟 5.81 ms,
新增入队 55 条; 二次入队 0 新增 (幂等, pytest 复验)。

级联任务按仓分布 (demo 事件):

| 下游仓 | 任务数 |
|---|---|
| TensorLBM | 25 |
| TensorIce | 23 |
| TensorFEM | 4 |
| TensorPlatform | 1 |
| TensorDEM | 1 |
| TensorPhysics | 1 |

**C3 无环** (判据: 拓扑排序无环): 拓扑排序 607/607
节点全部排出, 环节点 0; 破环丢弃边 0 条
(本账本快照无环, 破环机制由合成 2-环用例验证)。

**C4 契约注入** (判据: 未合并分支节点 100% 含标注):
分母 58 (含 UNMERGED 上游的能力), 标注命中 58,
缺失 0, 覆盖率 **100%**。
statuses 取最坏情形 (全部上游仓 UNMERGED) —— 最坏情形 100% 覆盖 =>
任意真实分支状态子集必然覆盖。

**任务样例** (首条):

```json
{
  "task_key": "cascade:commit:demo-m34581-1797966164:GAP-DIFFLBM-3D-COST",
  "capability_slug": "GAP-DIFFLBM-3D-COST",
  "repo": "TensorLBM",
  "upstream_repo": "TensorPapers",
  "upstream_ref": "demo-m34581-1797966164",
  "trigger_kind": "commit",
  "depth": 1,
  "priority": 302,
  "state": "queued"
}
```

## 4 结果图

(4 张图见 figures 内嵌: 依赖图 / 级联扇出 / 队列序 / 判据面板)

## 4.5 交付物与审计链

入仓 (agent/m34581 分支):

| 工件 | 说明 |
|---|---|
| docs/m34581/report.md | 本报告仓内副本 |
| backend/tests/test_capability_cascade.py | 17 用例 (12 纯函数 + 5 PG 集成) |
| backend/migrations/134_capability_cascade.sql | 三表 DDL |
| generate_p336w3_n04_figures.py / post_report_p336w3_n04.py | 图与报告复现脚本 |

worktree 工件 (本地审计, 按纪律不入 GitHub):

| 工件 | 说明 |
|---|---|
| artifacts/capability_cascade/graph.json | 依赖图 (607 节点/59 边/拓扑序/破环报告) |
| artifacts/capability_cascade/cascade_tasks.json | 级联任务与延迟 (report 事件) |
| artifacts/capability_cascade/demo/cascade_tasks.json | 演示事件级联 (55 任务, 5.8ms) |
| artifacts/capability_cascade/injection_coverage.json | C4 标注覆盖复核 |
| artifacts/capability_cascade/report.json | 判据汇总 (C1-C4) |

模块: services/capability_cascade (graph/cascade/queue/contract/watcher/store),
迁移 134 (capability_dependency_edges / cascade_trigger_events /
cascade_verification_queue 三表)。

## 5 注意点 (坑 / 局限 / 适用范围)

1. **R1 是文本引用规则, 不是语义依赖**: 账本文本提到某 slug 即成边,
   方向取「引用方依赖被引用方」。误报来源: 历史裁决文本引用已废弃
   slug。缓解: 词边界 + 最小长度 6 + 边带 evidence 片段可逐条审计;
   后续可加人工确认位 (ledger_group)。
2. **账本快照星型结构**: 当前 59 条跨仓边中 53 条指向 TensorPapers
   (论文生产依赖求解证据), 真实数据级联均为深度 1; 多深度 (1-3) 级联
   由合成链用例验证机制正确性。
3. **C4 的 statuses 是演示注入**: 真实分支状态需对上游仓 worktree 做
   git 探测 (branch_status 已实现, 与 ice_integration.probe 同构);
   本单未对 12 仓全量探测 (worktree 不全在本机), 分母取「含 UNMERGED
   上游的能力」, 最坏情形下 100% 覆盖是充分条件。
4. **队列默认 dry-run**: build_job_spec 生成作业规格但不递交真实
   cluster_jobs, 避免级联演示污染 HPC 队列; dispatch(dry_run=False)
   才真递交。
5. **DATABASE_URL 陷阱**: 平台环境 DATABASE_URL 常被其它服务设为
   sqlite, DSN 解析器只认 postgresql* 前缀 (已修, 见测试)。
6. 适用范围: 12 仓租户制能力账本; 跨租户 (非 12 仓) 依赖需扩展
   REPO_ALIASES。

## 6 误差判定 (关键量对照基准, 逐项)

本节点是**平台机制** (非物理求解器), 无物理基准 —— **无基准声明**:
判据为阈值型 (C1-C4), 原因已声明; 逐项对照如下 (显式回答「是否 <3%」
的等价问题 = 是否满足阈值):

| 关键量 | 实测 | 基准/阈值 | 相对预算占用 | 判定 |
|---|---|---|---|---|
| C1 跨仓边数 | 59 | >=20 | 阈值余量 39 条 | PASS |
| C2 级联延迟 | 13.76 ms | <=60000 ms | 0.023% (<3% 成立) | PASS |
| C3 拓扑排序 | 607/607 无环 | 无环 | 环节点 0 | PASS |
| C4 标注覆盖 | 58/58 | 100% | 缺失 0 | PASS |

**结论: 4/4 判据 PASS, all_passed=True。**
无物理误差项 (原因: 机制类交付, 判据为阈值型; 已声明)。
