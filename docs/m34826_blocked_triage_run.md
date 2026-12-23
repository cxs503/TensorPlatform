# m34826 · blocked 节点分诊落地运行报告（R153）

**仓**：TensorPlatform　**分支**：`agent/m34826`　**运行时刻**：2026-12-23 13:44–13:51 UTC
**工具**：`tools/blocked_node_triage.py`（m16621 交付，本单**未改一行工具代码**，纯落地运行）
**证据工件**：`artifacts/m34826/`（dry_run_maxbatch5.json / apply_maxbatch5.json / acceptance_checks.json / triage_run_m34826.png）

---

## 1. 案例介绍（对象与背景）

`campaign_nodes` 的 blocked 态自 m16621（2026-11-12）起被证实为**吸收态**：dispatcher 的
`infra_retries` 免费重排耗尽后写 `block_reason='infra x5 (...)'` 置 blocked，此后仓库内无
node 级复活代码。m16621 交付了五类分诊 + 有预算复活出口（`--dry-run` 只读 / `--apply`
仅对 `INFRA_RETRYABLE` 且未超 `--max-revivals` 的节点解封，每条复活写
`campaign_events.block_resolved` 事件）。本单任务：对**当前 1108 条 blocked** 做落地运行，
把「可叫醒」变「已叫醒」。

## 2. 怎么做的（流程与关键设置）

1. **dry-run 复核**（`--dry-run --max-batch 5`）：只发 SELECT（`Transport.query` 硬闸拒绝
   非 SELECT），取全量 blocked 快照做五类分诊，与 m16621 窗口对表。
2. **小批 apply**（`--apply --max-batch 5`）：按节点 id 升序消费批次预算，前 5 条
   `INFRA_RETRYABLE` 节点经 `WITH upd AS (UPDATE ... WHERE status='blocked' RETURNING ..)
   INSERT INTO campaign_events ...` 单语句原子复活——**只有状态真翻成功才写事件**。
3. **机器可算验收**：apply 前后 blocked 计数差、事件表逐条溯源、pytest 全绿（脚本化，
   数字全部从 JSON/SQL 注入，零手抄）。
4. **调度接线核查**：对 5 条复活节点逐一核对 plan 状态与依赖就绪度。

## 3. 计算结果（数字表，程序化注入）

### 3.1 分类复核：当前窗口 vs m16621 窗口（一致性 ✓）

| 类 | m16621（2026-11-12，n=1014） | 本单（2026-12-23，n=1108） | Δ |
|---|---|---|---|
| INFRA_RETRYABLE | 380 | 392 | +12 |
| SUBSTANTIVE_FAIL | 606 | 686 | +80 |
| STOPPED | 16 | 16 | 0 |
| HOLLOW | 4 | 6 | +2 |
| MANUAL_GATE | 8 | 8 | 0 |
| **合计** | **1014** | **1108** | **+94** |

五类结构完全一致（MANUAL_GATE 恒 8、STOPPED 恒 16），池子 41 天净增 94 条——闸门未开、
沉淀在涨的结论延续。`coverage_ok=True`（分类数之和 == blocked 总数 1108）。

### 3.2 小批 apply（--max-batch 5）

| 量 | 值 |
|---|---|
| blocked_before | 1108 |
| blocked_after | 1103 |
| requeued | 5 |
| 计数差 == requeued | **5 == 5 ✓** |
| 本轮决策分布 | requeue 5 / stay_blocked 1095 / never 8 |
| deferred_by_batch | 387（= 392 infra − 5 本轮出闸，留待下轮） |

### 3.3 事件溯源（campaign_events，逐条）

| event id | from | to | cause | revival | node_id | node | block_reason |
|---|---|---|---|---|---|---|---|
| 16562 | blocked | pending | infra_retry | 1 | 260 | P16-N1 | infra x5 (agent_lost) |
| 16563 | blocked | pending | infra_retry | 1 | 424 | P55-N05 | infra x5 (agent_lost) |
| 16564 | blocked | pending | infra_retry | 1 | 425 | P55-N06 | infra x5 (agent_lost) |
| 16565 | blocked | pending | infra_retry | 1 | 426 | P55-N07 | infra x5 (agent_lost) |
| 16566 | blocked | pending | infra_retry | 1 | 471 | P19-N04 | infra x5 (agent_lost) |

5/5 事件契约字段齐全（from/to/cause/revival/node_id/node/block_reason）；5/5 节点现态
`pending`、`metadata.infra_revivals=1`、`mission_id=NULL`（可被 dispatch_phase 消费）。
节点 471 的依赖 {468,469,470} 全部 `done`，依赖就绪。

### 3.4 机器验收（acceptance_checks.json）

| 判据 | 结果 |
|---|---|
| blocked 计数差 == requeued | PASS（5==5） |
| block_resolved 事件数 == requeued | PASS（5==5） |
| 事件契约字段完整 | PASS（5/5） |
| 复活节点现态 pending | PASS（5/5） |
| pytest tests/test_blocked_node_triage.py | **34 passed**（0.58s） |

## 4. 结果图

`artifacts/m34826/triage_run_m34826.png`：左=两窗口分类分布对比（Δ+94）；中=blocked
计数 1108→1103（差 5 == requeued 5）；右=四项机器验收全 PASS。

## 5. 注意点（坑与局限）

1. **调度接线缺口（本单核心发现，未修——超出本单 EDIT_WHITELIST docs/, artifacts/）**：
   5 条复活节点分属 plan 33 / 70 / 73，三者均 `status='completed'`。而
   `ops/taskplane/campaign_dispatcher.py::dispatch_phase()` 只扫
   `coalesce(p.status,'active')='active'` 的 plan——**completed plan 里的 pending 节点
   永远不会被派发**。根因链：plan 收官守卫（约 771 行）把 `blocked` 当终态
   （`status NOT IN ('done','failed','blocked')` 才拦收官），于是带 blocked 节点的 plan
   照样被置 completed；之后 triage 复活出的 pending 节点就掉进了「plan 已死、节点已醒」
   的夹层。当前全库 pending 分布：draft plan 824 / active plan 73 / **completed plan 5
   （恰为本单复活的全部 5 条）**。
2. **调度接线建议（三选一，供 owner/后续单裁决）**：
   - **A（推荐，triage 侧最小改动）**：`blocked_node_triage.py` 增加 `--reactivate-plan`
     选项——复活 completed plan 内节点时同事务把 plan 翻回 `active` 并写
     `plan_updated` 事件（`note='blocked triage revival reactivated plan'`）。预算语义不变，
     只是让复活真正可达 dispatcher。
   - **B（dispatcher 侧）**：`dispatch_phase` 的 plan 过滤放宽为
     `p.status IN ('active','completed') AND 存在 block_resolved 事件`——改动面大，且让
     dispatcher 感知 triage 语义，耦合更重。
   - **C（运营侧，立即可做）**：人工把 plan 33/70/73 置回 active（一条 UPDATE + 事件），
     5 节点即被 30s 周期的 dispatcher 自动派发。本单**未**擅自执行——plan 级状态翻转
     超出 node 级复活工具的契约（与「MANUAL_GATE 永不自动放行」同一纪律）。
3. **批次纪律**：本轮只出闸 5/392，387 条 `deferred_by_batch` 留在 blocked 等下轮——
   工具设计如此（单轮不放空池子），后续按轮次推进即可，无需改参数。
4. **零领域语义**：本单未向工具/测试/报告注入任何船舶/冰区词条；5 条复活节点名
   （P16-N1 等）均为 DB 既有数据，经 SQL 注入。
5. **局限**：本单只验证了「blocked→pending + 事件」这一跳；复活节点被 dispatcher 实际
   派发成新 mission 属下一跳，受第 5.1 条缺口阻塞，未在本单内闭环（如实说明）。

## 6. 误差判定

本单为平台机制运行单，无数值解算，无「关键量 vs 基准」误差项。机器可算判据全部为
**等式/计数型**（计数差==requeued、事件数==requeued、契约字段 5/5、pytest 34/34），
逐项 PASS，无 >3% 误差问题；唯一未闭环项（completed plan 接线缺口）已如实列为发现
而非误差。
